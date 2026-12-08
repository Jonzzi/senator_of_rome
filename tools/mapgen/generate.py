"""Generate the schematic map draft, preview images and reports.

Usage::

    .\\.venv\\Scripts\\python.exe tools\\mapgen\\generate.py

The generator reads the hand-authored layout from :mod:`mapgen.layout`,
builds Voronoi provinces, validates the geometry and writes a draft YAML to
``build/mapgen/`` together with PNG and SVG previews.  Nothing under
``content/`` is modified unless ``--install`` is passed explicitly.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (_REPO_ROOT / "src", _REPO_ROOT / "tools"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import pygame  # noqa: E402
import yaml  # noqa: E402
from mapgen.layout import (  # noqa: E402
    ALL_PROVINCE_IDS,
    BLOCKS,
    EXTRA_LAND_EDGES,
    PORTS,
    PROCONSULSHIPS,
    SEA_ROUTES,
    SEAS,
)

from senator_of_rome.content.validation import derive_land_adjacency  # noqa: E402
from senator_of_rome.core.geometry import (  # noqa: E402
    convex_polygons_overlap,
    is_convex,
    lloyd_relax,
    point_in_polygon,
    polygon_area,
    polygon_centroid,
    polygon_self_intersects,
    voronoi_cells,
    weld_polygons,
)

MAP_WIDTH = 1920
MAP_HEIGHT = 1080
MIN_CELL_AREA = 200.0
EDGE_PROVINCES = frozenset({"sarmatia", "scythia", "mesopotamia"})
EXPECTED_PROCONSULSHIPS = {
    "italia": 16,
    "hispania": 5,
    "gallia": 5,
    "africa": 4,
    "oriens": 11,
    "graecia": 5,
    "danuvius": 7,
    "aegyptus": 3,
    "britannia": 2,
    "germania": 3,
}


class MapGenerationError(RuntimeError):
    """Raised when the layout cannot produce a valid map."""


def _validate_blocks() -> None:
    """Validate the hand-authored blocks and their seeds."""
    block_ids = [block.block_id for block in BLOCKS]
    if len(block_ids) != len(set(block_ids)):
        raise MapGenerationError("block ids must be unique")
    for block in BLOCKS:
        if not is_convex(block.polygon):
            raise MapGenerationError(f"block {block.block_id} is not convex")
        if polygon_self_intersects(block.polygon):
            raise MapGenerationError(f"block {block.block_id} self-intersects")
        if len(block.polygon) < 3:
            raise MapGenerationError(f"block {block.block_id} has too few vertices")
        for seed in block.seeds:
            if not point_in_polygon(seed.point, block.polygon):
                raise MapGenerationError(
                    f"seed {seed.province_id} is outside block {block.block_id}"
                )
            if seed.proconsulship not in PROCONSULSHIPS:
                raise MapGenerationError(
                    f"seed {seed.province_id} has unknown proconsulship {seed.proconsulship}"
                )
    for index, first in enumerate(BLOCKS):
        for second in BLOCKS[index + 1 :]:
            if convex_polygons_overlap(first.polygon, second.polygon):
                raise MapGenerationError(f"blocks {first.block_id} and {second.block_id} overlap")


def _build_cells() -> dict[str, tuple[tuple[int, int], ...]]:
    """Build welded Voronoi cells keyed by province id."""
    raw: list[tuple[str, tuple[tuple[float, float], ...]]] = []
    for block in BLOCKS:
        seeds = lloyd_relax(
            block.polygon,
            tuple(seed.point for seed in block.seeds),
            iterations=2,
        )
        cells = voronoi_cells(block.polygon, seeds)
        for seed, cell in zip(block.seeds, cells, strict=True):
            raw.append((seed.province_id, cell))

    welded = weld_polygons([cell for _, cell in raw], grid=1.0)
    result: dict[str, tuple[tuple[int, int], ...]] = {}
    for (province_id, _), polygon in zip(raw, welded, strict=True):
        if len(polygon) < 3 or polygon_area(polygon) < MIN_CELL_AREA:
            raise MapGenerationError(f"province {province_id} has a degenerate cell")
        if polygon_self_intersects(polygon):
            raise MapGenerationError(f"province {province_id} self-intersects")
        if not is_convex(polygon):
            raise MapGenerationError(f"province {province_id} is not convex")
        result[province_id] = tuple((int(x), int(y)) for x, y in polygon)
    return result


def _build_adjacency(
    provinces: dict[str, tuple[tuple[int, int], ...]],
) -> dict[str, list[str]]:
    """Derive land adjacency from shared polygon boundaries."""
    try:
        adjacency = derive_land_adjacency(
            provinces,
            [(edge.source, edge.target) for edge in EXTRA_LAND_EDGES],
        )
    except ValueError as exc:
        raise MapGenerationError(str(exc)) from exc
    return {province_id: sorted(neighbors) for province_id, neighbors in adjacency.items()}


def _build_sea_routes(
    provinces: dict[str, tuple[tuple[int, int], ...]],
) -> list[dict[str, object]]:
    """Validate and serialise the schematic sea routes."""
    port_ids = set(PORTS)
    missing_ports = port_ids.difference(provinces)
    if missing_ports:
        raise MapGenerationError(f"ports reference unknown provinces: {sorted(missing_ports)}")

    result: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    seen_pairs: set[frozenset[str]] = set()
    for route in SEA_ROUTES:
        if route.route_id in seen_ids:
            raise MapGenerationError(f"duplicate sea route id {route.route_id}")
        seen_ids.add(route.route_id)
        pair = frozenset({route.source, route.target})
        if pair in seen_pairs:
            raise MapGenerationError(f"duplicate sea route pair {sorted(pair)}")
        seen_pairs.add(pair)
        for province_id in (route.source, route.target):
            if province_id not in port_ids:
                raise MapGenerationError(
                    f"sea route {route.route_id} uses non-port province {province_id}"
                )
        for sea_id in route.sea_regions:
            if sea_id not in SEAS:
                raise MapGenerationError(f"sea route {route.route_id} uses unknown sea {sea_id}")
        start = PORTS[route.source]
        end = PORTS[route.target]
        distance = max(1, round(((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5 / 20))
        result.append(
            {
                "id": route.route_id,
                "source": route.source,
                "target": route.target,
                "seas": list(route.sea_regions),
                "map_distance": distance,
            }
        )
    return result


def _label_position(
    polygon: tuple[tuple[int, int], ...],
    seed_point: tuple[int, int],
) -> tuple[int, int]:
    """Return a readable label point inside the province."""
    centroid = polygon_centroid(polygon)
    candidate = (int(round(centroid[0])), int(round(centroid[1])))
    if point_in_polygon(candidate, polygon):
        return candidate
    if point_in_polygon(seed_point, polygon):
        return seed_point
    raise MapGenerationError("cannot place province label inside polygon")


def _build_map_data(
    provinces: dict[str, tuple[tuple[int, int], ...]],
    adjacency: dict[str, list[str]],
) -> dict[str, object]:
    """Assemble the YAML-serialisable map document."""
    seeds = {seed.province_id: seed for block in BLOCKS for seed in block.seeds}
    province_rows: list[dict[str, object]] = []
    for province_id in sorted(provinces):
        seed = seeds[province_id]
        port = PORTS.get(province_id)
        if seed.label_point is not None:
            if not point_in_polygon(seed.label_point, provinces[province_id]):
                raise MapGenerationError(f"label point for {province_id} lies outside its province")
            label_point = seed.label_point
        else:
            label_point = _label_position(provinces[province_id], seed.point)
        province_rows.append(
            {
                "id": province_id,
                "proconsulship": seed.proconsulship,
                "edge": province_id in EDGE_PROVINCES,
                "label_position": list(label_point),
                "port_position": list(port) if port is not None else None,
                "neighbors": adjacency[province_id],
                "polygon": [list(point) for point in provinces[province_id]],
            }
        )

    sea_rows = [
        {"id": sea_id, "label_position": list(point)} for sea_id, point in sorted(SEAS.items())
    ]
    return {
        "format": 1,
        "grid": {"width": MAP_WIDTH, "height": MAP_HEIGHT},
        "proconsulships": [
            {"id": proconsulship_id, "color": color}
            for proconsulship_id, color in PROCONSULSHIPS.items()
        ],
        "provinces": province_rows,
        "seas": sea_rows,
        "sea_routes": _build_sea_routes(provinces),
        "land_edges": [
            {"source": edge.source, "target": edge.target, "reason": edge.reason}
            for edge in EXTRA_LAND_EDGES
        ],
    }


def _validate_map(
    data: dict[str, object],
    provinces: dict[str, tuple[tuple[int, int], ...]],
    adjacency: dict[str, list[str]],
) -> None:
    """Run whole-map invariants before writing any artefact."""
    if set(provinces) != set(ALL_PROVINCE_IDS):
        raise MapGenerationError("generated provinces do not match the layout")
    counts = Counter(
        row["proconsulship"]
        for row in data["provinces"]  # type: ignore[index]
    )
    if dict(counts) != EXPECTED_PROCONSULSHIPS:
        raise MapGenerationError(f"unexpected proconsulship counts: {dict(counts)}")

    # Land plus sea connections must form one graph.
    sea_routes = data["sea_routes"]
    assert isinstance(sea_routes, list)
    graph = {province_id: set(neighbors) for province_id, neighbors in adjacency.items()}
    for route in sea_routes:
        assert isinstance(route, dict)
        source = str(route["source"])
        target = str(route["target"])
        graph[source].add(target)
        graph[target].add(source)
    reached = {"latium"}
    pending = ["latium"]
    while pending:
        current = pending.pop()
        for neighbor in graph[current]:
            if neighbor not in reached:
                reached.add(neighbor)
                pending.append(neighbor)
    if reached != set(provinces):
        missing = sorted(set(provinces) - reached)
        raise MapGenerationError(f"provinces unreachable via land or sea: {missing}")

    all_points = [point for polygon in provinces.values() for point in polygon]
    if any(not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT) for x, y in all_points):
        raise MapGenerationError("a province vertex lies outside the map grid")
    if any(len(polygon) < 3 for polygon in provinces.values()):
        raise MapGenerationError("a province has fewer than three vertices")


def _write_yaml(data: dict[str, object], path: Path) -> None:
    """Write the draft map as UTF-8 YAML with a generated-file header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=None,
        width=1000,
    )
    header = "# Generated by tools/mapgen/generate.py. Do not edit by hand.\n"
    path.write_text(header + text, encoding="utf-8", newline="\n")


