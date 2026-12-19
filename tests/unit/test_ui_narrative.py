from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import pygame
import pytest

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_desk import (
    MISCONFIGURED_NOTICE_KEY,
    REASON_KEYS,
    LetterNarrativeUseCase,
)
from senator_of_rome.application.narrative_service import (
    NarrativeResult,
    NarrativeService,
)
from senator_of_rome.application.ports.narrative import (
    NarrativeFailure,
    NarrativeRequest,
    NarrativeResponse,
)
from senator_of_rome.application.ports.narrative_tasks import NarrativeTaskOutcome
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.application.views.narrative_view import (
    LetterNarrativeView,
    NarrativeAvailability,
    NarrativeDeskState,
    NarrativeStatusView,
)
from senator_of_rome.application.views.player_view import (
    LetterView,
    PlayerView,
    ReplyOptionView,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.narrative.template import TemplateNarrator
from senator_of_rome.infrastructure.narrative.worker import ThreadedNarrativeRunner
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
from senator_of_rome.presentation.pygame_ui import app as ui_app_module
from senator_of_rome.presentation.pygame_ui.app import PygameApp
from senator_of_rome.presentation.pygame_ui.display import DisplayError
from senator_of_rome.presentation.pygame_ui.fonts import load_fonts
from senator_of_rome.presentation.pygame_ui.screens.desk import (
    _CONTENT_HEIGHT,
    _CONTENT_TOP,
    _LIST_WIDTH,
    DeskScreen,
    _detail_layout,
    _detail_rect,
    _DetailLayout,
    _LayoutLabels,
)
from senator_of_rome.presentation.pygame_ui.theme import (
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    THEME,
)

NOW_MS = 1000


class _Narrator:
    def __init__(self, items: list[NarrativeResponse | Exception]) -> None:
        self._items = list(items)
        self.calls: list[NarrativeRequest] = []

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        self.calls.append(request)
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
    def __init__(self) -> None:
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


class _BlockingNarrator:
    def __init__(self, gate: threading.Event, started: threading.Event) -> None:
        self._gate = gate
        self._started = started

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        self._started.set()
        self._gate.wait(5)
        return NarrativeResponse(text="Готовый фоновый пересказ.")


class _FakeDeskController:
    def __init__(
        self,
        *,
        view: PlayerView,
        registry: ContentRegistry,
        status: NarrativeStatusView,
        narrative: LetterNarrativeView,
    ) -> None:
        self.view = view
        self.fonts = load_fonts()
        self.theme = THEME
        self._registry = registry
        self._status = status
        self._narrative = narrative
        self.requested: list[str] = []

    def text(self, key: str) -> str:
        return self._registry.text(key)

    def narrative_status(self) -> NarrativeStatusView:
        return self._status

    def letter_narrative(self, letter_id: str) -> LetterNarrativeView:
        return self._narrative

    def request_letter_narrative(self, letter_id: str) -> None:
        self.requested.append(letter_id)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _surface() -> pygame.Surface:
    return pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))


