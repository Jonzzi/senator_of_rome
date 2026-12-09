"""Fixed layout constants and colours for the Pygame shell."""

from __future__ import annotations

from dataclasses import dataclass

SCREEN_WIDTH = 1920
SCREEN_HEIGHT = 1080
TOP_BAR_HEIGHT = 64
MARGIN = 24
BUTTON_HEIGHT = 40


@dataclass(frozen=True, slots=True)
class Theme:
    """Visual constants shared by screens and widgets."""

    background: str = "#0e1822"
    panel: tuple[int, int, int, int] = (12, 20, 28, 232)
    panel_soft: tuple[int, int, int, int] = (12, 20, 28, 190)
    text: str = "#f3ead8"
    text_muted: str = "#aec5d4"
    accent: str = "#d9c9a3"
    highlight: str = "#f0c419"
    danger: str = "#d96c5f"
    success: str = "#8fbf7f"
    button: str = "#243645"
    button_hover: str = "#2f4a5e"
    button_disabled: str = "#1b2833"
    button_text_disabled: str = "#6c7f8d"
    overlay: tuple[int, int, int, int] = (4, 8, 12, 190)
    shadow: tuple[int, int, int, int] = (0, 0, 0, 120)


THEME = Theme()