def _draw_preview(data: dict[str, object], path: Path) -> None:
    """Render a PNG preview of the generated map."""
    pygame.font.init()
    surface = pygame.Surface((MAP_WIDTH, MAP_HEIGHT))
    surface.fill((24, 38, 52))

    colors = {row["id"]: row["color"] for row in data["proconsulships"]}  # type: ignore[index]
    for row in data["provinces"]:  # type: ignore[index]
        assert isinstance(row, dict)
        points = [(int(x), int(y)) for x, y in row["polygon"]]  # type: ignore[index]
        fill = pygame.Color(str(colors[row["proconsulship"]]))
        pygame.draw.polygon(surface, fill, points)
        pygame.draw.polygon(surface, (32, 32, 32), points, 2)

    for route in data["sea_routes"]:  # type: ignore[index]
        assert isinstance(route, dict)
        start = PORTS[str(route["source"])]
        end = PORTS[str(route["target"])]
        pygame.draw.line(surface, (120, 170, 200), start, end, 1)
        pygame.draw.circle(surface, (120, 170, 200), start, 2)
        pygame.draw.circle(surface, (120, 170, 200), end, 2)

    pygame.draw.line(surface, (90, 130, 160), (0, 960), (MAP_WIDTH, 960), 1)
    pygame.draw.line(surface, (90, 130, 160), (0, 120), (MAP_WIDTH, 120), 1)

    font = pygame.font.Font(None, 18)
    small = pygame.font.Font(None, 14)
    for row in data["provinces"]:  # type: ignore[index]
        assert isinstance(row, dict)
        x, y = row["label_position"]  # type: ignore[misc]
        text = small.render(str(row["id"]), True, (20, 20, 20))
        surface.blit(text, (int(x) - text.get_width() // 2, int(y) - text.get_height() // 2))

    for sea in data["seas"]:  # type: ignore[index]
        assert isinstance(sea, dict)
        x, y = sea["label_position"]  # type: ignore[misc]
        text = font.render(str(sea["id"]).replace("mare_", ""), True, (170, 205, 225))
        surface.blit(text, (int(x) - text.get_width() // 2, int(y) - text.get_height() // 2))

    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))


def _write_svg(data: dict[str, object], path: Path) -> None:
    """Write a lightweight SVG preview of the generated map."""
    colors = {row["id"]: row["color"] for row in data["proconsulships"]}  # type: ignore[index]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{MAP_WIDTH}" height="{MAP_HEIGHT}" '
        f'viewBox="0 0 {MAP_WIDTH} {MAP_HEIGHT}">',
        f'<rect width="{MAP_WIDTH}" height="{MAP_HEIGHT}" fill="#182634"/>',
    ]
    for row in data["provinces"]:  # type: ignore[index]
        assert isinstance(row, dict)
        points = " ".join(f"{x},{y}" for x, y in row["polygon"])  # type: ignore[index]
        parts.append(
            f'<polygon points="{points}" fill="{colors[row["proconsulship"]]}" '
            'stroke="#202020" stroke-width="1.5"/>'
        )
    for row in data["provinces"]:  # type: ignore[index]
        assert isinstance(row, dict)
        x, y = row["label_position"]  # type: ignore[misc]
        parts.append(
            f'<text x="{x}" y="{y}" font-size="11" fill="#101010" '
            f'text-anchor="middle">{row["id"]}</text>'
        )
    for sea in data["seas"]:  # type: ignore[index]
        assert isinstance(sea, dict)
        x, y = sea["label_position"]  # type: ignore[misc]
        name = str(sea["id"]).replace("mare_", "")
        parts.append(
            f'<text x="{x}" y="{y}" font-size="16" fill="#aacde1" '
            f'text-anchor="middle">{name}</text>'
        )
    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    """Generate the map draft and previews."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=_REPO_ROOT / "build" / "mapgen",
        help="directory for the draft YAML and previews",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help="also install the draft as content/core/map.yaml",
    )
    args = parser.parse_args(argv)

    _validate_blocks()
    cells = _build_cells()
    adjacency = _build_adjacency(cells)
    data = _build_map_data(cells, adjacency)
    _validate_map(data, cells, adjacency)

    output: Path = args.output
    yaml_path = output / "map.yaml"
    _write_yaml(data, yaml_path)
    _draw_preview(data, output / "preview.png")
    _write_svg(data, output / "preview.svg")
    if args.install:
        _write_yaml(data, _REPO_ROOT / "content" / "core" / "map.yaml")

    print(f"Wrote {yaml_path}")
    print(f"Wrote {output / 'preview.png'}")
    print(f"Wrote {output / 'preview.svg'}")
    print(f"Provinces: {len(cells)}; sea routes: {len(data['sea_routes'])}")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