def _click_event(position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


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


def _app(
    session: GameSession,
    registry: ContentRegistry,
    narrative: LetterNarrativeUseCase,
) -> PygameApp:
    return PygameApp(
        session=session,
        text=registry,
        generate_seed=lambda: 29,
        next_seed=11,
        fonts=load_fonts(),
        clock=lambda: NOW_MS,
        narrative=narrative,
    )


def _open_desk_with_letter(
    app: PygameApp,
    session: GameSession,
    registry: ContentRegistry,
) -> str:
    app.new_campaign()
    message_id = _deliver_report(session, registry)
    app.read_message(message_id)
    app.open_desk()
    app.render(_surface())
    return message_id


def _detail(app: PygameApp) -> _DetailLayout:
    screen = app.screen
    assert isinstance(screen, DeskScreen)
    letter = screen._selected_letter(app)
    assert letter is not None
    return screen._build_detail_layout(app, _detail_rect(), letter)


def _layout_text(layout: _DetailLayout) -> str:
    return " ".join(
        " ".join(line for line in paragraph)
        for span in layout.text_spans
        for paragraph in span.paragraphs
    )


def _click(app: PygameApp, position: tuple[int, int]) -> None:
    app.handle_event(_click_event(position))


def _click_button(app: PygameApp, action: str) -> None:
    layout = _detail(app)
    button = next(button for button in layout.body_buttons if button.action == action)
    assert button.enabled
    _click(app, button.rect.center)


def test_disabled_narrative_hides_retell_control(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    service = NarrativeService(primary=None, template=TemplateNarrator())
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=None)
    app = _app(session, registry, narrative)

    _open_desk_with_letter(app, session, registry)
    layout = _detail(app)

    assert app.narrative_status().availability is NarrativeAvailability.DISABLED
    assert layout.body_buttons == ()
    original = registry.text("message.test_harvest_report.text")
    assert original in _layout_text(layout)


def test_misconfigured_narrative_shows_notice_without_retell_control(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    service = NarrativeService(primary=None, template=TemplateNarrator())
    narrative = LetterNarrativeUseCase(
        session=session,
        service=service,
        runner=None,
        misconfigured_notice_key=MISCONFIGURED_NOTICE_KEY,
    )
    app = _app(session, registry, narrative)

    _open_desk_with_letter(app, session, registry)
    layout = _detail(app)

    status = app.narrative_status()
    assert status.availability is NarrativeAvailability.MISCONFIGURED
    assert status.notice_key == MISCONFIGURED_NOTICE_KEY
    assert layout.body_buttons == ()
    notice = registry.text(MISCONFIGURED_NOTICE_KEY)
    assert notice in _layout_text(layout)


def test_clicking_retell_shows_loading_then_ready_and_keeps_state_hash(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    narrator = _Narrator([NarrativeResponse(text="Сенат ждёт твоего ответа.")])
    service = NarrativeService(primary=narrator, template=TemplateNarrator())
    runner = _ManualRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    message_id = _open_desk_with_letter(app, session, registry)
    screen = app.screen
    assert isinstance(screen, DeskScreen)
    surface = _surface()
    before_hash = session.state_hash()

    initial_layout = _detail(app)
    assert len(initial_layout.body_buttons) == 1
    assert initial_layout.body_buttons[0].action == "narrate"
    assert initial_layout.body_buttons[0].label == registry.text("ui.desk.narrative.action")
    assert initial_layout.body_buttons[0].enabled
    assert runner.submitted == []

    _click_button(app, "narrate")
    assert len(runner.submitted) == 1
    assert narrator.calls == []
    assert app.letter_narrative(message_id).state is NarrativeDeskState.LOADING

    app.render(surface)
    loading_layout = _detail(app)
    assert len(loading_layout.body_buttons) == 1
    assert loading_layout.body_buttons[0].label == registry.text("ui.desk.narrative.loading")
    assert not loading_layout.body_buttons[0].enabled

    runner.complete_next()
    assert len(narrator.calls) == 1
    app.render(surface)
    ready = app.letter_narrative(message_id)
    assert ready.state is NarrativeDeskState.READY
    assert ready.text == "Сенат ждёт твоего ответа."
    ready_layout = _detail(app)
    assert ready_layout.body_buttons == ()
    rendered_text = _layout_text(ready_layout)
    assert registry.text("message.test_harvest_report.text") in rendered_text
    assert "Сенат ждёт твоего ответа." in rendered_text
    assert session.state_hash() == before_hash
    app.close()


def test_degraded_narrative_shows_reason_and_retry_button(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    narrator = _Narrator(
        [
            NarrativeFailure("provider_timeout"),
            NarrativeResponse(text="Второй пересказ удался."),
        ]
    )
    service = NarrativeService(primary=narrator, template=TemplateNarrator())
    runner = _ManualRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    message_id = _open_desk_with_letter(app, session, registry)
    surface = _surface()

    _click_button(app, "narrate")
    runner.complete_next()
    app.render(surface)

    degraded = app.letter_narrative(message_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert degraded.reason_key == REASON_KEYS["provider_timeout"]
    layout = _detail(app)
    text = _layout_text(layout)
    assert registry.text(REASON_KEYS["provider_timeout"]) in text
    assert registry.text("ui.desk.narrative.original_shown") in text
    assert registry.text("message.test_harvest_report.text") in text
    retry = next(button for button in layout.body_buttons if button.action == "retry")
    assert retry.enabled
    assert retry.label == registry.text("ui.desk.narrative.retry")

    _click_button(app, "retry")
    assert len(runner.submitted) == 2
    assert app.letter_narrative(message_id).state is NarrativeDeskState.LOADING
    runner.complete_next()
    app.render(surface)
    ready = app.letter_narrative(message_id)
    assert ready.state is NarrativeDeskState.READY
    assert ready.text == "Второй пересказ удался."
    assert "Второй пересказ удался." in _layout_text(_detail(app))
    app.close()


def test_non_retryable_degradation_hides_retry_button(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    narrator = _Narrator([NarrativeFailure("missing_api_key")])
    service = NarrativeService(primary=narrator, template=TemplateNarrator())
    runner = _ManualRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    message_id = _open_desk_with_letter(app, session, registry)
    surface = _surface()

    _click_button(app, "narrate")
    runner.complete_next()
    app.render(surface)

    degraded = app.letter_narrative(message_id)
    assert degraded.state is NarrativeDeskState.DEGRADED
    assert not degraded.can_retry
    layout = _detail(app)
    assert layout.body_buttons == ()
    assert registry.text(REASON_KEYS["missing_api_key"]) in _layout_text(layout)
    app.close()


def test_threaded_worker_does_not_block_rendering_while_request_runs(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    gate = threading.Event()
    started = threading.Event()
    service = NarrativeService(
        primary=_BlockingNarrator(gate, started),
        template=TemplateNarrator(),
    )
    runner = ThreadedNarrativeRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    try:
        message_id = _open_desk_with_letter(app, session, registry)
        surface = _surface()
        _click_button(app, "narrate")
        assert started.wait(1)
        assert app.letter_narrative(message_id).state is NarrativeDeskState.LOADING

        begin = time.monotonic()
        app.render(surface)
        elapsed = time.monotonic() - begin
        assert elapsed < 0.5
        assert app.letter_narrative(message_id).state is NarrativeDeskState.LOADING

        gate.set()
        deadline = time.monotonic() + 3
        while (
            app.letter_narrative(message_id).state is NarrativeDeskState.LOADING
            and time.monotonic() < deadline
        ):
            app.render(surface)
            time.sleep(0.005)
        ready = app.letter_narrative(message_id)
        assert ready.state is NarrativeDeskState.READY
        assert ready.text == "Готовый фоновый пересказ."
    finally:
        gate.set()
        app.close()


def test_narrative_resets_on_new_campaign_quit_to_menu_and_quickload(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    narrator = _Narrator(
        [
            NarrativeResponse(text="Первый пересказ."),
            NarrativeResponse(text="Второй пересказ."),
        ]
    )
    service = NarrativeService(primary=narrator, template=TemplateNarrator())
    runner = _ManualRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    surface = _surface()

    message_id = _open_desk_with_letter(app, session, registry)
    _click_button(app, "narrate")
    runner.complete_next()
    app.render(surface)
    assert app.letter_narrative(message_id).state is NarrativeDeskState.READY
    baseline_cancel = runner.cancelled

    app.quit_to_menu()
    assert runner.cancelled == baseline_cancel + 1
    assert app.letter_narrative(message_id).state is NarrativeDeskState.IDLE

    app.new_campaign()
    assert runner.cancelled == baseline_cancel + 2
    assert app.letter_narrative(message_id).state is NarrativeDeskState.IDLE

    new_message_id = _deliver_report(session, registry)
    app.read_message(new_message_id)
    app.quicksave()
    app.open_desk()
    app.render(surface)
    _click_button(app, "narrate")
    runner.complete_next()
    app.render(surface)
    assert app.letter_narrative(new_message_id).state is NarrativeDeskState.READY
    before_load = runner.cancelled

    app.quickload()
    assert runner.cancelled == before_load + 1
    assert app.letter_narrative(new_message_id).state is NarrativeDeskState.IDLE
    app.close()


def test_display_failure_closes_narrative_runner(
    registry: ContentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = GameSession.new(registry, campaign_seed=3, saves=None)
    runner = _ManualRunner()
    service = NarrativeService(
        primary=_Narrator([NarrativeResponse(text="Текст.")]),
        template=TemplateNarrator(),
    )
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)

    def fail_display(_text: object) -> pygame.Surface:
        raise DisplayError("display is too small")

    monkeypatch.setattr(ui_app_module, "show_fatal_error", lambda _title, _message: None)
    app = PygameApp(
        session=session,
        text=registry,
        generate_seed=lambda: 29,
        next_seed=11,
        fonts=load_fonts(),
        clock=lambda: NOW_MS,
        display_factory=fail_display,
        narrative=narrative,
    )

    assert app.run() == 1
    assert runner.closed == 1


def test_narrative_is_neutral_for_state_hash_and_quicksave_roundtrip(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    narrator = _Narrator([NarrativeResponse(text="Нейтральный пересказ.")])
    service = NarrativeService(primary=narrator, template=TemplateNarrator())
    runner = _ManualRunner()
    narrative = LetterNarrativeUseCase(session=session, service=service, runner=runner)
    app = _app(session, registry, narrative)
    message_id = _open_desk_with_letter(app, session, registry)
    surface = _surface()
    before_hash = session.state_hash()

    _click_button(app, "narrate")
    runner.complete_next()
    app.render(surface)
    assert app.letter_narrative(message_id).state is NarrativeDeskState.READY
    assert session.state_hash() == before_hash

    app.quicksave()
    app.quickload()
    assert session.state_hash() == before_hash
    assert app.letter_narrative(message_id).state is NarrativeDeskState.IDLE
    app.close()


def _long_letter(letter_id: str) -> LetterView:
    return LetterView(
        id=letter_id,
        sender="Управляющий",
        category="Донесение",
        channel="Письмо",
        text=("Длинное письмо о запасах и сроках поставки хлеба. " * 80),
        status="Новое",
        unread=True,
        can_read=True,
        replies=(
            ReplyOptionView(
                id="thanks",
                label="Ответить",
                cost_ap=0,
                ap_label="0 ОД",
                enabled=True,
            ),
        ),
        can_archive=True,
        archived=False,
    )


def _layout_labels() -> _LayoutLabels:
    return _LayoutLabels(
        action="Пересказать",
        loading="Загрузка",
        retry="Повторить",
        heading_llm="Пересказ",
        heading_template="Шаблон",
        degraded_heading="Недоступно",
        original_shown="Исходное письмо",
        misconfigured="Ошибка настроек",
        reason="Причина",
        no_actions="Нет действий",
    )


def test_detail_layout_scrolls_body_while_footer_stays_pinned() -> None:
    letter = _long_letter("msg_000001")
    panel = _detail_rect()
    fonts = load_fonts()
    common = {
        "letter": letter,
        "narrative": LetterNarrativeView(
            letter_id=letter.id,
            state=NarrativeDeskState.IDLE,
            can_request=True,
        ),
        "status": NarrativeStatusView(availability=NarrativeAvailability.ENABLED),
        "labels": _layout_labels(),
        "fonts": fonts,
        "theme": THEME,
        "panel": panel,
    }

    top = _detail_layout(**common, scroll=0)
    assert top.max_scroll > 0
    assert top.separator_y > top.body_rect.bottom
    assert top.footer_top > top.separator_y
    assert top.reply_buttons
    assert top.reply_buttons[0].rect.top >= top.footer_top
    assert top.reply_buttons[0].rect.bottom <= panel.bottom
    assert len(top.body_buttons) == 1
    button_top = top.body_buttons[0].rect

    bottom = _detail_layout(**common, scroll=10**6)
    assert bottom.max_scroll == top.max_scroll
    assert bottom.scroll == top.max_scroll
    assert [button.rect for button in bottom.reply_buttons] == [
        button.rect for button in top.reply_buttons
    ]
    assert bottom.body_rect == top.body_rect
    assert bottom.body_buttons[0].rect.y == button_top.y - top.max_scroll
    visible = bottom.body_buttons[0].rect.clip(bottom.body_rect)
    assert visible.height > 0
    assert visible.bottom <= bottom.body_rect.bottom


def test_mouse_wheel_scrolls_detail_or_letter_list_under_the_pointer(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=3)
    letters = tuple(_long_letter(f"msg_{index:06d}") for index in range(1, 11))
    view = replace(session.player_view(), letters=letters)
    status = NarrativeStatusView(availability=NarrativeAvailability.ENABLED)
    narrative = LetterNarrativeView(
        letter_id=letters[0].id,
        state=NarrativeDeskState.IDLE,
        can_request=True,
    )
    controller = _FakeDeskController(
        view=view,
        registry=registry,
        status=status,
        narrative=narrative,
    )
    screen = DeskScreen()
    screen.on_enter(controller)

    detail_center = _detail_rect().center
    list_center = pygame.Rect(MARGIN, _CONTENT_TOP, _LIST_WIDTH, _CONTENT_HEIGHT).center
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=detail_center),
        controller,
    )
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1),
        controller,
    )
    assert screen._detail_scroll > 0
    assert screen._letter_offset == 0

    layout = screen._build_detail_layout(controller, _detail_rect(), letters[0])
    screen._detail_scroll = layout.max_scroll
    scrolled_layout = screen._build_detail_layout(controller, _detail_rect(), letters[0])
    button = scrolled_layout.body_buttons[0]
    assert button.rect.clip(scrolled_layout.body_rect).height > 0
    screen.handle_event(_click_event(button.rect.center), controller)
    assert controller.requested == [letters[0].id]

    detail_scroll = screen._detail_scroll
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=list_center),
        controller,
    )
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1),
        controller,
    )
    assert screen._letter_offset == 1
    assert screen._detail_scroll == detail_scroll
