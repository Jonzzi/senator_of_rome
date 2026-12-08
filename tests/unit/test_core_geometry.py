from __future__ import annotations

import pytest

from senator_of_rome.core.geometry import (
    approximate_shared_boundary_length,
    clip_polygon_by_halfplane,
    convex_polygons_overlap,
    distance_point_to_polygon_boundary,
    is_convex,
    lloyd_relax,
    point_in_polygon,
    polygon_area,
    polygon_centroid,
    polygon_self_intersects,
    shared_boundary_length,
    voronoi_cells,
    weld_polygons,
)

SQUARE = ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0))
REGION = ((0.0, 0.0), (40.0, 0.0), (40.0, 30.0), (0.0, 30.0))


def test_area_and_centroid() -> None:
    assert polygon_area(SQUARE) == pytest.approx(100.0)
    assert polygon_centroid(SQUARE) == pytest.approx((5.0, 5.0))


def test_point_in_polygon_includes_boundary() -> None:
    assert point_in_polygon((5.0, 5.0), SQUARE)
    assert point_in_polygon((0.0, 5.0), SQUARE)
    assert point_in_polygon((0.0, 0.0), SQUARE)
    assert not point_in_polygon((11.0, 5.0), SQUARE)


def test_convexity_and_self_intersection() -> None:
    assert is_convex(SQUARE)
    assert not is_convex(((0.0, 0.0), (10.0, 10.0), (10.0, 0.0), (0.0, 10.0)))
    assert polygon_self_intersects(((0.0, 0.0), (10.0, 10.0), (10.0, 0.0), (0.0, 10.0)))
    assert not polygon_self_intersects(SQUARE)


def test_touching_polygons_do_not_overlap() -> None:
    right = ((10.0, 0.0), (20.0, 0.0), (20.0, 10.0), (10.0, 10.0))
    assert not convex_polygons_overlap(SQUARE, right)
    inside = ((2.0, 2.0), (8.0, 2.0), (8.0, 8.0), (2.0, 8.0))
    assert convex_polygons_overlap(SQUARE, inside)


def test_shared_boundary_length() -> None:
    right = ((10.0, 0.0), (20.0, 0.0), (20.0, 10.0), (10.0, 10.0))
    assert shared_boundary_length(SQUARE, right) == pytest.approx(10.0)
    assert shared_boundary_length(SQUARE, ((20.0, 0.0), (30.0, 0.0), (30.0, 10.0))) == 0.0


def test_approximate_shared_boundary_tolerates_rounding() -> None:
    right = ((10.0, 0.0), (20.0, 0.4), (20.0, 10.0), (10.0, 9.6))
    assert approximate_shared_boundary_length(SQUARE, right) == pytest.approx(10.0, abs=3.0)
    assert (
        approximate_shared_boundary_length(SQUARE, ((20.0, 0.0), (30.0, 0.0), (30.0, 10.0))) == 0.0
    )
    assert (
        approximate_shared_boundary_length(SQUARE, ((10.0, 10.0), (20.0, 20.0), (0.0, 20.0))) < 8.0
    )


def test_clip_by_halfplane() -> None:
    clipped = clip_polygon_by_halfplane(SQUARE, 1.0, 0.0, 5.0)
    assert polygon_area(clipped) == pytest.approx(50.0)
    assert {(0.0, 0.0), (5.0, 0.0), (5.0, 10.0), (0.0, 10.0)} <= set(clipped)


def test_voronoi_cells_cover_region_without_overlap() -> None:
    seeds = ((10.0, 10.0), (30.0, 10.0), (20.0, 22.0))
    cells = voronoi_cells(REGION, seeds)
    assert len(cells) == len(seeds)
    total_area = 0.0
    for index, cell in enumerate(cells):
        assert len(cell) >= 3
        assert is_convex(cell)
        assert point_in_polygon(seeds[index], cell)
        total_area += polygon_area(cell)
        for other in cells[index + 1 :]:
            assert not convex_polygons_overlap(cell, other)
    assert total_area == pytest.approx(polygon_area(REGION))


def test_weld_polygons_makes_shared_vertices_identical() -> None:
    left = ((0.0, 0.0), (5.02, 0.0), (5.02, 5.0), (0.0, 5.0))
    right = ((4.98, 0.0), (10.0, 0.0), (10.0, 5.0), (4.98, 5.0))
    welded = weld_polygons((left, right), grid=1.0)
    assert welded[0][1] == welded[1][0]
    assert welded[0][2] == welded[1][3]


def test_lloyd_relax_keeps_seed_count_and_reduces_extremes() -> None:
    seeds = ((1.0, 1.0), (39.0, 1.0), (39.0, 29.0), (1.0, 29.0), (20.0, 15.0))
    relaxed = lloyd_relax(REGION, seeds, iterations=2)
    assert len(relaxed) == len(seeds)
    cells = voronoi_cells(REGION, relaxed)
    areas = [polygon_area(cell) for cell in cells]
    assert max(areas) / min(areas) < 10.0


def test_distance_to_boundary() -> None:
    assert distance_point_to_polygon_boundary((5.0, 5.0), SQUARE) == pytest.approx(5.0)
    assert distance_point_to_polygon_boundary((0.0, 5.0), SQUARE) == pytest.approx(0.0)
