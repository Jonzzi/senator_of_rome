"""Presentation-safe view models built from player knowledge, never from WorldState."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MapRegionView:
    """Legend entry for one proconsulship."""

    id: str
    name: str
    color: str


@dataclass(frozen=True, slots=True)
class MapProvinceView:
    """One province as the player currently knows it."""

    id: str
    name: str
    proconsulship_id: str
    proconsulship_name: str
    color: str
    label_position: tuple[int, int]
    polygon: tuple[tuple[int, int], ...]
    neighbors: tuple[str, ...]
    port_position: tuple[int, int] | None
    edge: bool = False
    owner_name: str | None = None
    owner_color: str | None = None
    contested: bool = False


@dataclass(frozen=True, slots=True)
class MapSeaView:
    """A labelled sea node."""

    id: str
    name: str
    label_position: tuple[int, int]


@dataclass(frozen=True, slots=True)
class MapRouteView:
    """A schematic sea route between two known ports."""

    id: str
    source: str
    target: str
    seas: tuple[str, ...]
    map_distance: int
    source_position: tuple[int, int]
    target_position: tuple[int, int]


@dataclass(frozen=True, slots=True)
class MapLegendNote:
    """A short explanation shown under the region legend."""

    kind: str
    text: str


@dataclass(frozen=True, slots=True)
class MapView:
    """Everything the map screen may draw."""

    width: int
    height: int
    title: str
    regions: tuple[MapRegionView, ...]
    provinces: tuple[MapProvinceView, ...]
    seas: tuple[MapSeaView, ...]
    routes: tuple[MapRouteView, ...]
    legend_notes: tuple[MapLegendNote, ...] = ()
