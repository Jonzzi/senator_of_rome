"""Display initialisation and fatal display errors."""

from __future__ import annotations

import contextlib
import ctypes
import sys

import pygame

from senator_of_rome.application.ports.text import TextPort
from senator_of_rome.presentation.pygame_ui.theme import SCREEN_HEIGHT, SCREEN_WIDTH


class DisplayError(RuntimeError):
    """Raised when the required 1920x1080 display cannot be created."""


def enable_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness on Windows before creating a window."""
    if sys.platform != "win32":
        return
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return
    try:
        windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    with contextlib.suppress(Exception):
        windll.user32.SetProcessDPIAware()


def desktop_size() -> tuple[int, int]:
    """Return the physical size of the primary desktop."""
    sizes = pygame.display.get_desktop_sizes()
    if sizes:
        width, height = sizes[0]
        if width > 0 and height > 0:
            return width, height
    info = pygame.display.Info()
    return info.current_w, info.current_h


def require_display_size(width: int, height: int, text: TextPort) -> None:
    """Raise a localized :class:`DisplayError` when the desktop is too small."""
    if width < SCREEN_WIDTH or height < SCREEN_HEIGHT:
        message = text.text("ui.display.too_small").format(
            width=width,
            height=height,
            required_width=SCREEN_WIDTH,
            required_height=SCREEN_HEIGHT,
        )
        raise DisplayError(message)


def init_display(text: TextPort) -> pygame.Surface:
    """Create the fullscreen 1920x1080 surface or raise :class:`DisplayError`."""
    enable_dpi_awareness()
    try:
        pygame.display.init()
        width, height = desktop_size()
        require_display_size(width, height, text)
        surface = pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT),
            pygame.FULLSCREEN,
        )
        if surface.get_size() != (SCREEN_WIDTH, SCREEN_HEIGHT):
            raise DisplayError(
                f"fullscreen surface is {surface.get_size()}, "
                f"expected {(SCREEN_WIDTH, SCREEN_HEIGHT)}"
            )
    except pygame.error as exc:
        with contextlib.suppress(pygame.error):
            pygame.display.quit()
        raise DisplayError(str(exc)) from exc
    except Exception:
        with contextlib.suppress(pygame.error):
            pygame.display.quit()
        raise
    pygame.display.set_caption(text.text("ui.app.title"))
    return surface


def show_fatal_error(title: str, message: str) -> None:
    """Show a fatal error without requiring a working Pygame window."""
    print(f"{title}: {message}", file=sys.stderr)
    if sys.platform != "win32":
        return
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return
    with contextlib.suppress(Exception):
        windll.user32.MessageBoxW(None, message, title, 0x00000010)
