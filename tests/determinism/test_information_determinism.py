from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.commands import (
    AdvancePhase,
    AnswerMessage,
    EndTurn,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

QUICKSAVE = SaveSlot(SaveSlotKind.QUICKSAVE)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _prepare_and_deliver_report(
    session: GameSession,
    registry: ContentRegistry,
) -> str:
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


def _message_id(session: GameSession, kind: str) -> str:
    return next(
        message.id for message in session.state.information.messages if message.kind == kind
    )


def _run_prefix(session: GameSession, registry: ContentRegistry) -> None:
    report_id = _prepare_and_deliver_report(session, registry)
    assert session.execute(ReadMessage(report_id)).accepted
    assert session.execute(AnswerMessage(report_id, "thanks")).accepted
    assert session.execute(WriteLetter("test_ask_harvest")).accepted


def _run_suffix(session: GameSession, registry: ContentRegistry) -> None:
    for _ in range(4):
        assert session.execute(AdvancePhase()).accepted
    assert session.execute(PerformAction("consult_rumors")).accepted
    rumor_id = _message_id(session, "test_harvest_rumor")
    assert session.execute(ReadMessage(rumor_id)).accepted
    assert session.execute(EndTurn()).accepted
    reply_id = _message_id(session, "test_harvest_reply")
    assert session.execute(ReadMessage(reply_id)).accepted
    assert session.execute(EndTurn()).accepted


def _command_log(session: GameSession) -> list[tuple[str, dict[str, object]]]:
    return [(entry.command_type, entry.payload) for entry in session.journal]


def test_information_commands_are_deterministic_for_the_same_seed(
    registry: ContentRegistry,
) -> None:
    first = GameSession.new(registry, campaign_seed=101)
    second = GameSession.new(registry, campaign_seed=101)

    _run_prefix(first, registry)
    _run_suffix(first, registry)
    _run_prefix(second, registry)
    _run_suffix(second, registry)

    assert first.state == second.state
    assert first.state_hash() == second.state_hash()
    assert _command_log(first) == _command_log(second)


def test_information_state_survives_a_mid_campaign_save_load(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    reference = GameSession.new(registry, campaign_seed=101)
    _run_prefix(reference, registry)
    _run_suffix(reference, registry)

    repository = _repository(tmp_path, registry)
    interrupted = GameSession.new(registry, campaign_seed=101, saves=repository)
    _run_prefix(interrupted, registry)
    interrupted.quicksave()
    interrupted.saves = None

    resumed = GameSession.load(registry, repository, QUICKSAVE)
    resumed.saves = None
    _run_suffix(resumed, registry)

    assert resumed.state == reference.state
    assert resumed.state_hash() == reference.state_hash()
    assert _command_log(resumed) == _command_log(reference)
    assert resumed.state.information.sequences == reference.state.information.sequences
