from __future__ import annotations

from pathlib import Path

import pygame
import pytest

from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.view_builder import build_map_view
from senator_of_rome.presentation.pygame_ui.fonts import load_ui_font
from senator_of_rome.presentation.pygame_ui.map_renderer import MapRenderer

CONTENT_ROOT = Path(__file__).resolve().parents[2] / "content"


def _render(registry: ContentRegistry, **flags: object) -> pygame.Surface:
    owners = {row.id: row.controller for row in registry.scenario.provinces}
    view = build_map_view(registry, owners=owners)
    surface = pygame.Surface((view.width, view.height))
    MapRenderer().render(
        surface,
        view,
        title_font=load_ui_font(30),
        label_font=load_ui_font(18),
        small_font=load_ui_font(13),
        **flags,
    )
    return surface


def test_renderer_draws_a_complete_map() -> None:
    registry = ContentRegistry.from_root(CONTENT_ROOT)
    surface = _render(registry)
    view = build_map_view(registry)
    sea = (22, 35, 47)
    assert surface.get_at((0, 0))[:3] == sea
    painted = sum(
        1
        for x in range(0, view.width, 20)
        for y in range(0, view.height, 20)
        if surface.get_at((x, y))[:3] != sea
    )
    assert painted > 100


def test_renderer_can_hide_title_and_legend() -> None:
    registry = ContentRegistry.from_root(CONTENT_ROOT)
    full = _render(registry)
    plain = _render(registry, show_title=False, show_legend=False)
    assert full.get_at((20, 20)) != plain.get_at((20, 20))


def test_renderer_accepts_a_highlighted_province() -> None:
    registry = ContentRegistry.from_root(CONTENT_ROOT)
    view = build_map_view(registry)
    surface = pygame.Surface((view.width, view.height))
    MapRenderer().render(
        surface,
        view,
        title_font=load_ui_font(30),
        label_font=load_ui_font(18),
        small_font=load_ui_font(13),
        highlight_province=view.provinces[0].id,
    )
    assert surface.get_at((0, 0))[:3] == (22, 35, 47)


def test_renderer_rejects_wrong_surface_size() -> None:
    registry = ContentRegistry.from_root(CONTENT_ROOT)
    view = build_map_view(registry)
    with pytest.raises(ValueError):
        MapRenderer().render(
            pygame.Surface((640, 480)),
            view,
            title_font=load_ui_font(30),
            label_font=load_ui_font(18),
            small_font=load_ui_font(13),
        )


def test_ui_font_has_cyrillic_glyphs() -> None:
    font = load_ui_font(16)
    assert font.metrics("Я")[0] is not None
