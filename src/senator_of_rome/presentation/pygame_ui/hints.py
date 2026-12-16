"""Localized key hints shared by the campaign screens."""

from __future__ import annotations

import pygame

from senator_of_rome.presentation.pygame_ui.screens.base import UiController
from senator_of_rome.presentation.pygame_ui.text import draw_text_block, wrap_text
from senator_of_rome.presentation.pygame_ui.theme import MARGIN
from senator_of_rome.presentation.pygame_ui.widgets import draw_panel

_MAX_HINT_WIDTH = 1120
_HINT_PADDING_X = 12
_HINT_PADDING_Y = 6
_HINT_LINE_GAP = 2


def hint_rect(
    text: str,
    font: pygame.font.Font,
    *,
    top: int,
    left: int = MARGIN,
    max_width: int = _MAX_HINT_WIDTH,
) -> tuple[pygame.Rect, list[str]]:
    """Return the hugging panel rect and wrapped lines for one hint text.

    The panel width follows the text instead of spanning a fixed strip, so a
    short hint never leaves an empty dark band at the bottom of a screen.
    """
    max_text_width = max(1, max_width - _HINT_PADDING_X * 2)
    lines = wrap_text(text, font, max_text_width)
    text_width = max((font.size(line)[0] for line in lines), default=0)
    width = min(max_width, max(_HINT_PADDING_X * 2 + 1, text_width + _HINT_PADDING_X * 2))
    height = len(lines) * (font.get_height() + _HINT_LINE_GAP) + _HINT_PADDING_Y * 2
    return pygame.Rect(left, top, width, height), lines


def draw_hint(
    surface: pygame.Surface,
    controller: UiController,
    key: str,
    *,
    top: int,
    left: int = MARGIN,
) -> None:
    """Draw one localized key-hint strip without touching game state."""
    text = controller.text(key)
    font = controller.fonts.tiny
    rect, lines = hint_rect(text, font, top=top, left=left)
    draw_panel(surface, rect, controller.theme.panel, radius=6)
    draw_text_block(
        surface,
        lines,
        font,
        controller.theme.text_muted,
        (rect.x + _HINT_PADDING_X, rect.y + _HINT_PADDING_Y),
        line_gap=_HINT_LINE_GAP,
    )
