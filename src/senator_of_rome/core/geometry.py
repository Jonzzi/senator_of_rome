"""Deterministic two-dimensional polygon geometry primitives.

The map is authored on a 1920x1080 integer grid, but generation and
validation work with floats internally.  All functions are pure and do not
depend on randomness, wall-clock time or external geometry libraries.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import hypot

Point = tuple[float, float]
Polygon = tuple[Point, ...]

EPS = 1e-9


def _cross(a: Point, b: Point, c: Point) -> float:
    """Return the cross product of vectors ``ab`` and ``ac``."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _distance(a: Point, b: Point) -> float:
    return hypot(b[0] - a[0], b[1] - a[1])


def signed_polygon_area(polygon: Sequence[Point]) -> float:
    """Return the signed shoelace area of ``polygon``.

    The sign depends on vertex order; screen coordinates use y-down, so a
    clockwise polygon in screen space has a positive mathematical area.
    """
    if len(polygon) < 3:
        return 0.0
    total = 0.0
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def polygon_area(polygon: Sequence[Point]) -> float:
    """Return the absolute area of ``polygon``."""
    return abs(signed_polygon_area(polygon))


def polygon_centroid(polygon: Sequence[Point]) -> Point:
    """Return the area-weighted centroid, or the vertex average if degenerate."""
    if not polygon:
        raise ValueError("polygon must not be empty")
    area = signed_polygon_area(polygon)
    if abs(area) <= EPS:
        return (
            sum(point[0] for point in polygon) / len(polygon),
            sum(point[1] for point in polygon) / len(polygon),
        )
    cx = 0.0
    cy = 0.0
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        cross = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    return (cx / (6.0 * area), cy / (6.0 * area))


def polygon_bounds(polygon: Sequence[Point]) -> tuple[float, float, float, float]:
    """Return ``(min_x, min_y, max_x, max_y)``."""
    if not polygon:
        raise ValueError("polygon must not be empty")
    xs = [point[0] for point in polygon]
    ys = [point[1] for point in polygon]
    return (min(xs), min(ys), max(xs), max(ys))


