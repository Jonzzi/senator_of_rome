"""Cyrillic-aware font loading and the UI font set."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

FONT_CANDIDATES = (
    "PT Serif",
    "Georgia",
    "Cambria",
    "Times New Roman",
    "DejaVu Serif",
    "Liberation Serif",
    "Noto Serif",
    "Segoe UI",
    "Arial",
    "DejaVu Sans",
    "Noto Sans",
    "Liberation Sans",
)


def supports_cyrillic(font: pygame.font.Font) -> bool:
    """Return whether ``font`` has a glyph for a representative Cyrillic letter."""
    metrics = font.metrics("Я")
    return bool(metrics) and metrics[0] is not None


@lru_cache(maxsize=32)
def load_ui_font(size: int) -> pygame.font.Font:
    """Load a font that contains Cyrillic glyphs, with a safe fallback."""
    if not pygame.font.get_init():
        pygame.font.init()
    for name in FONT_CANDIDATES:
        path = pygame.font.match_font(name)
        if path is None:
            continue
        font = pygame.font.Font(path, size)
        if supports_cyrillic(font):
            return font
    # TODO(font): bundle a licensed Cyrillic font; the default font may show boxes.
    return pygame.font.Font(None, size)


@dataclass(frozen=True, slots=True)
class Fonts:
    """Font roles used by the shell."""

    title: pygame.font.Font
    heading: pygame.font.Font
    body: pygame.font.Font
    small: pygame.font.Font
    tiny: pygame.font.Font


@lru_cache(maxsize=1)
def load_fonts() -> Fonts:
    """Return the cached font set."""
    return Fonts(
        title=load_ui_font(52),
        heading=load_ui_font(30),
        body=load_ui_font(21),
        small=load_ui_font(16),
        tiny=load_ui_font(13),
    )
