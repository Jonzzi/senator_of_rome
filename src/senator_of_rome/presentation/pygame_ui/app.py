"""Pygame application shell: screen switching, commands and toasts."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from senator_of_rome.application.commands import (
    AdvancePhase,
    AnswerMessage,
    ArchiveMessage,
    CommandResult,
    CompleteObligation,
    EndTurn,
    PerformAction,
    ReadMessage,
    WriteLetter,
    WriteWill,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_desk import LetterNarrativeUseCase
from senator_of_rome.application.ports.saves import SaveError, SaveSlot, SaveSlotKind
from senator_of_rome.application.ports.text import TextPort
from senator_of_rome.application.views.dynasty_view import DynastyChoiceView
from senator_of_rome.application.views.narrative_view import (
    LetterNarrativeView,
    NarrativeAvailability,
    NarrativeStatusView,
)
from senator_of_rome.application.views.player_view import PlayerView
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.presentation.pygame_ui.display import (
    DisplayError,
    init_display,
    show_fatal_error,
)
from senator_of_rome.presentation.pygame_ui.fonts import Fonts, load_fonts
from senator_of_rome.presentation.pygame_ui.screens import (
    DeskScreen,
    DynastySelectScreen,
    FamilyScreen,
    MapScreen,
    ObligationsScreen,
    Screen,
    StartScreen,
)
from senator_of_rome.presentation.pygame_ui.theme import THEME, Theme
from senator_of_rome.presentation.pygame_ui.widgets import Toast

FPS = 60


class PygameApp:
    """Own the window, the active screen and all state-changing UI actions."""

    def __init__(
        self,
        session: GameSession,
        text: TextPort,
        *,
        generate_seed: Callable[[], int],
        next_seed: int | None = None,
        fonts: Fonts | None = None,
        theme: Theme = THEME,
        clock: Callable[[], int] = pygame.time.get_ticks,
        display_factory: Callable[[TextPort], pygame.Surface] = init_display,
        narrative: LetterNarrativeUseCase | None = None,
    ) -> None:
        self._session = session
        self._text = text
        self._generate_seed = generate_seed
        self._next_seed = next_seed
        self._fonts = fonts if fonts is not None else load_fonts()
        self._theme = theme
        self._clock = clock
        self._display_factory = display_factory
        self._narrative = narrative
        self._view = session.player_view()
        if self._narrative is not None:
            self._narrative.sync(letter.id for letter in self._view.letters)
        self._toast: Toast | None = None
        self._quit = False
        self._screen: Screen = StartScreen()
        self._screen.on_enter(self)

    def run(self) -> int:
        """Run the event loop until the player quits."""
        try:
            surface = self._display_factory(self._text)
        except DisplayError as exc:
            self.close()
            show_fatal_error(self._text.text("ui.app.title"), str(exc))
            return 1
        frame_clock = pygame.time.Clock()
        try:
            while not self._quit:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self._quit = True
                        break
                    self.handle_event(event)
                self.render(surface)
                pygame.display.flip()
                frame_clock.tick(FPS)
        finally:
            self.close()
            pygame.quit()
        return 0

    def close(self) -> None:
        """Release the optional background narrative runner."""
        if self._narrative is not None:
            self._narrative.close()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Forward one event to the active screen."""
        self._poll_narrative()
        self._screen.handle_event(event, self)

    def render(self, surface: pygame.Surface) -> None:
        """Draw the current screen and the active toast onto ``surface``."""
        self._poll_narrative()
        now_ms = self._clock()
        self._screen.draw(surface, self, now_ms)
        if self._toast is None:
            return
        if self._toast.expired(now_ms):
            self._toast = None
            return
        self._toast.draw(surface, self._fonts, self._theme, now_ms)

    # -- UiController -----------------------------------------------------

    @property
    def view(self) -> PlayerView:
        return self._view

    @property
    def fonts(self) -> Fonts:
        return self._fonts

    @property
    def theme(self) -> Theme:
        return self._theme

    @property
    def can_continue(self) -> bool:
        return self._session.has_any_save()

    @property
    def screen(self) -> Screen:
        """The active screen, exposed for smoke tests and shell introspection."""
        return self._screen

    def text(self, key: str) -> str:
        return self._text.text(key)

    def dynasty_options(self) -> tuple[DynastyChoiceView, ...]:
        return self._session.dynasty_options()

    def open_dynasty_select(self) -> None:
        self._show_screen(DynastySelectScreen())

    def open_start_menu(self) -> None:
        self._refresh_view()
        self._show_screen(StartScreen())

    def new_campaign(
        self,
        dynasty_id: str | None = None,
        character_id: str | None = None,
    ) -> None:
        seed = self._next_seed if self._next_seed is not None else self._generate_seed()
        self._next_seed = None
        self._session.restart(
            campaign_seed=seed,
            dynasty_id=dynasty_id,
            character_id=character_id,
        )
        self._reset_narrative()
        self._refresh_view()
        saved = self._autosave()
        self._show_screen(DeskScreen() if self._view.unread_letters else MapScreen())
        if saved:
            self._toast_key("ui.toast.campaign_started")

    def continue_campaign(self) -> None:
        try:
            self._session.load_newest()
        except SaveError as exc:
            self._toast_error(exc)
            return
        self._reset_narrative()
        self._refresh_view()
        self._show_screen(MapScreen())

    def quit_to_menu(self) -> None:
        self._autosave()
        self._reset_narrative()
        self._refresh_view()
        self._show_screen(StartScreen())

    def quit_game(self) -> None:
        self._quit = True

    def advance_phase(self) -> None:
        self._apply_result(self._session.execute(AdvancePhase()))

    def end_turn(self) -> None:
        previous_player_id = self._view.player_id
        result = self._session.execute(EndTurn())
        self._apply_result(result)
        if result.accepted and result.view.player_id != previous_player_id:
            self._toast_succession(result.view)

    def quicksave(self) -> None:
        try:
            self._session.quicksave()
        except SaveError as exc:
            self._toast_error(exc)
            return
        self._toast_key("ui.save.saved")

    def quickload(self) -> None:
        try:
            self._session.load_slot(SaveSlot(SaveSlotKind.QUICKSAVE))
        except SaveError as exc:
            self._toast_error(exc)
            return
        self._reset_narrative()
        self._refresh_view()
        self._toast_key("ui.save.loaded")

    def open_desk(self) -> None:
        self._show_screen(DeskScreen())

    def close_desk(self) -> None:
        self._show_screen(MapScreen())

    def open_family(self) -> None:
        self._show_screen(FamilyScreen())

    def close_family(self) -> None:
        self._show_screen(MapScreen())

    def open_obligations(self) -> None:
        self._show_screen(ObligationsScreen())

    def close_obligations(self) -> None:
        self._show_screen(MapScreen())

    def complete_obligation(self, obligation_id: str) -> None:
        self._apply_result(
            self._session.execute(CompleteObligation(obligation_id)),
            success_key="ui.toast.obligation_completed",
        )

    def read_message(self, message_id: str) -> None:
        self._apply_result(
            self._session.execute(ReadMessage(message_id)),
            success_key="ui.toast.message_read",
        )

    def answer_message(self, message_id: str, option_id: str) -> None:
        self._apply_result(
            self._session.execute(AnswerMessage(message_id, option_id)),
            success_key="ui.toast.message_answered",
        )

    def archive_message(self, message_id: str) -> None:
        self._apply_result(
            self._session.execute(ArchiveMessage(message_id)),
            success_key="ui.toast.message_archived",
        )

    def write_will(self, heir_id: str) -> None:
        self._apply_result(
            self._session.execute(WriteWill(heir_id)),
            success_key="ui.toast.will_written",
        )

    def write_letter(self, topic_id: str) -> None:
        self._apply_result(
            self._session.execute(WriteLetter(topic_id)),
            success_key="ui.toast.letter_sent",
        )

    def narrative_status(self) -> NarrativeStatusView:
        if self._narrative is None:
            return NarrativeStatusView(availability=NarrativeAvailability.DISABLED)
        return self._narrative.status()

    def letter_narrative(self, letter_id: str) -> LetterNarrativeView:
        if self._narrative is None:
            return LetterNarrativeView(letter_id=letter_id)
        return self._narrative.for_letter(letter_id)

    def request_letter_narrative(self, letter_id: str) -> None:
        if self._narrative is not None:
            self._narrative.request(letter_id)

    def retry_letter_narrative(self, letter_id: str) -> None:
        if self._narrative is not None:
            self._narrative.retry(letter_id)

    def perform_action(self, action_id: str) -> None:
        result = self._session.execute(PerformAction(action_id))
        self._apply_result(result)
        if not result.accepted or result.warning is not None:
            return
        message = next(
            (
                action.result
                for action in result.view.actions
                if action.id == action_id and action.result
            ),
            "",
        )
        if message:
            self._toast_message(message)
        else:
            self._toast_key("ui.toast.action_done")

    # -- Internals --------------------------------------------------------

    def _apply_result(
        self,
        result: CommandResult,
        *,
        success_key: str | None = None,
    ) -> None:
        self._set_view(result.view)
        if result.error is not None:
            self._toast_error(result.error)
        elif result.warning is not None:
            self._toast_error(result.warning)
        elif success_key is not None:
            self._toast_key(success_key)

    def _show_screen(self, screen: Screen) -> None:
        self._screen = screen
        screen.on_enter(self)

    def _refresh_view(self) -> None:
        self._set_view(self._session.player_view())

    def _set_view(self, view: PlayerView) -> None:
        self._view = view
        if self._narrative is not None:
            self._narrative.sync(letter.id for letter in view.letters)

    def _reset_narrative(self) -> None:
        if self._narrative is not None:
            self._narrative.reset()

    def _poll_narrative(self) -> None:
        if self._narrative is not None:
            self._narrative.poll()

    def _autosave(self) -> bool:
        if self._session.saves is None:
            return True
        try:
            self._session.autosave()
        except SaveError as exc:
            self._toast_error(exc)
            return False
        return True

    def _toast_key(self, key: str, *, kind: str = "info") -> None:
        try:
            message = self._text.text(key)
        except KeyError:
            message = self._text.text("ui.error.generic")
        self._toast = Toast(message=message, kind=kind, created_ms=self._clock())

    def _existing_key(self, key: str, fallback: str) -> str:
        """Return ``key`` when localization has it, else ``fallback``."""
        try:
            self._text.text(key)
        except KeyError:
            return fallback
        return key

    def _toast_message(self, message: str, *, kind: str = "info") -> None:
        self._toast = Toast(message=message, kind=kind, created_ms=self._clock())

    def _toast_succession(self, view: PlayerView) -> None:
        """Announce that the campaign passed to a new active character."""
        key = self._existing_key("ui.death.heir_male", "ui.toast.heir_changed")
        try:
            message = self._text.text(key).format(name=view.player_name)
        except (KeyError, IndexError, ValueError):
            message = self._text.text("ui.toast.heir_changed")
        self._toast = Toast(message=message, kind="info", created_ms=self._clock())

    def _toast_error(self, error: ErrorInfo | SaveError) -> None:
        try:
            template = self._text.text(error.localization_key)
        except KeyError:
            template = self._text.text("ui.error.generic")
        details = error.details if isinstance(error, ErrorInfo) else {}
        try:
            message = template.format(**details)
        except (KeyError, IndexError, ValueError):
            message = template
        self._toast = Toast(message=message, kind="error", created_ms=self._clock())
