from __future__ import annotations

import pytest

from senator_of_rome.presentation.pygame_ui.display import DisplayError, require_display_size
from senator_of_rome.presentation.pygame_ui.theme import SCREEN_HEIGHT, SCREEN_WIDTH

MESSAGE = "нужно {required_width}×{required_height}, сейчас {width}×{height}"


class FakeText:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def text(self, key: str) -> str:
        return self._values[key]


def test_exact_display_size_is_accepted() -> None:
    require_display_size(SCREEN_WIDTH, SCREEN_HEIGHT, FakeText({}))


def test_larger_display_is_accepted() -> None:
    require_display_size(SCREEN_WIDTH + 200, SCREEN_HEIGHT + 100, FakeText({}))


def test_smaller_display_is_rejected_with_a_localized_message() -> None:
    text = FakeText({"ui.display.too_small": MESSAGE})

    with pytest.raises(DisplayError) as exc_info:
        require_display_size(1280, 720, text)

    message = str(exc_info.value)
    assert "1920×1080" in message
    assert "1280×720" in message
