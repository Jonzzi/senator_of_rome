"""Screen contract and the narrow controller interface screens may use."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol

import pygame

from senator_of_rome.application.views.dynasty_view import DynastyChoiceView
from senator_of_rome.application.views.narrative_view import (
    LetterNarrativeView,
    NarrativeStatusView,
)
from senator_of_rome.application.views.player_view import PlayerView
from senator_of_rome.presentation.pygame_ui.fonts import Fonts
from senator_of_rome.presentation.pygame_ui.theme import Theme


class UiController(Protocol):
    """Actions a screen may request from the application shell.

    Screens never touch ``GameSession`` or domain objects directly; every state
    change goes through these methods, and the shell refreshes ``view``.
    """

    @property
    def view(self) -> PlayerView: ...

    @property
    def fonts(self) -> Fonts: ...

    @property
    def theme(self) -> Theme: ...

    @property
    def can_continue(self) -> bool: ...

    def text(self, key: str) -> str: ...

    def dynasty_options(self) -> tuple[DynastyChoiceView, ...]: ...

    def open_dynasty_select(self) -> None: ...

    def open_start_menu(self) -> None: ...

    def new_campaign(
        self,
        dynasty_id: str | None = None,
        character_id: str | None = None,
    ) -> None: ...

    def continue_campaign(self) -> None: ...

    def quit_to_menu(self) -> None: ...

    def quit_game(self) -> None: ...

    def advance_phase(self) -> None: ...

    def end_turn(self) -> None: ...

    def quicksave(self) -> None: ...

    def quickload(self) -> None: ...

    def open_desk(self) -> None: ...

    def close_desk(self) -> None: ...

    def open_family(self) -> None: ...

    def close_family(self) -> None: ...

    def open_obligations(self) -> None: ...

    def close_obligations(self) -> None: ...

    def complete_obligation(self, obligation_id: str) -> None: ...

    def read_message(self, message_id: str) -> None: ...

    def answer_message(self, message_id: str, option_id: str) -> None: ...

    def archive_message(self, message_id: str) -> None: ...

    def write_will(self, heir_id: str) -> None: ...

    def write_letter(self, topic_id: str) -> None: ...

    def perform_action(self, action_id: str) -> None: ...

    def narrative_status(self) -> NarrativeStatusView: ...

    def letter_narrative(self, letter_id: str) -> LetterNarrativeView: ...

    def request_letter_narrative(self, letter_id: str) -> None: ...

    def retry_letter_narrative(self, letter_id: str) -> None: ...


class Screen(ABC):
    """One drawable, event-handling screen."""

    def on_enter(self, controller: UiController) -> None:
        """Hook for building cached geometry when the screen becomes active."""
        return None

    @abstractmethod
    def handle_event(
        self,
        event: pygame.event.Event,
        controller: UiController,
    ) -> None:
        """React to one Pygame event without mutating campaign state."""

    @abstractmethod
    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        """Draw the screen for one frame."""
