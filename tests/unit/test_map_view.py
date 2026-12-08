from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.view_builder import build_map_view

CONTENT_ROOT = Path(__file__).resolve().parents[2] / "content"


@pytest.fixture(scope="module")
def registry() -> ContentRegistry:
    return ContentRegistry.from_root(CONTENT_ROOT)


def test_view_exposes_names_and_polygons(registry: ContentRegistry) -> None:
    view = build_map_view(registry)
    assert view.title == "Карта"
    assert len(view.provinces) == 61
    assert len(view.regions) == 10
    assert len(view.seas) == 9
    assert len(view.routes) == 22
    latium = next(province for province in view.provinces if province.id == "latium")
    assert latium.name == "Лаций"
    assert latium.proconsulship_name == "Италия"
    assert len(latium.polygon) >= 3
    assert latium.owner_name is None


def test_view_can_show_perceived_owners(registry: ContentRegistry) -> None:
    owners = {row.id: row.controller for row in registry.scenario.provinces}
    contested = {row.id for row in registry.scenario.provinces if row.contested}
    view = build_map_view(registry, owners=owners, contested=contested)
    latium = next(province for province in view.provinces if province.id == "latium")
    carthage = next(province for province in view.provinces if province.id == "sardinia")
    independent = next(province for province in view.provinces if province.id == "liguria")
    etruria = next(province for province in view.provinces if province.id == "etruria")
    assert latium.owner_name == "Рим"
    assert carthage.owner_name == "Карфаген"
    assert independent.owner_name == "Независимые"
    assert etruria.contested
    assert sum(province.contested for province in view.provinces) == 7


def test_view_respects_limited_knowledge(registry: ContentRegistry) -> None:
    view = build_map_view(registry, known_provinces={"latium", "campania"})
    assert {province.id for province in view.provinces} == {"latium", "campania"}
    assert [region.id for region in view.regions] == ["italia"]
    assert view.routes == ()


def test_view_rejects_unknown_province(registry: ContentRegistry) -> None:
    with pytest.raises(ContentError):
        build_map_view(registry, known_provinces={"atlantis"})


def test_view_rejects_unknown_controller(registry: ContentRegistry) -> None:
    with pytest.raises(ContentError):
        build_map_view(registry, owners={"latium": "atlantis"})
