"""The senator's desk: letters, replies, actions and letter topics."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from senator_of_rome.application.views.narrative_view import (
    LetterNarrativeView,
    NarrativeAvailability,
    NarrativeDeskState,
    NarrativeStatusView,
)
from senator_of_rome.application.views.player_view import LetterView, ReplyOptionView
from senator_of_rome.presentation.pygame_ui.fonts import Fonts
from senator_of_rome.presentation.pygame_ui.hints import draw_hint
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import (
    draw_text_centered,
    draw_text_paragraphs,
    text_paragraphs_height,
    wrap_paragraphs,
)
from senator_of_rome.presentation.pygame_ui.theme import (
    BUTTON_HEIGHT,
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
    Theme,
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

_DETAIL_HEADER_TOP = 18
_DETAIL_BOTTOM_PADDING = 16
_DETAIL_SEPARATOR_GAP = 10
_DETAIL_HINT_GAP = 16
_DETAIL_ACTION_WIDTH = 260
_DETAIL_RETRY_WIDTH = 220
_DETAIL_SCROLL_STEP = 72
_DETAIL_TEXT_GAP = 8
_DETAIL_PARAGRAPH_GAP = 12
_DETAIL_SECTION_GAP = 18


def _topics_top(panel: pygame.Rect, action_count: int) -> int:
    """Return the first pixel row of the letter-topic block.

    Topics start below the action list instead of at the panel midpoint:
    all ten topics must stay inside the panel in every phase.
    """
    actions_bottom = (
        _ACTIONS_TOP + action_count * _ACTION_ROW_STEP if action_count else _EMPTY_ACTIONS_BOTTOM
    )
    return panel.y + max(_TOPICS_MIN_TOP, actions_bottom + _TOPICS_GAP)


def _detail_rect() -> pygame.Rect:
    list_rect = pygame.Rect(MARGIN, _CONTENT_TOP, _LIST_WIDTH, _CONTENT_HEIGHT)
    return pygame.Rect(
        list_rect.right + _PANEL_GAP,
        _CONTENT_TOP,
        _DETAIL_WIDTH,
        _CONTENT_HEIGHT,
    )


@dataclass(frozen=True, slots=True)
class _LayoutLabels:
    action: str
    loading: str
    retry: str
    heading_llm: str
    heading_template: str
    degraded_heading: str
    original_shown: str
    misconfigured: str
    reason: str
    no_actions: str


@dataclass(frozen=True, slots=True)
class _TextSpan:
    paragraphs: tuple[tuple[str, ...], ...]
    y: int
    font_role: str
    color: str
    line_gap: int
    paragraph_gap: int


@dataclass(frozen=True, slots=True)
class _BodyButton:
    rect: pygame.Rect
    label: str
    action: str
    enabled: bool


@dataclass(frozen=True, slots=True)
class _ReplyButton:
    reply: ReplyOptionView
    rect: pygame.Rect


@dataclass(frozen=True, slots=True)
class _DetailLayout:
    title: str
    meta: str
    panel: pygame.Rect
    title_y: int
    meta_y: int
    body_rect: pygame.Rect
    footer_top: int
    separator_y: int
    inner_x: int
    inner_w: int
    text_spans: tuple[_TextSpan, ...]
    body_buttons: tuple[_BodyButton, ...]
    reply_buttons: tuple[_ReplyButton, ...]
    no_replies_text: str | None
    content_height: int
    scroll: int
    max_scroll: int


def _detail_layout(
    *,
    letter: LetterView,
    narrative: LetterNarrativeView,
    status: NarrativeStatusView,
    labels: _LayoutLabels,
    fonts: Fonts,
    theme: Theme,
    panel: pygame.Rect,
    scroll: int,
) -> _DetailLayout:
    """Build shared geometry and draw data for the letter detail panel."""
    title = f"{letter.sender} · {letter.category}"
    meta = f"{letter.channel} · {letter.status}"
    title_y = panel.y + _DETAIL_HEADER_TOP
    meta_y = title_y + fonts.heading.get_height() + 4
    header_bottom = meta_y + fonts.small.get_height() + _DETAIL_HINT_GAP

    inner_x = panel.x + _TEXT_LEFT
    inner_w = panel.width - _TEXT_LEFT * 2

    replies = letter.replies
    if replies:
        footer_height = len(replies) * BUTTON_HEIGHT + max(0, len(replies) - 1) * 8
    else:
        footer_height = fonts.small.get_height()
    footer_top = panel.bottom - _DETAIL_BOTTOM_PADDING - footer_height
    separator_y = footer_top - _DETAIL_SEPARATOR_GAP
    body_bottom = separator_y - _DETAIL_HINT_GAP
    body_rect = pygame.Rect(
        inner_x,
        header_bottom,
        inner_w,
        max(1, body_bottom - header_bottom),
    )

    spans: list[_TextSpan] = []
    pending_buttons: list[tuple[pygame.Rect, str, str, bool]] = []
    y = 0

    def add_paragraphs(
        paragraphs: list[list[str]],
        *,
        font_role: str,
        color: str,
        gap_before: int = 0,
        line_gap: int = _DETAIL_TEXT_GAP,
        paragraph_gap: int = _DETAIL_PARAGRAPH_GAP,
    ) -> None:
        nonlocal y
        if not paragraphs:
            return
        y += gap_before
        font = fonts.body if font_role == "body" else fonts.small
        spans.append(
            _TextSpan(
                paragraphs=tuple(tuple(lines) for lines in paragraphs),
                y=y,
                font_role=font_role,
                color=color,
                line_gap=line_gap,
                paragraph_gap=paragraph_gap,
            )
        )
        y += text_paragraphs_height(
            paragraphs,
            font,
            line_gap=line_gap,
            paragraph_gap=paragraph_gap,
        )

    original = wrap_paragraphs(letter.text, fonts.body, inner_w)
    add_paragraphs(original, font_role="body", color=theme.text)

    if status.availability is NarrativeAvailability.MISCONFIGURED:
        notice = wrap_paragraphs(labels.misconfigured, fonts.small, inner_w)
        add_paragraphs(
            notice,
            font_role="small",
            color=theme.danger,
            gap_before=_DETAIL_SECTION_GAP,
            line_gap=4,
            paragraph_gap=8,
        )
    elif status.enabled:
        if narrative.state in (NarrativeDeskState.IDLE, NarrativeDeskState.LOADING):
            y += _DETAIL_SECTION_GAP
            if narrative.state is NarrativeDeskState.IDLE:
                label = labels.action
                enabled = narrative.can_request
            else:
                label = labels.loading
                enabled = False
            pending_buttons.append(
                (
                    pygame.Rect(inner_x, y, _DETAIL_ACTION_WIDTH, BUTTON_HEIGHT),
                    label,
                    "narrate",
                    enabled,
                )
            )
            y += BUTTON_HEIGHT
        elif narrative.state is NarrativeDeskState.READY:
            add_paragraphs(
                wrap_paragraphs(labels.heading_llm, fonts.body, inner_w),
                font_role="body",
                color=theme.accent,
                gap_before=_DETAIL_SECTION_GAP,
                line_gap=4,
                paragraph_gap=8,
            )
            add_paragraphs(
                wrap_paragraphs(narrative.text, fonts.body, inner_w),
                font_role="body",
                color=theme.text,
                gap_before=_DETAIL_TEXT_GAP,
            )
        elif narrative.state is NarrativeDeskState.DEGRADED:
            add_paragraphs(
                wrap_paragraphs(labels.degraded_heading, fonts.body, inner_w),
                font_role="body",
                color=theme.accent,
                gap_before=_DETAIL_SECTION_GAP,
                line_gap=4,
                paragraph_gap=8,
            )
            add_paragraphs(
                wrap_paragraphs(labels.reason, fonts.small, inner_w),
                font_role="small",
                color=theme.danger,
                gap_before=6,
                line_gap=4,
                paragraph_gap=8,
            )
            add_paragraphs(
                wrap_paragraphs(labels.original_shown, fonts.small, inner_w),
                font_role="small",
                color=theme.text_muted,
                gap_before=4,
                line_gap=4,
                paragraph_gap=8,
            )
            if narrative.text.strip() and narrative.text.strip() != letter.text.strip():
                add_paragraphs(
                    wrap_paragraphs(labels.heading_template, fonts.small, inner_w),
                    font_role="small",
                    color=theme.accent,
                    gap_before=12,
                    line_gap=4,
                    paragraph_gap=8,
                )
                add_paragraphs(
                    wrap_paragraphs(narrative.text, fonts.small, inner_w),
                    font_role="small",
                    color=theme.text,
                    gap_before=6,
                    line_gap=4,
                    paragraph_gap=8,
                )
            if narrative.can_retry:
                y += 12
                pending_buttons.append(
                    (
                        pygame.Rect(inner_x, y, _DETAIL_RETRY_WIDTH, BUTTON_HEIGHT),
                        labels.retry,
                        "retry",
                        True,
                    )
                )
                y += BUTTON_HEIGHT

    content_height = y
    max_scroll = max(0, content_height - body_rect.height)
    clamped_scroll = max(0, min(scroll, max_scroll))
    shift = body_rect.y - clamped_scroll
    body_buttons = tuple(
        _BodyButton(
            rect=rect.move(0, shift),
            label=label,
            action=action,
            enabled=enabled,
        )
        for rect, label, action, enabled in pending_buttons
    )
    reply_buttons = tuple(
        _ReplyButton(
            reply=reply,
            rect=pygame.Rect(
                inner_x,
                footer_top + index * (BUTTON_HEIGHT + 8),
                inner_w,
                BUTTON_HEIGHT,
            ),
        )
        for index, reply in enumerate(replies)
    )
    return _DetailLayout(
        title=title,
        meta=meta,
        panel=panel,
        title_y=title_y,
        meta_y=meta_y,
        body_rect=body_rect,
        footer_top=footer_top,
        separator_y=separator_y,
        inner_x=inner_x,
        inner_w=inner_w,
        text_spans=tuple(spans),
        body_buttons=body_buttons,
        reply_buttons=reply_buttons,
        no_replies_text=None if replies else labels.no_actions,
        content_height=content_height,
        scroll=clamped_scroll,
        max_scroll=max_scroll,
    )


class DeskScreen(Screen):
    """Read letters, answer them, act and write letters without leaving the desk."""

    def __init__(self) -> None:
        self._mouse_pos: tuple[int, int] = (0, 0)
        self._selected_id: str | None = None
        self._letter_offset = 0
        self._detail_scroll = 0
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
            if not self._scroll_detail(event.y, controller):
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
        detail_rect = _detail_rect()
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

    def _detail_labels(
        self,
        controller: UiController,
        narrative: LetterNarrativeView,
        status: NarrativeStatusView,
    ) -> _LayoutLabels:
        reason_key = narrative.reason_key or "ui.desk.narrative.reason.generic"
        notice_key = status.notice_key
        return _LayoutLabels(
            action=controller.text("ui.desk.narrative.action"),
            loading=controller.text("ui.desk.narrative.loading"),
            retry=controller.text("ui.desk.narrative.retry"),
            heading_llm=controller.text("ui.desk.narrative.heading_llm"),
            heading_template=controller.text("ui.desk.narrative.heading_template"),
            degraded_heading=controller.text("ui.desk.narrative.degraded_heading"),
            original_shown=controller.text("ui.desk.narrative.original_shown"),
            misconfigured=(
                controller.text(notice_key)
                if notice_key is not None
                else controller.text("ui.desk.narrative.misconfigured")
            ),
            reason=controller.text(reason_key),
            no_actions=controller.text("ui.desk.no_actions"),
        )

    def _build_detail_layout(
        self,
        controller: UiController,
        panel: pygame.Rect,
        letter: LetterView,
    ) -> _DetailLayout:
        status = controller.narrative_status()
        narrative = controller.letter_narrative(letter.id)
        return _detail_layout(
            letter=letter,
            narrative=narrative,
            status=status,
            labels=self._detail_labels(controller, narrative, status),
            fonts=controller.fonts,
            theme=controller.theme,
            panel=panel,
            scroll=self._detail_scroll,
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
        layout = self._build_detail_layout(controller, panel, letter)
        self._detail_scroll = layout.scroll

        heading = fonts.heading.render(layout.title, True, theme.text)
        surface.blit(heading, (layout.inner_x, layout.title_y))
        surface.blit(
            fonts.small.render(layout.meta, True, theme.text_muted),
            (layout.inner_x, layout.meta_y),
        )

        previous_clip = surface.get_clip()
        surface.set_clip(layout.body_rect)
        for span in layout.text_spans:
            font = fonts.body if span.font_role == "body" else fonts.small
            draw_text_paragraphs(
                surface,
                [list(paragraph) for paragraph in span.paragraphs],
                font,
                span.color,
                (layout.inner_x, layout.body_rect.y + span.y - layout.scroll),
                line_gap=span.line_gap,
                paragraph_gap=span.paragraph_gap,
            )
        for body_button in layout.body_buttons:
            button = Button(
                body_button.rect,
                body_button.label,
                body_button.action,
                enabled=body_button.enabled,
            )
            button.draw(surface, fonts, theme, self._mouse_pos)
        surface.set_clip(previous_clip)

        pygame.draw.line(
            surface,
            theme.button,
            (layout.inner_x, layout.separator_y),
            (layout.inner_x + layout.inner_w, layout.separator_y),
            width=1,
        )
        if layout.no_replies_text is not None:
            surface.blit(
                fonts.small.render(layout.no_replies_text, True, theme.text_muted),
                (layout.inner_x, layout.footer_top),
            )
        for reply_button in layout.reply_buttons:
            reply = reply_button.reply
            button = Button(
                reply_button.rect,
                f"{reply.label} · {reply.ap_label}",
                reply.id,
                enabled=reply.enabled,
            )
            button.draw(surface, fonts, theme, self._mouse_pos)

        if layout.max_scroll > 0:
            track = pygame.Rect(panel.right - 10, layout.body_rect.y, 4, layout.body_rect.height)
            pygame.draw.rect(surface, theme.button, track, border_radius=2)
            visible_ratio = layout.body_rect.height / max(1, layout.content_height)
            thumb_height = max(24, int(track.height * min(1.0, visible_ratio)))
            travel = max(0, track.height - thumb_height)
            thumb_y = track.y + int(travel * (layout.scroll / layout.max_scroll))
            pygame.draw.rect(
                surface,
                theme.accent,
                pygame.Rect(track.x, thumb_y, track.width, thumb_height),
                border_radius=2,
            )

    def _selected_letter(self, controller: UiController) -> LetterView | None:
        if self._selected_id is None:
            return None
        return next(
            (letter for letter in controller.view.letters if letter.id == self._selected_id),
            None,
        )

    def _select_letter(self, letter_id: str | None) -> None:
        if letter_id != self._selected_id:
            self._selected_id = letter_id
            self._detail_scroll = 0

    def _select_default(self, controller: UiController) -> None:
        for letter in controller.view.letters:
            if letter.unread:
                self._select_letter(letter.id)
                return
        first = controller.view.letters[0].id if controller.view.letters else None
        self._select_letter(first)

    def _ensure_selection(self, controller: UiController) -> None:
        if self._selected_letter(controller) is None:
            self._select_default(controller)

    def _scroll_letters(self, direction: int, controller: UiController) -> None:
        maximum = max(0, len(controller.view.letters) - _ROWS_VISIBLE)
        self._letter_offset = max(0, min(maximum, self._letter_offset - direction))

    def _scroll_detail(self, direction: int, controller: UiController) -> bool:
        panel = _detail_rect()
        if not panel.collidepoint(self._mouse_pos):
            return False
        letter = self._selected_letter(controller)
        if letter is None:
            return True
        layout = self._build_detail_layout(controller, panel, letter)
        if layout.max_scroll <= 0:
            return True
        self._detail_scroll = max(
            0,
            min(layout.max_scroll, layout.scroll - direction * _DETAIL_SCROLL_STEP),
        )
        return True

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
                self._select_letter(row_letter.id)
                if row_letter.unread:
                    controller.read_message(row_letter.id)
                return

        detail_rect = _detail_rect()
        selected = self._selected_letter(controller)
        if selected is not None:
            layout = self._build_detail_layout(controller, detail_rect, selected)
            for body_button in layout.body_buttons:
                visible_rect = body_button.rect.clip(layout.body_rect)
                if visible_rect.collidepoint(position):
                    if body_button.enabled:
                        if body_button.action == "narrate":
                            controller.request_letter_narrative(selected.id)
                        elif body_button.action == "retry":
                            controller.retry_letter_narrative(selected.id)
                    return
            for reply_button in layout.reply_buttons:
                if reply_button.rect.collidepoint(position):
                    if reply_button.reply.enabled:
                        controller.answer_message(selected.id, reply_button.reply.id)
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
