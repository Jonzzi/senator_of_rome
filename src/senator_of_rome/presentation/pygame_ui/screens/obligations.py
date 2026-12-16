"""The deeds screen: open obligations and the family chronicle."""

from __future__ import annotations

import pygame

from senator_of_rome.application.views.player_view import ObligationView
from senator_of_rome.presentation.pygame_ui.hints import draw_hint
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import (
    draw_text_block,
    draw_text_centered,
    wrap_text,
)
from senator_of_rome.presentation.pygame_ui.theme import (
    BUTTON_HEIGHT,
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
)
from senator_of_rome.presentation.pygame_ui.top_bar import draw_top_bar
from senator_of_rome.presentation.pygame_ui.widgets import Button, draw_panel

_CONTENT_TOP = TOP_BAR_HEIGHT + MARGIN
_CONTENT_HEIGHT = SCREEN_HEIGHT - _CONTENT_TOP - MARGIN - BUTTON_HEIGHT - MARGIN
_PANEL_GAP = 20
_LEFT_WIDTH = 900
_RIGHT_WIDTH = SCREEN_WIDTH - MARGIN * 2 - _LEFT_WIDTH - _PANEL_GAP
_TEXT_LEFT = 20
_ROW_HEIGHT = 64
_ROW_GAP = 8
_ROW_STEP = _ROW_HEIGHT + _ROW_GAP
_OPEN_TOP = 56
_OPEN_VISIBLE = 6
_CLOSED_TOP = _OPEN_TOP + _OPEN_VISIBLE * _ROW_STEP + 34
_CLOSED_VISIBLE = 4
_COMPLETE_WIDTH = 180
_COMPLETE_GAP = 12
_CLOSE_WIDTH = 160
_ARCHIVE_WIDTH = 200
_END_TURN_WIDTH = 180
_ADVANCE_WIDTH = 220
_BOTTOM_GAP = 12


