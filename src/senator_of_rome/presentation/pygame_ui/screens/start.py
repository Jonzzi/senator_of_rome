"""Main menu screen drawn over a dimmed campaign map."""

from __future__ import annotations

import pygame

from senator_of_rome.presentation.pygame_ui.map_renderer import MapRenderer
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import draw_text_centered
from senator_of_rome.presentation.pygame_ui.theme import (
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from senator_of_rome.presentation.pygame_ui.widgets import Button, draw_panel

_PANEL_WIDTH = 760
_PANEL_HEIGHT = 500
_BUTTON_WIDTH = 360
_BUTTON_HEIGHT = 52
_BUTTON_GAP = 18


class StartScreen(Screen):
    """Title menu with new/continue/quit actions."""

    def __init__(self) -> None:
        self._renderer = MapRenderer()
        self._background: pygame.Surface | None = None
        self._mouse_pos: tuple[int, int] = (0, 0)
        panel_y = (SCREEN_HEIGHT - _PANEL_HEIGHT) // 2
        button_x = (SCREEN_WIDTH - _BUTTON_WIDTH) // 2
        first_y = panel_y + 236
        self._buttons = (
            Button(
                pygame.Rect(button_x, first_y, _BUTTON_WIDTH, _BUTTON_HEIGHT),
                "",
                "new",
            ),
            Button(
                pygame.Rect(
                    button_x,
                    first_y + _BUTTON_HEIGHT + _BUTTON_GAP,
                    _BUTTON_WIDTH,
                    _BUTTON_HEIGHT,
                ),
                "",
                "continue",
            ),
            Button(
                pygame.Rect(
                    button_x,
                    first_y + (_BUTTON_HEIGHT + _BUTTON_GAP) * 2,
                    _BUTTON_WIDTH,
                    _BUTTON_HEIGHT,
                ),
                "",
                "quit",
            ),
        )

    def on_enter(self, controller: UiController) -> None:
        self._background = None

    def handle_event(
        self,
        event: pygame.event.Event,
        controller: UiController,
    ) -> None:
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        for button in self._buttons:
            if button.hit(event.pos):
                self._activate(button.action, controller)
                return

    def _activate(self, action: str, controller: UiController) -> None:
        if action == "new":
            controller.open_dynasty_select()
        elif action == "continue" and controller.can_continue:
            controller.continue_campaign()
        elif action == "quit":
            controller.quit_game()

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        surface.blit(self._background_surface(controller), (0, 0))
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((4, 8, 12, 170))
        surface.blit(overlay, (0, 0))

        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(
            (SCREEN_WIDTH - _PANEL_WIDTH) // 2,
            (SCREEN_HEIGHT - _PANEL_HEIGHT) // 2,
            _PANEL_WIDTH,
            _PANEL_HEIGHT,
        )
        draw_panel(surface, panel, theme.panel, border=theme.accent, radius=10)
        draw_text_centered(
            surface,
            [controller.text("ui.app.title")],
            fonts.title,
            theme.text,
            (panel.centerx, panel.y + 96),
        )
        draw_text_centered(
            surface,
            [controller.text("ui.start.subtitle")],
            fonts.body,
            theme.text_muted,
            (panel.centerx, panel.y + 158),
        )

        self._buttons[0].label = controller.text("ui.start.new_campaign")
        self._buttons[1].label = controller.text("ui.start.continue")
        self._buttons[1].enabled = controller.can_continue
        self._buttons[2].label = controller.text("ui.start.quit")
        for button in self._buttons:
            button.draw(surface, fonts, theme, self._mouse_pos)

        version = controller.text("ui.start.hint")
        draw_text_centered(
            surface,
            [version],
            fonts.tiny,
            theme.text_muted,
            (panel.centerx, panel.bottom - MARGIN),
        )

    def _background_surface(self, controller: UiController) -> pygame.Surface:
        if self._background is not None:
            return self._background
        background = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        background.fill(controller.theme.background)
        # TODO(info): once knowledge differs per campaign, the menu backdrop
        # should not show the freshly generated campaign's known map.
        view = controller.view.map
        if (view.width, view.height) == (SCREEN_WIDTH, SCREEN_HEIGHT):
            fonts = controller.fonts
            self._renderer.render(
                background,
                view,
                title_font=fonts.heading,
                label_font=fonts.small,
                small_font=fonts.tiny,
                show_title=False,
                show_legend=False,
            )
        self._background = background
        return background
