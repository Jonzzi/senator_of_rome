"""The senator's desk: letters, replies, actions and letter topics."""

from __future__ import annotations

import pygame

from senator_of_rome.application.views.player_view import LetterView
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
_LIST_WIDTH = 500
_DETAIL_WIDTH = 600
_RIGHT_WIDTH = SCREEN_WIDTH - MARGIN * 2 - _LIST_WIDTH - _DETAIL_WIDTH - _PANEL_GAP * 2
_ROW_HEIGHT = 64
_ROW_GAP = 8
_ROWS_VISIBLE = 8
_TEXT_LEFT = 20
_ACTIONS_TOP = 56
_ACTION_ROW_STEP = BUTTON_HEIGHT + 8
_EMPTY_ACTIONS_BOTTOM = 80
_TOPICS_MIN_TOP = 120
_TOPICS_GAP = 24
_CLOSE_WIDTH = 160
_ARCHIVE_WIDTH = 200
_END_TURN_WIDTH = 180
_ADVANCE_WIDTH = 220
_OBLIGATIONS_WIDTH = 160
_BOTTOM_GAP = 12


def _topics_top(panel: pygame.Rect, action_count: int) -> int:
    """Return the first pixel row of the letter-topic block.

    Topics start below the action list instead of at the panel midpoint:
    all ten topics must stay inside the panel in every phase.
    """
    actions_bottom = (
        _ACTIONS_TOP + action_count * _ACTION_ROW_STEP if action_count else _EMPTY_ACTIONS_BOTTOM
    )
    return panel.y + max(_TOPICS_MIN_TOP, actions_bottom + _TOPICS_GAP)


