"""Build presentation-safe map views from static content and perceived knowledge.

The builder deliberately takes controllers as a parameter instead of reading the
scenario: callers must pass what the active character knows, not objective world
state.  Passing the scenario's starting controllers is acceptable only for the
initial common-knowledge map.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from senator_of_rome.application.views.map_view import (
    MapLegendNote,
    MapProvinceView,
    MapRegionView,
    MapRouteView,
    MapSeaView,
    MapView,
)
from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.validation import INDEPENDENT_CONTROLLER


def build_map_view(
    registry: ContentRegistry,
    *,
    known_provinces: Collection[str] | None = None,
    owners: Mapping[str, str] | None = None,
    contested: Collection[str] = (),
) -> MapView:
    """Build a map view from player knowledge.

    ``known_provinces=None`` means the whole map is known.  ``owners=None``
    means no ownership is displayed.
    """
    document = registry.map
    all_ids = {province.id for province in document.provinces}
    known = set(known_provinces) if known_provinces is not None else set(all_ids)
    unknown = sorted(known - all_ids)
    if unknown:
        raise ContentError(f"map view references unknown provinces: {unknown}")
    contested_set = set(contested)
    powers = {power.id: power for power in registry.scenario.powers}
    proconsulships = {row.id: row for row in document.proconsulships}

    region_ids = {province.proconsulship for province in document.provinces if province.id in known}
    regions = tuple(
        MapRegionView(
            id=region.id,
            name=registry.text(f"proconsulship.{region.id}.name"),
            color=region.color,
        )
        for region in document.proconsulships
        if region.id in region_ids
    )

    province_views: list[MapProvinceView] = []
    for province in document.provinces:
        if province.id not in known:
            continue
        region = proconsulships[province.proconsulship]
        owner_name: str | None = None
        owner_color: str | None = None
        if owners is not None:
            controller = owners.get(province.id)
            if controller is not None:
                if controller == INDEPENDENT_CONTROLLER:
                    owner_name = registry.text("controller.independent.name")
                    owner_color = registry.scenario.independent_color
                else:
                    power = powers.get(controller)
                    if power is None:
                        raise ContentError(
                            f"province {province.id} has unknown controller {controller}"
                        )
                    owner_name = registry.text(f"power.{power.id}.name")
                    owner_color = power.color
        province_views.append(
            MapProvinceView(
                id=province.id,
                name=registry.text(f"province.{province.id}.name"),
                proconsulship_id=region.id,
                proconsulship_name=registry.text(f"proconsulship.{region.id}.name"),
                color=region.color,
                label_position=province.label_position,
                polygon=province.polygon,
                neighbors=province.neighbors,
                port_position=province.port_position,
                edge=province.edge,
                owner_name=owner_name,
                owner_color=owner_color,
                contested=province.id in contested_set,
            )
        )

    known_positions = {view.id: view.port_position for view in province_views}
    route_views: list[MapRouteView] = []
    for route in document.sea_routes:
        source_position = known_positions.get(route.source)
        target_position = known_positions.get(route.target)
        if source_position is None or target_position is None:
            continue
        route_views.append(
            MapRouteView(
                id=route.id,
                source=route.source,
                target=route.target,
                seas=route.seas,
                map_distance=route.map_distance,
                source_position=source_position,
                target_position=target_position,
            )
        )
    routes = tuple(route_views)

    seas = tuple(
        MapSeaView(
            id=sea.id,
            name=registry.text(f"sea.{sea.id}.name"),
            label_position=sea.label_position,
        )
        for sea in document.seas
    )

    notes: list[MapLegendNote] = []
    if owners is not None:
        notes.append(MapLegendNote(kind="owner", text=registry.text("map.legend.owner_border")))
    if contested_set:
        notes.append(MapLegendNote(kind="contested", text=registry.text("map.legend.contested")))

    return MapView(
        width=document.grid.width,
        height=document.grid.height,
        title=registry.text("map.title"),
        regions=regions,
        provinces=tuple(province_views),
        seas=seas,
        routes=routes,
        legend_notes=tuple(notes),
    )
