"""Text wrapping and drawing helpers for the Pygame shell."""

from __future__ import annotations

import pygame
from pygame.typing import ColorLike


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """Split ``text`` into lines that fit ``max_width``."""
    words = text.split()
    if not words:
        return [text]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and font.size(candidate)[0] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_text_centered(
    surface: pygame.Surface,
    lines: list[str],
    font: pygame.font.Font,
    color: ColorLike,
    center: tuple[int, int],
    *,
    line_gap: int = 2,
) -> None:
    """Draw ``lines`` centered horizontally around ``center``."""
    heights = [font.size(line)[1] for line in lines]
    total = sum(heights) + line_gap * (len(lines) - 1)
    y = center[1] - total // 2
    for line, height in zip(lines, heights, strict=True):
        image = font.render(line, True, color)
        surface.blit(image, (center[0] - image.get_width() // 2, y))
        y += height + line_gap


def draw_text_block(
    surface: pygame.Surface,
    lines: list[str],
    font: pygame.font.Font,
    color: ColorLike,
    position: tuple[int, int],
    *,
    line_gap: int = 4,
) -> int:
    """Draw left-aligned lines and return the used height."""
    x, y = position
    used = 0
    for line in lines:
        image = font.render(line, True, color)
        surface.blit(image, (x, y + used))
        used += image.get_height() + line_gap
    return max(0, used - line_gap)