def point_on_segment(point: Point, start: Point, end: Point, tolerance: float = 1e-6) -> bool:
    """Return whether ``point`` lies on the closed segment ``start``-``end``."""
    if abs(_cross(start, end, point)) > tolerance:
        return False
    return (
        min(start[0], end[0]) - tolerance <= point[0] <= max(start[0], end[0]) + tolerance
        and min(start[1], end[1]) - tolerance <= point[1] <= max(start[1], end[1]) + tolerance
    )


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Return whether ``point`` is inside or on the boundary of ``polygon``."""
    if len(polygon) < 3:
        return False
    for index in range(len(polygon)):
        if point_on_segment(point, polygon[index], polygon[(index + 1) % len(polygon)]):
            return True
    inside = False
    x, y = point
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        if (y1 > y) != (y2 > y):
            intersection_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < intersection_x:
                inside = not inside
    return inside


def _sign(value: float) -> int:
    if value > EPS:
        return 1
    if value < -EPS:
        return -1
    return 0


def segments_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    """Return whether two closed segments intersect (including touching)."""
    o1 = _sign(_cross(a, b, c))
    o2 = _sign(_cross(a, b, d))
    o3 = _sign(_cross(c, d, a))
    o4 = _sign(_cross(c, d, b))

    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and point_on_segment(c, a, b):
        return True
    if o2 == 0 and point_on_segment(d, a, b):
        return True
    if o3 == 0 and point_on_segment(a, c, d):
        return True
    return bool(o4 == 0 and point_on_segment(b, c, d))


def is_convex(polygon: Sequence[Point], tolerance: float = 1e-6) -> bool:
    """Return whether ``polygon`` is convex (collinear vertices allowed)."""
    if len(polygon) < 3:
        return False
    if polygon_area(polygon) <= EPS:
        return False
    positive = False
    negative = False
    count = len(polygon)
    for index in range(count):
        cross = _cross(
            polygon[index],
            polygon[(index + 1) % count],
            polygon[(index + 2) % count],
        )
        if cross > tolerance:
            positive = True
        elif cross < -tolerance:
            negative = True
        if positive and negative:
            return False
    return True


def polygon_self_intersects(polygon: Sequence[Point]) -> bool:
    """Return whether any non-adjacent edges of ``polygon`` intersect."""
    count = len(polygon)
    if count < 4:
        return False
    for first in range(count):
        a = polygon[first]
        b = polygon[(first + 1) % count]
        for second in range(first + 1, count):
            if second == first:
                continue
            if (second + 1) % count == first or (first + 1) % count == second:
                continue
            c = polygon[second]
            d = polygon[(second + 1) % count]
            if segments_intersect(a, b, c, d):
                return True
    return False


def _axes(polygon: Sequence[Point]) -> list[Point]:
    result: list[Point] = []
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        dx = x2 - x1
        dy = y2 - y1
        length = hypot(dx, dy)
        if length <= EPS:
            continue
        result.append((-dy / length, dx / length))
    return result


def _project(polygon: Sequence[Point], axis: Point) -> tuple[float, float]:
    values = [point[0] * axis[0] + point[1] * axis[1] for point in polygon]
    return (min(values), max(values))


def convex_polygons_overlap(
    first: Sequence[Point],
    second: Sequence[Point],
    tolerance: float = 1e-6,
) -> bool:
    """Return whether two convex polygons overlap with positive area.

    Touching along an edge or at a vertex is not an overlap.
    """
    for axis in (*_axes(first), *_axes(second)):
        first_min, first_max = _project(first, axis)
        second_min, second_max = _project(second, axis)
        if first_max <= second_min + tolerance or second_max <= first_min + tolerance:
            return False
    return True


def _collinear_overlap(
    a: Point,
    b: Point,
    c: Point,
    d: Point,
    tolerance: float = 1e-6,
) -> tuple[Point, Point] | None:
    """Return the overlapping part of two collinear segments, if any."""
    if abs(_cross(a, b, c)) > tolerance or abs(_cross(a, b, d)) > tolerance:
        return None
    ab = _sub(b, a)
    length_squared = _dot(ab, ab)
    if length_squared <= EPS:
        return None
    ac = _sub(c, a)
    ad = _sub(d, a)
    tc = _dot(ac, ab) / length_squared
    td = _dot(ad, ab) / length_squared
    start = max(0.0, min(tc, td))
    end = min(1.0, max(tc, td))
    if end - start <= EPS:
        return None
    return (
        (a[0] + ab[0] * start, a[1] + ab[1] * start),
        (a[0] + ab[0] * end, a[1] + ab[1] * end),
    )


def shared_boundary_segments(
    first: Sequence[Point],
    second: Sequence[Point],
    tolerance: float = 1e-6,
) -> tuple[tuple[Point, Point], ...]:
    """Return collinear overlapping boundary segments of two polygons."""
    result: list[tuple[Point, Point]] = []
    for first_index in range(len(first)):
        a = first[first_index]
        b = first[(first_index + 1) % len(first)]
        for second_index in range(len(second)):
            c = second[second_index]
            d = second[(second_index + 1) % len(second)]
            overlap = _collinear_overlap(a, b, c, d, tolerance)
            if overlap is not None:
                result.append(overlap)
    return tuple(result)


def shared_boundary_length(
    first: Sequence[Point],
    second: Sequence[Point],
    tolerance: float = 1e-6,
) -> float:
    """Return the total length of shared boundary between two polygons."""
    return sum(
        _distance(start, end) for start, end in shared_boundary_segments(first, second, tolerance)
    )


def _line_intersection(
    start: Point,
    end: Point,
    a: float,
    b: float,
    c: float,
) -> Point:
    start_value = a * start[0] + b * start[1] - c
    end_value = a * end[0] + b * end[1] - c
    denominator = start_value - end_value
    if abs(denominator) <= EPS:
        return end
    t = start_value / denominator
    return (start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t)


def clip_polygon_by_halfplane(
    polygon: Sequence[Point],
    a: float,
    b: float,
    c: float,
) -> Polygon:
    """Clip a polygon by the half-plane ``a*x + b*y <= c``."""
    if not polygon:
        return ()
    output: list[Point] = []
    previous = polygon[-1]
    previous_inside = a * previous[0] + b * previous[1] <= c + EPS
    for current in polygon:
        current_inside = a * current[0] + b * current[1] <= c + EPS
        if current_inside:
            if not previous_inside:
                output.append(_line_intersection(previous, current, a, b, c))
            output.append(current)
        elif previous_inside:
            output.append(_line_intersection(previous, current, a, b, c))
        previous = current
        previous_inside = current_inside
    return _clean_polygon(output)


def _clean_polygon(polygon: Sequence[Point]) -> Polygon:
    """Remove consecutive duplicates and collinear vertices."""
    if not polygon:
        return ()
    points: list[Point] = []
    for point in polygon:
        if not points or _distance(points[-1], point) > EPS:
            points.append(point)
    if len(points) > 1 and _distance(points[0], points[-1]) <= EPS:
        points.pop()
    if len(points) < 3:
        return tuple(points)
    changed = True
    while changed and len(points) >= 3:
        changed = False
        result: list[Point] = []
        count = len(points)
        for index in range(count):
            previous = points[(index - 1) % count]
            current = points[index]
            following = points[(index + 1) % count]
            cross = _cross(previous, current, following)
            if (
                abs(cross) <= EPS
                and _dot(_sub(current, previous), _sub(following, current)) >= -EPS
            ):
                changed = True
                continue
            result.append(current)
        if len(result) < 3:
            return tuple(result)
        points = result
    return tuple(points)


def voronoi_cells(region: Sequence[Point], seeds: Sequence[Point]) -> tuple[Polygon, ...]:
    """Build Voronoi cells for ``seeds`` clipped to a convex ``region``."""
    if len(region) < 3:
        raise ValueError("region must have at least three vertices")
    if not seeds:
        return ()
    cells: list[Polygon] = []
    for index, seed in enumerate(seeds):
        cell: Polygon = tuple(region)
        for other_index, other in enumerate(seeds):
            if index == other_index:
                continue
            if _distance(seed, other) <= EPS:
                raise ValueError("Voronoi seeds must be distinct")
            a = 2.0 * (other[0] - seed[0])
            b = 2.0 * (other[1] - seed[1])
            c = other[0] * other[0] + other[1] * other[1] - seed[0] * seed[0] - seed[1] * seed[1]
            cell = clip_polygon_by_halfplane(cell, a, b, c)
            if len(cell) < 3:
                break
        cells.append(cell)
    return tuple(cells)


def lloyd_relax(
    region: Sequence[Point],
    seeds: Sequence[Point],
    iterations: int = 2,
) -> tuple[Point, ...]:
    """Move Voronoi seeds to cell centroids for a more balanced tessellation."""
    if iterations <= 0:
        return tuple(seeds)
    current = tuple(seeds)
    for _ in range(iterations):
        cells = voronoi_cells(region, current)
        next_seeds: list[Point] = []
        for cell, seed in zip(cells, current, strict=True):
            if len(cell) >= 3 and polygon_area(cell) > EPS:
                centroid = polygon_centroid(cell)
                if point_in_polygon(centroid, region):
                    next_seeds.append(centroid)
                    continue
            next_seeds.append(seed)
        current = tuple(next_seeds)
    return current


def weld_polygons(polygons: Sequence[Sequence[Point]], grid: float = 1.0) -> tuple[Polygon, ...]:
    """Snap vertices to a shared grid so neighbouring boundaries match exactly."""
    if grid <= 0:
        raise ValueError("grid must be positive")
    snapped: dict[tuple[int, int], Point] = {}
    result: list[Polygon] = []
    for polygon in polygons:
        points: list[Point] = []
        for x, y in polygon:
            key = (round(x / grid), round(y / grid))
            point = snapped.get(key)
            if point is None:
                point = (key[0] * grid, key[1] * grid)
                snapped[key] = point
            points.append(point)
        cleaned = _clean_polygon(points)
        result.append(cleaned)
    return tuple(result)


def distance_point_to_segment(point: Point, start: Point, end: Point) -> float:
    """Return the shortest distance from ``point`` to a closed segment."""
    segment = _sub(end, start)
    length_squared = _dot(segment, segment)
    if length_squared <= EPS:
        return _distance(point, start)
    offset = _sub(point, start)
    t = max(0.0, min(1.0, _dot(offset, segment) / length_squared))
    projection = (start[0] + segment[0] * t, start[1] + segment[1] * t)
    return _distance(point, projection)


def distance_point_to_polygon_boundary(point: Point, polygon: Sequence[Point]) -> float:
    """Return the shortest distance from ``point`` to a polygon boundary."""
    if len(polygon) < 2:
        raise ValueError("polygon must have at least two vertices")
    return min(
        distance_point_to_segment(point, polygon[index], polygon[(index + 1) % len(polygon)])
        for index in range(len(polygon))
    )


def _bounds_near(
    first: Sequence[Point],
    second: Sequence[Point],
    tolerance: float,
) -> bool:
    first_min_x, first_min_y, first_max_x, first_max_y = polygon_bounds(first)
    second_min_x, second_min_y, second_max_x, second_max_y = polygon_bounds(second)
    return not (
        first_max_x + tolerance < second_min_x
        or second_max_x + tolerance < first_min_x
        or first_max_y + tolerance < second_min_y
        or second_max_y + tolerance < first_min_y
    )


def approximate_shared_boundary_length(
    first: Sequence[Point],
    second: Sequence[Point],
    tolerance: float = 1.5,
    step: float = 1.0,
) -> float:
    """Return the boundary length of ``first`` lying near the boundary of ``second``.

    Integer snapping can move nominally collinear vertices apart, so exact
    collinearity is not reliable for generated maps.  This helper samples the
    boundary of ``first`` and accumulates the length of segments that stay
    within ``tolerance`` of the boundary of ``second``.
    """
    if len(first) < 3 or len(second) < 3:
        return 0.0
    if not _bounds_near(first, second, tolerance):
        return 0.0
    if step <= 0:
        raise ValueError("step must be positive")
    total = 0.0
    count = len(first)
    for index in range(count):
        start = first[index]
        end = first[(index + 1) % count]
        length = _distance(start, end)
        if length <= EPS:
            continue
        samples = max(1, int(length / step + 0.999))
        piece = length / samples
        for sample in range(samples):
            t = (sample + 0.5) / samples
            point = (start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t)
            if distance_point_to_polygon_boundary(point, second) <= tolerance:
                total += piece
    return total
