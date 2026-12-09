from __future__ import annotations

import ast
from pathlib import Path

from senator_of_rome.content.registry import ContentRegistry

PRESENTATION_ROOT = Path(__file__).resolve().parents[2] / "src" / "senator_of_rome" / "presentation"


def _used_ui_keys() -> dict[str, list[str]]:
    keys: dict[str, list[str]] = {}
    for path in sorted(PRESENTATION_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value.startswith("ui.")
            ):
                keys.setdefault(node.value, []).append(path.name)
    return keys


def test_every_ui_key_used_by_presentation_is_localized(
    registry: ContentRegistry,
) -> None:
    missing = {
        key: files for key, files in _used_ui_keys().items() if key not in registry.localization
    }

    assert missing == {}


def test_ui_display_error_message_formats_the_real_localization(
    registry: ContentRegistry,
) -> None:
    message = registry.text("ui.display.too_small").format(
        width=1280,
        height=720,
        required_width=1920,
        required_height=1080,
    )

    assert "1920×1080" in message
    assert "1280×720" in message
