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


def wrap_paragraphs(
    text: str,
    font: pygame.font.Font,
    max_width: int,
) -> list[list[str]]:
    """Wrap paragraphs, preserving blank-line separators as separate blocks."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = [part.strip() for part in normalized.split("\n\n") if part.strip()]
    if not parts:
        return []
    return [wrap_text(part, font, max_width) for part in parts]


def text_paragraphs_height(
    paragraphs: list[list[str]],
    font: pygame.font.Font,
    *,
    line_gap: int = 4,
    paragraph_gap: int = 12,
) -> int:
    """Return the height used by :func:`draw_text_paragraphs`."""
    total = 0
    non_empty = [lines for lines in paragraphs if lines]
    for index, lines in enumerate(non_empty):
        total += len(lines) * font.get_height() + max(0, len(lines) - 1) * line_gap
        if index < len(non_empty) - 1:
            total += paragraph_gap
    return total


def draw_text_paragraphs(
    surface: pygame.Surface,
    paragraphs: list[list[str]],
    font: pygame.font.Font,
    color: ColorLike,
    position: tuple[int, int],
    *,
    line_gap: int = 4,
    paragraph_gap: int = 12,
) -> int:
    """Draw wrapped paragraphs and return their used height."""
    x, y = position
    used = 0
    non_empty = [lines for lines in paragraphs if lines]
    line_height = font.get_height()
    for paragraph_index, lines in enumerate(non_empty):
        for line_index, line in enumerate(lines):
            image = font.render(line, True, color)
            surface.blit(image, (x, y))
            y += line_height
            used += line_height
            if line_index < len(lines) - 1:
                y += line_gap
                used += line_gap
        if paragraph_index < len(non_empty) - 1:
            y += paragraph_gap
            used += paragraph_gap
    return used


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
