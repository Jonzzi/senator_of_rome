"""Main campaign map screen: top bar, actions, hover tooltips and pause menu."""

from __future__ import annotations

import pygame

from senator_of_rome.presentation.pygame_ui.hit_test import province_at
from senator_of_rome.presentation.pygame_ui.map_renderer import MapRenderer
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import draw_text_centered
from senator_of_rome.presentation.pygame_ui.theme import (
    BUTTON_HEIGHT,
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
)
from senator_of_rome.presentation.pygame_ui.widgets import Button, Tooltip, draw_panel

_PAUSE_WIDTH = 560
_PAUSE_HEIGHT = 440
_PAUSE_BUTTON_WIDTH = 480
_PAUSE_BUTTON_HEIGHT = 44
_PAUSE_BUTTON_GAP = 12

_FINISHED_WIDTH = 760
_FINISHED_HEIGHT = 360
_FINISHED_BUTTON_WIDTH = 360

_ACTION_BUTTON_WIDTH = 240
_END_TURN_BUTTON_WIDTH = 200
_MENU_BUTTON_WIDTH = 120
_ACTION_GAP = 12


class MapScreen(Screen):
    """Campaign screen presenting the known map and the turn controls."""

    def __init__(self) -> None:
        self._renderer = MapRenderer()
        action_y = SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT
        menu_x = SCREEN_WIDTH - MARGIN - _MENU_BUTTON_WIDTH
        end_turn_x = menu_x - _ACTION_GAP - _END_TURN_BUTTON_WIDTH
        advance_x = end_turn_x - _ACTION_GAP - _ACTION_BUTTON_WIDTH
        self._buttons = (
            Button(
                pygame.Rect(advance_x, action_y, _ACTION_BUTTON_WIDTH, BUTTON_HEIGHT),
                "",
                "advance",
            ),
            Button(
                pygame.Rect(end_turn_x, action_y, _END_TURN_BUTTON_WIDTH, BUTTON_HEIGHT),
                "",
                "end_turn",
            ),
            Button(
                pygame.Rect(menu_x, action_y, _MENU_BUTTON_WIDTH, BUTTON_HEIGHT),
                "",
                "menu",
            ),
        )

        pause_y = (SCREEN_HEIGHT - _PAUSE_HEIGHT) // 2
        pause_button_x = (SCREEN_WIDTH - _PAUSE_BUTTON_WIDTH) // 2
        first_y = pause_y + 104
        step = _PAUSE_BUTTON_HEIGHT + _PAUSE_BUTTON_GAP
        self._pause_buttons = tuple(
            Button(
                pygame.Rect(
                    pause_button_x,
                    first_y + index * step,
                    _PAUSE_BUTTON_WIDTH,
                    _PAUSE_BUTTON_HEIGHT,
                ),
                "",
                action,
            )
            for index, action in enumerate(
                ("resume", "quicksave", "quickload", "quit_to_menu", "quit_game")
            )
        )

        finished_y = (SCREEN_HEIGHT - _FINISHED_HEIGHT) // 2
        self._finished_button = Button(
            pygame.Rect(
                (SCREEN_WIDTH - _FINISHED_BUTTON_WIDTH) // 2,
                finished_y + 240,
                _FINISHED_BUTTON_WIDTH,
                52,
            ),
            "",
            "to_menu",
        )

        self._paused = False
        self._hovered_id: str | None = None
        self._mouse_pos: tuple[int, int] = (0, 0)

    def handle_event(
        self,
        event: pygame.event.Event,
        controller: UiController,
    ) -> None:
        if event.type == pygame.KEYDOWN:
            self._handle_key(event.key, controller)
            return
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            self._update_hover(controller)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self._handle_click(event.pos, controller)

    def _handle_key(self, key: int, controller: UiController) -> None:
        if key == pygame.K_ESCAPE:
            if not controller.view.campaign_finished:
                self._paused = not self._paused
            return
        if key == pygame.K_F5:
            controller.quicksave()
            return
        if key == pygame.K_F9:
            controller.quickload()
            self._hovered_id = None
            return
        view = controller.view
        if self._paused or view.campaign_finished:
            return
        if key == pygame.K_SPACE and view.can_advance_phase:
            controller.advance_phase()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and view.can_end_turn:
            controller.end_turn()

    def _handle_click(self, position: tuple[int, int], controller: UiController) -> None:
        if controller.view.campaign_finished:
            if self._finished_button.hit(position):
                controller.quit_to_menu()
            return
        if self._paused:
            for button in self._pause_buttons:
                if button.hit(position):
                    self._activate_pause(button.action, controller)
                    return
            return
        for button in self._buttons:
            if button.hit(position):
                self._activate_action(button.action, controller)
                return

    def _activate_action(self, action: str, controller: UiController) -> None:
        view = controller.view
        if action == "advance" and view.can_advance_phase:
            controller.advance_phase()
        elif action == "end_turn" and view.can_end_turn:
            controller.end_turn()
        elif action == "menu":
            self._paused = True

    def _activate_pause(self, action: str, controller: UiController) -> None:
        if action == "resume":
            self._paused = False
        elif action == "quicksave":
            controller.quicksave()
        elif action == "quickload":
            controller.quickload()
            self._hovered_id = None
        elif action == "quit_to_menu":
            controller.quit_to_menu()
        elif action == "quit_game":
            controller.quit_game()

    def _update_hover(self, controller: UiController) -> None:
        view = controller.view
        if self._paused or view.campaign_finished or self._pointer_over_ui(self._mouse_pos):
            self._hovered_id = None
            return
        province = province_at(view.map, self._mouse_pos)
        self._hovered_id = None if province is None else province.id

    def _pointer_over_ui(self, position: tuple[int, int]) -> bool:
        if position[1] <= TOP_BAR_HEIGHT:
            return True
        return any(button.rect.collidepoint(position) for button in self._buttons)

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        view = controller.view
        fonts = controller.fonts
        theme = controller.theme
        self._renderer.render(
            surface,
            view.map,
            title_font=fonts.heading,
            label_font=fonts.small,
            small_font=fonts.tiny,
            show_title=False,
            show_legend=True,
            highlight_province=(
                None if self._paused or view.campaign_finished else self._hovered_id
            ),
        )
        self._draw_top_bar(surface, controller)
        if view.campaign_finished:
            self._draw_finished(surface, controller)
            return

        self._buttons[0].label = controller.text("ui.action.advance_phase")
        self._buttons[1].label = controller.text("ui.action.end_turn")
        self._buttons[2].label = controller.text("ui.action.menu")
        self._buttons[0].enabled = view.can_advance_phase
        self._buttons[1].enabled = view.can_end_turn
        for button in self._buttons:
            button.draw(surface, fonts, theme, self._mouse_pos)

        if self._paused:
            self._draw_pause(surface, controller)
        elif self._hovered_id is not None:
            self._draw_tooltip(surface, controller)

    def _draw_top_bar(self, surface: pygame.Surface, controller: UiController) -> None:
        view = controller.view
        fonts = controller.fonts
        theme = controller.theme
        draw_panel(
            surface,
            pygame.Rect(0, 0, SCREEN_WIDTH, TOP_BAR_HEIGHT),
            theme.panel,
        )
        pygame.draw.line(
            surface,
            theme.accent,
            (0, TOP_BAR_HEIGHT - 1),
            (SCREEN_WIDTH, TOP_BAR_HEIGHT - 1),
            1,
        )

        name = fonts.heading.render(view.player_name, True, theme.text)
        surface.blit(name, (MARGIN, 4))
        stage = fonts.small.render(view.life_stage_name, True, theme.text_muted)
        surface.blit(stage, (MARGIN, 40))

        draw_text_centered(
            surface,
            [view.date.label],
            fonts.body,
            theme.text,
            (SCREEN_WIDTH // 2, TOP_BAR_HEIGHT // 2),
        )

        status = controller.text("ui.topbar.status").format(
            turn=controller.text("ui.topbar.turn_format").format(
                label=view.turn_label,
                index=view.turn_index,
            ),
            phase=controller.text("ui.topbar.phase_format").format(phase=view.phase_name),
            ap=controller.text("ui.topbar.ap_format").format(
                label=view.ap_label,
                remaining=view.ap_remaining,
                total=view.ap_total,
            ),
        )
        status_image = fonts.small.render(status, True, theme.text)
        surface.blit(
            status_image,
            (
                SCREEN_WIDTH - MARGIN - status_image.get_width(),
                (TOP_BAR_HEIGHT - status_image.get_height()) // 2,
            ),
        )

    def _draw_tooltip(self, surface: pygame.Surface, controller: UiController) -> None:
        view = controller.view
        province = next(
            (row for row in view.map.provinces if row.id == self._hovered_id),
            None,
        )
        if province is None:
            return
        names = {row.id: row.name for row in view.map.provinces}
        if province.owner_name is None:
            owner_line = controller.text("ui.tooltip.owner_unknown")
        else:
            owner_line = controller.text("ui.tooltip.owner").format(owner=province.owner_name)
        lines = [
            owner_line,
            controller.text("ui.tooltip.region").format(region=province.proconsulship_name),
        ]
        if province.neighbors:
            separator = controller.text("ui.tooltip.separator")
            neighbors = separator.join(names.get(row, row) for row in province.neighbors)
            lines.append(controller.text("ui.tooltip.neighbors").format(neighbors=neighbors))
        if province.contested:
            lines.append(controller.text("ui.tooltip.contested"))
        Tooltip(title=province.name, lines=tuple(lines)).draw(
            surface,
            controller.fonts,
            controller.theme,
            self._mouse_pos,
        )

    def _draw_pause(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill(theme.overlay)
        surface.blit(overlay, (0, 0))
        panel = pygame.Rect(
            (SCREEN_WIDTH - _PAUSE_WIDTH) // 2,
            (SCREEN_HEIGHT - _PAUSE_HEIGHT) // 2,
            _PAUSE_WIDTH,
            _PAUSE_HEIGHT,
        )
        draw_panel(surface, panel, theme.panel, border=theme.accent, radius=10)
        draw_text_centered(
            surface,
            [controller.text("ui.pause.title")],
            fonts.heading,
            theme.text,
            (panel.centerx, panel.y + 52),
        )
        labels = (
            controller.text("ui.pause.resume"),
            controller.text("ui.pause.quicksave"),
            controller.text("ui.pause.quickload"),
            controller.text("ui.pause.quit_to_menu"),
            controller.text("ui.pause.quit_game"),
        )
        for button, label in zip(self._pause_buttons, labels, strict=True):
            button.label = label
            button.draw(surface, fonts, theme, self._mouse_pos)

    def _draw_finished(self, surface: pygame.Surface, controller: UiController) -> None:
        view = controller.view
        fonts = controller.fonts
        theme = controller.theme
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill(theme.overlay)
        surface.blit(overlay, (0, 0))
        panel = pygame.Rect(
            (SCREEN_WIDTH - _FINISHED_WIDTH) // 2,
            (SCREEN_HEIGHT - _FINISHED_HEIGHT) // 2,
            _FINISHED_WIDTH,
            _FINISHED_HEIGHT,
        )
        draw_panel(surface, panel, theme.panel, border=theme.accent, radius=10)
        draw_text_centered(
            surface,
            [controller.text("ui.finished.title")],
            fonts.heading,
            theme.text,
            (panel.centerx, panel.y + 92),
        )
        date = controller.text("ui.finished.date_format").format(
            year=view.date.year,
            era=view.date.era,
        )
        draw_text_centered(
            surface,
            [date],
            fonts.body,
            theme.text_muted,
            (panel.centerx, panel.y + 164),
        )
        self._finished_button.label = controller.text("ui.finished.to_menu")
        self._finished_button.draw(surface, fonts, theme, self._mouse_pos)
