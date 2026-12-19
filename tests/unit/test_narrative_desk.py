from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pytest

from senator_of_rome.application.commands import (
    AnswerMessage,
    ArchiveMessage,
    ReadMessage,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_desk import (
    GENERIC_REASON_KEY,
    MISCONFIGURED_NOTICE_KEY,
    REASON_KEYS,
    LetterNarrativeUseCase,
    reason_key_for,
)
from senator_of_rome.application.narrative_service import (
    NarrativeResult,
    NarrativeService,
)
from senator_of_rome.application.ports.narrative import (
    NarrativeFailure,
    NarrativeRequest,
    NarrativeResponse,
    NarrativeSource,
)
from senator_of_rome.application.ports.narrative_tasks import NarrativeTaskOutcome
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.application.views.narrative_view import (
    NarrativeAvailability,
    NarrativeDeskState,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.narrative.template import TemplateNarrator


class _Narrator:
    def __init__(self, items: Sequence[NarrativeResponse | Exception]) -> None:
        self._items = list(items)
        self.calls: list[NarrativeRequest] = []

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        self.calls.append(request)
        if not self._items:
            raise AssertionError("narrator ran out of scripted responses")
        item = self._items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@dataclass(frozen=True, slots=True)
class _Job:
    key: str
    generation: int
    run: Callable[[], NarrativeResult]


class _ManualRunner:
    def __init__(self, *, fail_submit: bool = False) -> None:
        self.fail_submit = fail_submit
        self.submitted: list[_Job] = []
        self.pending: list[_Job] = []
        self.outcomes: list[NarrativeTaskOutcome] = []
        self.cancelled = 0
        self.closed = 0

    def submit(
        self,
        *,
        key: str,
        generation: int,
        run: Callable[[], NarrativeResult],
    ) -> None:
        if self.fail_submit:
            raise RuntimeError("runner is unavailable")
        job = _Job(key=key, generation=generation, run=run)
        self.submitted.append(job)
        self.pending.append(job)

    def poll(self) -> tuple[NarrativeTaskOutcome, ...]:
        outcomes = tuple(self.outcomes)
        self.outcomes.clear()
        return outcomes

    def cancel_pending(self) -> None:
        self.cancelled += 1
        self.pending.clear()

    def close(self) -> None:
        self.closed += 1
        self.pending.clear()

    def complete_next(self) -> NarrativeTaskOutcome:
        job = self.pending.pop(0)
        return self.complete_job(job)

    def complete_job(self, job: _Job) -> NarrativeTaskOutcome:
        try:
            result = job.run()
        except Exception as exc:  # noqa: BLE001 - mirrors worker error capture
            outcome = NarrativeTaskOutcome(
                key=job.key,
                generation=job.generation,
                error=f"{type(exc).__name__}: {exc}",
            )
        else:
            outcome = NarrativeTaskOutcome(
                key=job.key,
                generation=job.generation,
                result=result,
            )
        self.outcomes.append(outcome)
        return outcome


class _ExplodingService(NarrativeService):
    def narrate(self, request: NarrativeRequest) -> NarrativeResult:
        raise RuntimeError("worker boom")


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    actor = session.state.dynasty.active_character_id
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id=actor,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    return message.id


def _session(registry: ContentRegistry) -> tuple[GameSession, str]:
    session = GameSession.new(registry, campaign_seed=7)
    return session, _deliver_report(session, registry)


def _enabled_service(
    items: Sequence[NarrativeResponse | Exception],
) -> tuple[NarrativeService, _Narrator]:
    narrator = _Narrator(items)
    return NarrativeService(primary=narrator, template=TemplateNarrator()), narrator


def _disabled_service() -> NarrativeService:
    return NarrativeService(primary=None, template=TemplateNarrator())


def test_disabled_narrative_hides_controls_and_ignores_requests(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(
        session=session,
        service=_disabled_service(),
        runner=runner,
    )

    status = desk.status()
    assert status.availability is NarrativeAvailability.DISABLED
    assert not status.enabled
    assert status.notice_key is None
    view = desk.for_letter(letter_id)
    assert view.state is NarrativeDeskState.IDLE
    assert not view.can_request
    assert not desk.request(letter_id)
    assert not desk.retry(letter_id)
    assert runner.submitted == []
    desk.close()


def test_enabled_narrative_requires_a_task_runner(registry: ContentRegistry) -> None:
    session, _letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Текст.")])

    with pytest.raises(ValueError, match="requires a task runner"):
        LetterNarrativeUseCase(session=session, service=service, runner=None)


def test_misconfigured_narrative_reports_notice_without_controls(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    desk = LetterNarrativeUseCase(
        session=session,
        service=_disabled_service(),
        runner=None,
        misconfigured_notice_key=MISCONFIGURED_NOTICE_KEY,
    )

    status = desk.status()
    assert status.availability is NarrativeAvailability.MISCONFIGURED
    assert status.notice_key == MISCONFIGURED_NOTICE_KEY
    assert not status.enabled
    view = desk.for_letter(letter_id)
    assert view.state is NarrativeDeskState.IDLE
    assert not view.can_request
    assert not desk.request(letter_id)


def test_misconfigured_notice_key_must_be_non_empty(registry: ContentRegistry) -> None:
    session, _letter_id = _session(registry)

    with pytest.raises(ValueError, match="misconfigured_notice_key"):
        LetterNarrativeUseCase(
            session=session,
            service=_disabled_service(),
            runner=None,
            misconfigured_notice_key="   ",
        )


def test_request_runs_off_caller_and_reaches_ready_without_mutating_state(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    service, narrator = _enabled_service([NarrativeResponse(text="Сенат ждёт ответа.")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    before_hash = session.state_hash()

    assert desk.status().availability is NarrativeAvailability.ENABLED
    initial = desk.for_letter(letter_id)
    assert initial.state is NarrativeDeskState.IDLE
    assert initial.can_request
    assert narrator.calls == []

    assert desk.request(letter_id) is True
    assert len(runner.submitted) == 1
    assert narrator.calls == []
    loading = desk.for_letter(letter_id)
    assert loading.state is NarrativeDeskState.LOADING
    assert not loading.can_request
    assert desk.request(letter_id) is False
    assert len(runner.submitted) == 1
    assert desk.poll() is False
    assert desk.for_letter(letter_id).state is NarrativeDeskState.LOADING

    runner.complete_next()
    assert len(narrator.calls) == 1
    assert desk.poll() is True
    ready = desk.for_letter(letter_id)
    assert ready.state is NarrativeDeskState.READY
    assert ready.text == "Сенат ждёт ответа."
    assert ready.source is NarrativeSource.LLM
    assert ready.reason_code is None
    assert ready.reason_key is None
    assert not ready.can_request
    assert not ready.can_retry
    assert desk.poll() is False
    assert desk.request(letter_id) is False
    assert len(runner.submitted) == 1
    assert session.state_hash() == before_hash
    desk.close()


def test_provider_failure_degrades_to_template_and_retry_can_succeed(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    service, narrator = _enabled_service(
        [
            NarrativeFailure("provider_timeout"),
            NarrativeResponse(text="Управляющий просит совета."),
        ]
    )
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    before_hash = session.state_hash()

    assert desk.request(letter_id) is True
    runner.complete_next()
    assert desk.poll() is True
    degraded = desk.for_letter(letter_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert degraded.reason_code == "provider_timeout"
    assert degraded.reason_key == REASON_KEYS["provider_timeout"]
    assert degraded.text == registry.text("message.test_harvest_report.text")
    assert degraded.source is NarrativeSource.TEMPLATE
    assert degraded.can_retry
    assert not degraded.can_request
    assert desk.request(letter_id) is False
    assert len(runner.submitted) == 1

    assert desk.retry(letter_id) is True
    retrying = desk.for_letter(letter_id)
    assert retrying.state is NarrativeDeskState.LOADING
    assert desk.retry(letter_id) is False
    assert len(runner.submitted) == 2
    assert runner.submitted[-1].generation == runner.submitted[0].generation
    runner.complete_next()
    assert desk.poll() is True
    ready = desk.for_letter(letter_id)
    assert ready.state is NarrativeDeskState.READY
    assert ready.text == "Управляющий просит совета."
    assert ready.source is NarrativeSource.LLM
    assert len(narrator.calls) == 2
    assert session.state_hash() == before_hash
    desk.close()


def test_missing_api_key_degradation_is_not_retryable(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeFailure("missing_api_key")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    runner.complete_next()
    assert desk.poll() is True
    degraded = desk.for_letter(letter_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert degraded.reason_code == "missing_api_key"
    assert degraded.reason_key == REASON_KEYS["missing_api_key"]
    assert not degraded.can_retry
    assert desk.retry(letter_id) is False
    assert len(runner.submitted) == 1
    desk.close()


def test_unexpected_worker_failure_degrades_and_can_be_retried(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    service = _ExplodingService(
        primary=_Narrator([NarrativeResponse(text="Не используется.")]),
        template=TemplateNarrator(),
    )
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    outcome = runner.complete_next()
    assert outcome.error is not None
    assert desk.poll() is True
    degraded = desk.for_letter(letter_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert degraded.reason_code == "provider_unexpected_error"
    assert degraded.reason_key == REASON_KEYS["provider_unexpected_error"]
    assert degraded.text == ""
    assert degraded.can_retry
    desk.close()


def test_runner_submit_failure_degrades_without_blocking(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Текст.")])
    runner = _ManualRunner(fail_submit=True)
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is False
    degraded = desk.for_letter(letter_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert degraded.reason_code == "provider_unexpected_error"
    assert degraded.can_retry
    assert runner.submitted == []
    desk.close()


def test_request_for_unknown_letter_is_rejected(registry: ContentRegistry) -> None:
    session, _letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Текст.")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request("msg_999999") is False
    assert runner.submitted == []
    desk.close()


def test_reset_cancels_pending_and_ignores_stale_outcomes(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service(
        [
            NarrativeResponse(text="Старый ответ."),
            NarrativeResponse(text="Новый ответ."),
        ]
    )
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    stale_job = runner.pending[0]
    desk.reset()
    assert runner.cancelled == 1
    idle = desk.for_letter(letter_id)
    assert idle.state is NarrativeDeskState.IDLE
    assert idle.can_request

    runner.complete_job(stale_job)
    assert desk.poll() is False
    assert desk.for_letter(letter_id).state is NarrativeDeskState.IDLE

    assert desk.request(letter_id) is True
    fresh_job = runner.pending[0]
    assert fresh_job.generation == stale_job.generation + 1
    runner.complete_next()
    assert desk.poll() is True
    ready = desk.for_letter(letter_id)
    assert ready.state is NarrativeDeskState.READY
    assert ready.text == "Новый ответ."
    desk.close()


def test_sync_resets_when_campaign_or_active_character_changes(
    registry: ContentRegistry,
) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Текст.")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    session.restart(campaign_seed=99)
    assert desk.sync([]) is True
    assert runner.cancelled == 1
    assert desk.for_letter(letter_id).state is NarrativeDeskState.IDLE

    assert desk.request(letter_id) is False
    session_letter = _deliver_report(session, registry)
    assert desk.request(session_letter) is True
    runner.complete_next()
    assert desk.poll() is True
    assert desk.for_letter(session_letter).state is NarrativeDeskState.READY

    active_id = session.state.dynasty.active_character_id
    other_id = next(
        character_id
        for character_id in session.state.dynasty.characters
        if character_id != active_id
    )
    session.state.dynasty.active_character_id = other_id
    assert desk.sync([session_letter]) is True
    assert runner.cancelled == 2
    assert desk.for_letter(session_letter).state is NarrativeDeskState.IDLE
    desk.close()


def test_sync_prunes_only_invisible_letters(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service(
        [
            NarrativeResponse(text="Первый."),
            NarrativeResponse(text="Второй."),
        ]
    )
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    runner.complete_next()
    assert desk.poll() is True
    assert desk.sync([letter_id]) is False
    assert desk.for_letter(letter_id).state is NarrativeDeskState.READY

    assert desk.sync([]) is True
    assert desk.for_letter(letter_id).state is NarrativeDeskState.IDLE
    assert runner.cancelled == 0
    desk.close()


def test_letter_narrative_survives_read_answer_and_archive(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Готовый пересказ.")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    runner.complete_next()
    assert desk.poll() is True

    read_result = session.execute(ReadMessage(letter_id))
    assert read_result.accepted
    view = session.player_view()
    assert desk.sync(letter.id for letter in view.letters) is False
    assert desk.for_letter(letter_id).state is NarrativeDeskState.READY

    letter = next(letter for letter in view.letters if letter.id == letter_id)
    assert letter.replies
    answer_result = session.execute(AnswerMessage(letter_id, letter.replies[0].id))
    assert answer_result.accepted
    view = session.player_view()
    assert desk.sync(letter.id for letter in view.letters) is False

    archive_result = session.execute(ArchiveMessage(letter_id))
    assert archive_result.accepted
    view = session.player_view()
    letter = next(letter for letter in view.letters if letter.id == letter_id)
    assert letter.archived
    assert desk.sync(letter.id for letter in view.letters) is False
    still_ready = desk.for_letter(letter_id)
    assert still_ready.state is NarrativeDeskState.READY
    assert still_ready.text == "Готовый пересказ."
    desk.close()


def test_close_closes_runner_once_and_ignores_later_work(registry: ContentRegistry) -> None:
    session, letter_id = _session(registry)
    service, _narrator = _enabled_service([NarrativeResponse(text="Текст.")])
    runner = _ManualRunner()
    desk = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    assert desk.request(letter_id) is True
    stale_job = runner.pending[0]
    desk.close()
    assert runner.cancelled == 1
    assert runner.closed == 1
    desk.close()
    assert runner.cancelled == 1
    assert runner.closed == 1

    runner.complete_job(stale_job)
    assert desk.poll() is False
    assert desk.for_letter(letter_id).state is NarrativeDeskState.IDLE
    assert desk.request(letter_id) is False
    desk.close()


def test_reason_key_falls_back_to_generic_for_unknown_code() -> None:
    assert reason_key_for(None) == GENERIC_REASON_KEY
    assert reason_key_for("unknown_failure") == GENERIC_REASON_KEY
    assert reason_key_for("provider_timeout") == REASON_KEYS["provider_timeout"]


@pytest.mark.parametrize(
    "key",
    [
        MISCONFIGURED_NOTICE_KEY,
        GENERIC_REASON_KEY,
        *REASON_KEYS.values(),
    ],
)
def test_narrative_localization_keys_exist_in_canonical_content(
    canonical_registry: ContentRegistry,
    key: str,
) -> None:
    assert key in canonical_registry.localization