class ObligationsScreen(Screen):
    """Show obligations with deadlines and the latest chronicle records."""

    def __init__(self) -> None:
        self._mouse_pos: tuple[int, int] = (0, 0)
        self._open_offset = 0
        self._closed_offset = 0
        self._chronicle_offset = 0
        close_x = SCREEN_WIDTH - MARGIN - _CLOSE_WIDTH
        end_turn_x = close_x - _BOTTOM_GAP - _END_TURN_WIDTH
        advance_x = end_turn_x - _BOTTOM_GAP - _ADVANCE_WIDTH
        bottom_y = SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT
        self._close_button = Button(
            pygame.Rect(close_x, bottom_y, _CLOSE_WIDTH, BUTTON_HEIGHT),
            "",
            "close",
        )
        self._end_turn_button = Button(
            pygame.Rect(end_turn_x, bottom_y, _END_TURN_WIDTH, BUTTON_HEIGHT),
            "",
            "end_turn",
        )
        self._advance_button = Button(
            pygame.Rect(advance_x, bottom_y, _ADVANCE_WIDTH, BUTTON_HEIGHT),
            "",
            "advance",
        )
        self._left_rect = pygame.Rect(MARGIN, _CONTENT_TOP, _LEFT_WIDTH, _CONTENT_HEIGHT)
        self._right_rect = pygame.Rect(
            self._left_rect.right + _PANEL_GAP,
            _CONTENT_TOP,
            _RIGHT_WIDTH,
            _CONTENT_HEIGHT,
        )

    def on_enter(self, controller: UiController) -> None:
        self._open_offset = 0
        self._closed_offset = 0
        self._chronicle_offset = 0

    # -- events -----------------------------------------------------------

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
            return
        if event.type == pygame.MOUSEWHEEL:
            self._scroll(self._mouse_pos, event.y, controller)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self._handle_click(event.pos, controller)

    def _handle_key(self, key: int, controller: UiController) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_o):
            controller.close_obligations()
        elif key == pygame.K_SPACE and controller.view.can_advance_phase:
            controller.advance_phase()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and controller.view.can_end_turn:
            controller.end_turn()
        elif key == pygame.K_F5:
            controller.quicksave()
        elif key == pygame.K_F9:
            controller.quickload()

    def _scroll(
        self,
        position: tuple[int, int],
        direction: int,
        controller: UiController,
    ) -> None:
        open_rect = pygame.Rect(
            self._left_rect.x,
            self._left_rect.y + _OPEN_TOP,
            self._left_rect.width,
            _OPEN_VISIBLE * _ROW_STEP,
        )
        if open_rect.collidepoint(position):
            maximum = max(0, len(_open(controller)) - _OPEN_VISIBLE)
            self._open_offset = max(0, min(maximum, self._open_offset - direction))
            return
        closed_rect = pygame.Rect(
            self._left_rect.x,
            self._left_rect.y + _CLOSED_TOP,
            self._left_rect.width,
            _CLOSED_VISIBLE * _ROW_STEP,
        )
        if closed_rect.collidepoint(position):
            maximum = max(0, len(_closed(controller)) - _CLOSED_VISIBLE)
            self._closed_offset = max(0, min(maximum, self._closed_offset - direction))
            return
        if self._right_rect.collidepoint(position):
            maximum = max(0, len(controller.view.chronicle) - 1)
            self._chronicle_offset = max(0, min(maximum, self._chronicle_offset - direction))

    # -- drawing ----------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        theme = controller.theme
        surface.fill(theme.background)
        draw_top_bar(surface, controller)
        for rect in (self._left_rect, self._right_rect):
            draw_panel(surface, rect, theme.panel_soft, border=theme.accent, radius=8)
        self._draw_obligations(surface, controller)
        self._draw_chronicle(surface, controller)

        view = controller.view
        self._close_button.label = controller.text("ui.desk.close")
        self._close_button.draw(surface, controller.fonts, theme, self._mouse_pos)
        self._advance_button.label = controller.text("ui.action.advance_phase")
        self._advance_button.enabled = view.can_advance_phase
        self._advance_button.draw(surface, controller.fonts, theme, self._mouse_pos)
        self._end_turn_button.label = controller.text("ui.action.end_turn")
        self._end_turn_button.enabled = view.can_end_turn
        self._end_turn_button.draw(surface, controller.fonts, theme, self._mouse_pos)
        draw_hint(
            surface,
            controller,
            "ui.hint.obligations",
            top=SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT + 6,
        )

    def _draw_obligations(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        open_entries = _open(controller)
        closed_entries = _closed(controller)

        heading = fonts.heading.render(
            controller.text("ui.obligations.open"),
            True,
            theme.text,
        )
        surface.blit(heading, (self._left_rect.x + _TEXT_LEFT, self._left_rect.y + 18))
        if not open_entries:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.obligations.empty_open"),
                    True,
                    theme.text_muted,
                ),
                (self._left_rect.x + _TEXT_LEFT, self._left_rect.y + _OPEN_TOP),
            )
        self._open_offset = min(self._open_offset, max(0, len(open_entries) - _OPEN_VISIBLE))
        for index in range(
            self._open_offset,
            min(len(open_entries), self._open_offset + _OPEN_VISIBLE),
        ):
            entry = open_entries[index]
            row_y = self._left_rect.y + _OPEN_TOP + (index - self._open_offset) * _ROW_STEP
            self._draw_row(surface, controller, entry, row_y, with_button=True)

        closed_heading = fonts.heading.render(
            controller.text("ui.obligations.closed"),
            True,
            theme.text,
        )
        surface.blit(
            closed_heading,
            (self._left_rect.x + _TEXT_LEFT, self._left_rect.y + _CLOSED_TOP - 34),
        )
        if not closed_entries:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.obligations.empty_closed"),
                    True,
                    theme.text_muted,
                ),
                (self._left_rect.x + _TEXT_LEFT, self._left_rect.y + _CLOSED_TOP),
            )
        self._closed_offset = min(
            self._closed_offset,
            max(0, len(closed_entries) - _CLOSED_VISIBLE),
        )
        for index in range(
            self._closed_offset,
            min(len(closed_entries), self._closed_offset + _CLOSED_VISIBLE),
        ):
            entry = closed_entries[index]
            row_y = self._left_rect.y + _CLOSED_TOP + (index - self._closed_offset) * _ROW_STEP
            self._draw_row(surface, controller, entry, row_y, with_button=False)

    def _draw_row(
        self,
        surface: pygame.Surface,
        controller: UiController,
        entry: ObligationView,
        row_y: int,
        *,
        with_button: bool,
    ) -> None:
        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(
            self._left_rect.x + 12,
            row_y,
            self._left_rect.width - 24,
            _ROW_HEIGHT,
        )
        if with_button:
            panel.width -= _COMPLETE_WIDTH + _COMPLETE_GAP
        draw_panel(surface, panel, theme.button, border=theme.accent, radius=6)
        title = fonts.body.render(entry.kind_name, True, theme.text)
        surface.blit(title, (panel.x + 14, panel.y + 8))
        meta = f"{controller.text('ui.obligations.due').format(date=entry.due_label)} · {entry.status_name}"
        surface.blit(fonts.small.render(meta, True, theme.text_muted), (panel.x + 14, panel.y + 34))
        if not with_button:
            return
        button = Button(
            pygame.Rect(
                panel.right + _COMPLETE_GAP,
                row_y + 8,
                _COMPLETE_WIDTH,
                _ROW_HEIGHT - 16,
            ),
            controller.text("ui.obligations.complete"),
            entry.id,
        )
        button.enabled = entry.can_complete
        button.draw(surface, fonts, theme, self._mouse_pos)

    def _draw_chronicle(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        heading = fonts.heading.render(
            controller.text("ui.chronicle.title"),
            True,
            theme.text,
        )
        surface.blit(heading, (self._right_rect.x + _TEXT_LEFT, self._right_rect.y + 18))
        entries = controller.view.chronicle
        if not entries:
            draw_text_centered(
                surface,
                [controller.text("ui.chronicle.empty")],
                fonts.body,
                theme.text_muted,
                self._right_rect.center,
            )
            return
        self._chronicle_offset = min(self._chronicle_offset, max(0, len(entries) - 1))
        x = self._right_rect.x + _TEXT_LEFT
        y = self._right_rect.y + 64
        bottom = self._right_rect.bottom - 16
        width = self._right_rect.width - _TEXT_LEFT * 2
        for entry in entries[self._chronicle_offset :]:
            text_lines = wrap_text(entry.text, fonts.body, width)
            block_height = (
                fonts.small.get_height() + 4 + len(text_lines) * (fonts.body.get_height() + 4)
            )
            if y + block_height > bottom:
                break
            surface.blit(
                fonts.small.render(entry.date_label, True, theme.accent),
                (x, y),
            )
            y += fonts.small.get_height() + 4
            y += draw_text_block(
                surface,
                text_lines,
                fonts.body,
                theme.text,
                (x, y),
                line_gap=4,
            )
            y += 14

    # -- input ------------------------------------------------------------

    def _handle_click(
        self,
        position: tuple[int, int],
        controller: UiController,
    ) -> None:
        if self._close_button.hit(position):
            controller.close_obligations()
            return
        if self._advance_button.hit(position):
            controller.advance_phase()
            return
        if self._end_turn_button.hit(position):
            controller.end_turn()
            return
        open_entries = _open(controller)
        for index in range(
            self._open_offset,
            min(len(open_entries), self._open_offset + _OPEN_VISIBLE),
        ):
            entry = open_entries[index]
            row_y = self._left_rect.y + _OPEN_TOP + (index - self._open_offset) * _ROW_STEP
            button = Button(
                pygame.Rect(
                    self._left_rect.x + 12 + self._left_rect.width - 24 - _COMPLETE_WIDTH,
                    row_y + 8,
                    _COMPLETE_WIDTH,
                    _ROW_HEIGHT - 16,
                ),
                "",
                entry.id,
            )
            button.enabled = entry.can_complete
            if button.hit(position):
                controller.complete_obligation(entry.id)
                return


def _open(controller: UiController) -> tuple[ObligationView, ...]:
    return tuple(entry for entry in controller.view.obligations if entry.is_open)


def _closed(controller: UiController) -> tuple[ObligationView, ...]:
    return tuple(entry for entry in controller.view.obligations if not entry.is_open)
