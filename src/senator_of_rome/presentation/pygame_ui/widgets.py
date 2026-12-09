"""Small reusable widgets for the Pygame shell."""

from __future__ import annotations

from dataclasses import dataclass

import pygame
from pygame.typing import ColorLike

from senator_of_rome.presentation.pygame_ui.fonts import Fonts
from senator_of_rome.presentation.pygame_ui.text import (
    draw_text_block,
    draw_text_centered,
    wrap_text,
)
from senator_of_rome.presentation.pygame_ui.theme import (
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
    Theme,
)


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill: ColorLike,
    *,
    border: ColorLike | None = None,
    radius: int = 0,
) -> None:
    """Draw a filled panel, optionally with a one-pixel border."""
    if rect.width <= 0 or rect.height <= 0:
        return
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, fill, panel.get_rect(), border_radius=radius)
    surface.blit(panel, rect.topleft)
    if border is not None:
        pygame.draw.rect(surface, border, rect, width=1, border_radius=radius)


@dataclass(slots=True)
class Button:
    """A rectangular button with an action identifier."""

    rect: pygame.Rect
    label: str
    action: str
    enabled: bool = True

    def hit(self, position: tuple[int, int]) -> bool:
        """Return whether a click at ``position`` activates this button."""
        return self.enabled and self.rect.collidepoint(position)

    def draw(
        self,
        surface: pygame.Surface,
        fonts: Fonts,
        theme: Theme,
        mouse_pos: tuple[int, int],
        *,
        selected: bool = False,
    ) -> None:
        """Draw the button in its current hover/disabled state."""
        hovered = self.enabled and self.rect.collidepoint(mouse_pos)
        if not self.enabled:
            fill = theme.button_disabled
            text_color = theme.button_text_disabled
            border = theme.button_disabled
        elif hovered:
            fill = theme.button_hover
            text_color = theme.text
            border = theme.accent
        else:
            fill = theme.button
            text_color = theme.text
            border = theme.accent
        pygame.draw.rect(surface, fill, self.rect, border_radius=6)
        pygame.draw.rect(surface, border, self.rect, width=1, border_radius=6)
        if selected and self.enabled:
            accent = pygame.Rect(self.rect.x + 8, self.rect.y + 9, 3, self.rect.height - 18)
            pygame.draw.rect(surface, theme.accent, accent, border_radius=2)
        image = fonts.body.render(self.label, True, text_color)
        surface.blit(
            image,
            (
                self.rect.centerx - image.get_width() // 2,
                self.rect.centery - image.get_height() // 2,
            ),
        )


@dataclass(slots=True)
class Toast:
    """A short-lived message drawn over the current screen."""

    message: str
    kind: str = "info"
    created_ms: int = 0
    duration_ms: int = 3000

    def expired(self, now_ms: int) -> bool:
        """Return whether the toast has outlived its duration."""
        return now_ms - self.created_ms >= self.duration_ms

    def draw(
        self,
        surface: pygame.Surface,
        fonts: Fonts,
        theme: Theme,
        now_ms: int,
    ) -> None:
        """Draw the toast at the bottom centre of the screen."""
        if self.expired(now_ms):
            return
        max_text_width = 820
        lines = wrap_text(self.message, fonts.body, max_text_width)
        text_width = max(fonts.body.size(line)[0] for line in lines)
        line_height = fonts.body.get_height()
        width = min(SCREEN_WIDTH - 80, max(320, text_width + 48))
        height = line_height * len(lines) + 10 * (len(lines) - 1) + 28
        rect = pygame.Rect(
            (SCREEN_WIDTH - width) // 2,
            SCREEN_HEIGHT - 40 - height,
            width,
            height,
        )
        color = theme.danger if self.kind == "error" else theme.accent
        draw_panel(surface, rect, theme.panel, border=color, radius=8)
        draw_text_centered(
            surface,
            lines,
            fonts.body,
            theme.text,
            rect.center,
            line_gap=10,
        )


@dataclass(frozen=True, slots=True)
class Tooltip:
    """A small information panel shown near the mouse cursor."""

    title: str
    lines: tuple[str, ...]

    def draw(
        self,
        surface: pygame.Surface,
        fonts: Fonts,
        theme: Theme,
        position: tuple[int, int],
    ) -> None:
        """Draw the tooltip, clamped to the screen and below the top bar."""
        padding = 14
        max_text_width = 392
        title_lines = wrap_text(self.title, fonts.heading, max_text_width)
        body_lines: list[str] = []
        for line in self.lines:
            body_lines.extend(wrap_text(line, fonts.small, max_text_width))
        title_width = max(
            (fonts.heading.size(line)[0] for line in title_lines),
            default=0,
        )
        body_width = max((fonts.small.size(line)[0] for line in body_lines), default=0)
        width = max(240, min(420, max(title_width, body_width) + padding * 2))
        title_height = fonts.heading.get_height() * len(title_lines)
        body_height = fonts.small.get_height() * len(body_lines)
        gap = 8 if body_lines else 0
        height = padding * 2 + title_height + gap + body_height + 4 * max(0, len(body_lines) - 1)
        x = position[0] + 18
        y = position[1] + 18
        if x + width > SCREEN_WIDTH - 12:
            x = position[0] - width - 18
        if y + height > SCREEN_HEIGHT - 12:
            y = position[1] - height - 18
        x = max(12, x)
        y = max(TOP_BAR_HEIGHT + 8, y)
        rect = pygame.Rect(x, y, width, height)
        draw_panel(surface, rect, theme.panel, border=theme.accent, radius=6)
        cursor_y = rect.y + padding
        if title_lines:
            cursor_y += draw_text_block(
                surface,
                title_lines,
                fonts.heading,
                theme.text,
                (rect.x + padding, cursor_y),
                line_gap=2,
            )
            cursor_y += gap
        if body_lines:
            draw_text_block(
                surface,
                body_lines,
                fonts.small,
                theme.text_muted,
                (rect.x + padding, cursor_y),
                line_gap=4,
            )
