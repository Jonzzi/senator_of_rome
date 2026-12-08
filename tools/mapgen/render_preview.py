"""Render the real game map view to a PNG for review.

Usage::

    .\\.venv\\Scripts\\python.exe tools\\mapgen\\render_preview.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (_REPO_ROOT / "src", _REPO_ROOT / "tools"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import pygame  # noqa: E402

from senator_of_rome.content.registry import ContentRegistry  # noqa: E402
from senator_of_rome.content.view_builder import build_map_view  # noqa: E402
from senator_of_rome.presentation.pygame_ui.map_renderer import (  # noqa: E402
    MapRenderer,
    load_ui_font,
)


def main() -> int:
    """Render ``build/mapgen/game_preview.png`` from the starting scenario."""
    registry = ContentRegistry.from_root(_REPO_ROOT / "content")
    owners = {row.id: row.controller for row in registry.scenario.provinces}
    contested = {row.id for row in registry.scenario.provinces if row.contested}
    view = build_map_view(registry, owners=owners, contested=contested)

    surface = pygame.Surface((view.width, view.height))
    MapRenderer().render(
        surface,
        view,
        title_font=load_ui_font(30),
        label_font=load_ui_font(18),
        small_font=load_ui_font(13),
    )
    output = _REPO_ROOT / "build" / "mapgen" / "game_preview.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(output))
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
