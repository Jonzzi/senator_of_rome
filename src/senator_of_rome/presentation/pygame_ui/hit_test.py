"""Screen-space hit testing for schematic map provinces.

The renderer draws provinces in ``MapView.provinces`` order, so later polygons
cover earlier ones. Hit testing walks the same list backwards to match what the
player actually sees.
"""

from __future__ import annotations

from collections.abc import Sequence

from senator_of_rome.application.views.map_view import MapProvinceView, MapView

Point = tuple[int, int]
Polygon = Sequence[tuple[int, int]]


def point_in_polygon(point: Point, polygon: Polygon) -> bool:
    """Return whether ``point`` lies inside ``polygon`` using ray casting."""
    x, y = point
    inside = False
    count = len(polygon)
    if count < 3:
        return False
    previous_x, previous_y = polygon[-1]
    for current_x, current_y in polygon:
        if (current_y > y) != (previous_y > y):
            denominator = previous_y - current_y
            if denominator == 0:
                previous_x, previous_y = current_x, current_y
                continue
            crossing_x = (previous_x - current_x) * (y - current_y) / denominator + current_x
            if x < crossing_x:
                inside = not inside
        previous_x, previous_y = current_x, current_y
    return inside


def province_at(view: MapView, position: Point) -> MapProvinceView | None:
    """Return the topmost province containing ``position``, if any."""
    for province in reversed(view.provinces):
        if point_in_polygon(position, province.polygon):
            return province
    return None
