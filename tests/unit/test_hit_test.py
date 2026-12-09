from __future__ import annotations

from senator_of_rome.application.views.map_view import MapProvinceView, MapView
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.presentation.pygame_ui.hit_test import point_in_polygon, province_at

SQUARE = ((0, 0), (100, 0), (100, 100), (0, 100))


def _province(province_id: str, polygon: tuple[tuple[int, int], ...]) -> MapProvinceView:
    return MapProvinceView(
        id=province_id,
        name=province_id,
        proconsulship_id="italia",
        proconsulship_name="Италия",
        color="#000000",
        label_position=(50, 50),
        polygon=polygon,
        neighbors=(),
        port_position=None,
    )


def _view(*provinces: MapProvinceView) -> MapView:
    return MapView(
        width=1920,
        height=1080,
        title="Карта",
        regions=(),
        provinces=provinces,
        seas=(),
        routes=(),
    )


def test_point_in_polygon_inside() -> None:
    assert point_in_polygon((50, 50), SQUARE)


def test_point_in_polygon_outside() -> None:
    assert not point_in_polygon((150, 50), SQUARE)
    assert not point_in_polygon((-1, 50), SQUARE)


def test_province_at_returns_the_topmost_province() -> None:
    back = _province("back", SQUARE)
    front = _province("front", ((50, 50), (150, 50), (150, 150), (50, 150)))
    view = _view(back, front)

    assert province_at(view, (75, 75)) == front
    assert province_at(view, (25, 25)) == back
    assert province_at(view, (400, 400)) is None


def test_real_map_labels_are_hittable(registry: ContentRegistry) -> None:
    view = registry.build_map_view()

    for province in view.provinces:
        assert point_in_polygon(province.label_position, province.polygon), province.id
        found = province_at(view, province.label_position)
        assert found is not None