class DeskScreen(Screen):
    """Read letters, answer them, act and write letters without leaving the desk."""

    def __init__(self) -> None:
        self._mouse_pos: tuple[int, int] = (0, 0)
        self._selected_id: str | None = None
        self._letter_offset = 0
        close_x = SCREEN_WIDTH - MARGIN - _CLOSE_WIDTH
        archive_x = close_x - _BOTTOM_GAP - _ARCHIVE_WIDTH
        end_turn_x = archive_x - _BOTTOM_GAP - _END_TURN_WIDTH
        advance_x = end_turn_x - _BOTTOM_GAP - _ADVANCE_WIDTH
        obligations_x = advance_x - _BOTTOM_GAP - _OBLIGATIONS_WIDTH
        bottom_y = SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT
        self._close_button = Button(
            pygame.Rect(close_x, bottom_y, _CLOSE_WIDTH, BUTTON_HEIGHT),
            "",
            "close",
        )
        self._archive_button = Button(
            pygame.Rect(archive_x, bottom_y, _ARCHIVE_WIDTH, BUTTON_HEIGHT),
            "",
            "archive",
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
        self._obligations_button = Button(
            pygame.Rect(obligations_x, bottom_y, _OBLIGATIONS_WIDTH, BUTTON_HEIGHT),
            "",
            "obligations",
        )

    def on_enter(self, controller: UiController) -> None:
        self._select_default(controller)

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
            self._scroll_letters(event.y, controller)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self._handle_click(event.pos, controller)

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        theme = controller.theme
        fonts = controller.fonts
        surface.fill(theme.background)
        draw_top_bar(surface, controller)
        self._ensure_selection(controller)

        list_rect = pygame.Rect(MARGIN, _CONTENT_TOP, _LIST_WIDTH, _CONTENT_HEIGHT)
        detail_rect = pygame.Rect(
            list_rect.right + _PANEL_GAP,
            _CONTENT_TOP,
            _DETAIL_WIDTH,
            _CONTENT_HEIGHT,
        )
        right_rect = pygame.Rect(
            detail_rect.right + _PANEL_GAP,
            _CONTENT_TOP,
            _RIGHT_WIDTH,
            _CONTENT_HEIGHT,
        )
        for rect in (list_rect, detail_rect, right_rect):
            draw_panel(surface, rect, theme.panel_soft, border=theme.accent, radius=8)

        self._draw_letter_list(surface, controller, list_rect)
        self._draw_letter_detail(surface, controller, detail_rect)
        self._draw_actions(surface, controller, right_rect)
        self._draw_topics(surface, controller, right_rect)

        self._close_button.label = controller.text("ui.desk.close")
        self._close_button.draw(surface, fonts, theme, self._mouse_pos)
        letter = self._selected_letter(controller)
        self._archive_button.label = controller.text(
            "ui.desk.archived" if letter is not None and letter.archived else "ui.desk.archive"
        )
        self._archive_button.enabled = letter is not None and letter.can_archive
        self._archive_button.draw(surface, fonts, theme, self._mouse_pos)
        view = controller.view
        self._advance_button.label = controller.text("ui.action.advance_phase")
        self._advance_button.enabled = view.can_advance_phase
        self._advance_button.draw(surface, fonts, theme, self._mouse_pos)
        self._obligations_button.label = controller.text("ui.map.obligations_empty")
        self._obligations_button.draw(surface, fonts, theme, self._mouse_pos)
        self._end_turn_button.label = controller.text("ui.action.end_turn")
        self._end_turn_button.enabled = view.can_end_turn
        self._end_turn_button.draw(surface, fonts, theme, self._mouse_pos)
        draw_hint(
            surface,
            controller,
            "ui.hint.desk",
            top=SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT + 6,
        )

        if not controller.view.letters:
            draw_text_centered(
                surface,
                [controller.text("ui.desk.no_messages")],
                fonts.body,
                theme.text_muted,
                list_rect.center,
            )

    # -- letters ----------------------------------------------------------

    def _visible_letters(self, controller: UiController) -> tuple[LetterView, ...]:
        letters = controller.view.letters
        start = min(self._letter_offset, max(0, len(letters) - _ROWS_VISIBLE))
        return tuple(letters[start : start + _ROWS_VISIBLE])

    def _letter_row_rect(self, index: int, panel: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(
            panel.x + 12,
            panel.y + 64 + index * (_ROW_HEIGHT + _ROW_GAP),
            panel.width - 24,
            _ROW_HEIGHT,
        )

    def _draw_letter_list(
        self,
        surface: pygame.Surface,
        controller: UiController,
        panel: pygame.Rect,
    ) -> None:
        fonts = controller.fonts
        theme = controller.theme
        heading = fonts.heading.render(
            controller.text("ui.desk.messages"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + _TEXT_LEFT, panel.y + 18))
        letters = self._visible_letters(controller)
        for index, letter in enumerate(letters):
            button = Button(
                self._letter_row_rect(index, panel),
                f"{letter.sender} · {letter.status}",
                letter.id,
            )
            button.enabled = True
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=letter.id == self._selected_id,
            )

    def _draw_letter_detail(
        self,
        surface: pygame.Surface,
        controller: UiController,
        panel: pygame.Rect,
    ) -> None:
        fonts = controller.fonts
        theme = controller.theme
        letter = self._selected_letter(controller)
        if letter is None:
            return
        x = panel.x + _TEXT_LEFT
        y = panel.y + 18
        title = f"{letter.sender} · {letter.category}"
        heading = fonts.heading.render(title, True, theme.text)
        surface.blit(heading, (x, y))
        y += heading.get_height() + 4
        meta = f"{letter.channel} · {letter.status}"
        surface.blit(fonts.small.render(meta, True, theme.text_muted), (x, y))
        y += fonts.small.get_height() + 18

        lines = wrap_text(letter.text, fonts.body, panel.width - _TEXT_LEFT * 2)
        used = draw_text_block(
            surface,
            lines,
            fonts.body,
            theme.text,
            (x, y),
            line_gap=8,
        )
        y += used + 24

        for index, reply in enumerate(letter.replies):
            rect = pygame.Rect(
                x,
                y + index * (BUTTON_HEIGHT + 8),
                panel.width - _TEXT_LEFT * 2,
                BUTTON_HEIGHT,
            )
            button = Button(rect, f"{reply.label} · {reply.ap_label}", reply.id)
            button.enabled = reply.enabled
            button.draw(surface, fonts, theme, self._mouse_pos)
        if not letter.replies:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.desk.no_actions"),
                    True,
                    theme.text_muted,
                ),
                (x, y),
            )

    def _selected_letter(self, controller: UiController) -> LetterView | None:
        if self._selected_id is None:
            return None
        return next(
            (letter for letter in controller.view.letters if letter.id == self._selected_id),
            None,
        )

    def _select_default(self, controller: UiController) -> None:
        for letter in controller.view.letters:
            if letter.unread:
                self._selected_id = letter.id
                return
        self._selected_id = controller.view.letters[0].id if controller.view.letters else None

    def _ensure_selection(self, controller: UiController) -> None:
        if self._selected_letter(controller) is None:
            self._select_default(controller)

    def _scroll_letters(self, direction: int, controller: UiController) -> None:
        maximum = max(0, len(controller.view.letters) - _ROWS_VISIBLE)
        self._letter_offset = max(0, min(maximum, self._letter_offset - direction))

    # -- actions and topics ----------------------------------------------

    def _draw_actions(
        self,
        surface: pygame.Surface,
        controller: UiController,
        panel: pygame.Rect,
    ) -> None:
        fonts = controller.fonts
        theme = controller.theme
        heading = fonts.heading.render(
            controller.text("ui.desk.actions"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + _TEXT_LEFT, panel.y + 18))
        if not controller.view.actions:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.desk.no_actions"),
                    True,
                    theme.text_muted,
                ),
                (panel.x + _TEXT_LEFT, panel.y + 58),
            )
            return
        for index, action in enumerate(controller.view.actions):
            rect = pygame.Rect(
                panel.x + 12,
                panel.y + _ACTIONS_TOP + index * _ACTION_ROW_STEP,
                panel.width - 24,
                BUTTON_HEIGHT,
            )
            label = f"{action.name} · {action.ap_label}" if action.cost_ap else action.name
            button = Button(rect, label, action.id)
            button.enabled = action.enabled
            button.draw(surface, fonts, theme, self._mouse_pos)

    def _draw_topics(
        self,
        surface: pygame.Surface,
        controller: UiController,
        panel: pygame.Rect,
    ) -> None:
        fonts = controller.fonts
        theme = controller.theme
        top = _topics_top(panel, len(controller.view.actions))
        heading = fonts.heading.render(
            controller.text("ui.desk.letter_topics"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + _TEXT_LEFT, top + 14))
        if not controller.view.letter_topics:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.desk.no_topics"),
                    True,
                    theme.text_muted,
                ),
                (panel.x + _TEXT_LEFT, top + 54),
            )
            return
        for index, topic in enumerate(controller.view.letter_topics):
            rect = pygame.Rect(
                panel.x + 12,
                top + 52 + index * (BUTTON_HEIGHT + 8),
                panel.width - 24,
                BUTTON_HEIGHT,
            )
            label = f"{topic.name} · {topic.ap_label}" if topic.cost_ap else topic.name
            button = Button(rect, label, topic.id)
            button.enabled = topic.enabled
            button.draw(surface, fonts, theme, self._mouse_pos)

    # -- input ------------------------------------------------------------

    def _archive_selected(self, controller: UiController) -> None:
        letter = self._selected_letter(controller)
        if letter is not None and letter.can_archive:
            controller.archive_message(letter.id)

    def _handle_key(self, key: int, controller: UiController) -> None:
        if key == pygame.K_ESCAPE or key == pygame.K_l:
            controller.close_desk()
        elif key == pygame.K_a:
            self._archive_selected(controller)
        elif key == pygame.K_o:
            controller.open_obligations()
        elif key == pygame.K_SPACE and controller.view.can_advance_phase:
            controller.advance_phase()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and controller.view.can_end_turn:
            controller.end_turn()
        elif key == pygame.K_F5:
            controller.quicksave()
        elif key == pygame.K_F9:
            controller.quickload()

    def _handle_click(
        self,
        position: tuple[int, int],
        controller: UiController,
    ) -> None:
        if self._close_button.hit(position):
            controller.close_desk()
            return
        if self._archive_button.hit(position):
            self._archive_selected(controller)
            return
        if self._advance_button.hit(position):
            controller.advance_phase()
            return
        if self._obligations_button.hit(position):
            controller.open_obligations()
            return
        if self._end_turn_button.hit(position):
            controller.end_turn()
            self._ensure_selection(controller)
            return
        list_rect = pygame.Rect(MARGIN, _CONTENT_TOP, _LIST_WIDTH, _CONTENT_HEIGHT)
        letters = self._visible_letters(controller)
        for index, row_letter in enumerate(letters):
            if self._letter_row_rect(index, list_rect).collidepoint(position):
                self._selected_id = row_letter.id
                if row_letter.unread:
                    controller.read_message(row_letter.id)
                return

        detail_rect = pygame.Rect(
            list_rect.right + _PANEL_GAP,
            _CONTENT_TOP,
            _DETAIL_WIDTH,
            _CONTENT_HEIGHT,
        )
        selected = self._selected_letter(controller)
        if selected is not None:
            x = detail_rect.x + _TEXT_LEFT
            y = detail_rect.y + 18
            y += controller.fonts.heading.get_height() + 4
            y += controller.fonts.small.get_height() + 18
            text_lines = wrap_text(
                selected.text,
                controller.fonts.body,
                detail_rect.width - _TEXT_LEFT * 2,
            )
            y += sum(controller.fonts.body.get_height() + 8 for _ in text_lines)
            for index, reply in enumerate(selected.replies):
                rect = pygame.Rect(
                    x,
                    y + index * (BUTTON_HEIGHT + 8),
                    detail_rect.width - _TEXT_LEFT * 2,
                    BUTTON_HEIGHT,
                )
                if rect.collidepoint(position):
                    if reply.enabled:
                        controller.answer_message(selected.id, reply.id)
                    return

        right_rect = pygame.Rect(
            detail_rect.right + _PANEL_GAP,
            _CONTENT_TOP,
            _RIGHT_WIDTH,
            _CONTENT_HEIGHT,
        )
        for index, action in enumerate(controller.view.actions):
            rect = pygame.Rect(
                right_rect.x + 12,
                right_rect.y + 56 + index * (BUTTON_HEIGHT + 8),
                right_rect.width - 24,
                BUTTON_HEIGHT,
            )
            if rect.collidepoint(position):
                if action.enabled:
                    controller.perform_action(action.id)
                return
        top = _topics_top(right_rect, len(controller.view.actions))
        for index, topic in enumerate(controller.view.letter_topics):
            rect = pygame.Rect(
                right_rect.x + 12,
                top + 52 + index * (BUTTON_HEIGHT + 8),
                right_rect.width - 24,
                BUTTON_HEIGHT,
            )
            if rect.collidepoint(position):
                if topic.enabled:
                    controller.write_letter(topic.id)
                return
