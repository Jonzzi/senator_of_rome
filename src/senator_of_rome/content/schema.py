"""Pydantic schemas for static content.

Schemas live on the content boundary: YAML is parsed and validated here, then
converted to plain domain objects.  IDs are stable Latin ``snake_case`` strings;
localized names never appear in these files.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from senator_of_rome.core.ids import is_valid_id

_HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
Coordinate = Annotated[int, Field(ge=-100_000, le=100_000)]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GridSpec(_StrictModel):
    """Logical map grid in pixels."""

    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]


class ProconsulshipSpec(_StrictModel):
    """A proconsulship and its map colour."""

    id: str
    color: str = Field(pattern=_HEX_COLOR)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid proconsulship id: {value!r}")
        return value


class ProvinceSpec(_StrictModel):
    """A province polygon plus its map and adjacency metadata."""

    id: str
    proconsulship: str
    edge: bool = False
    label_position: tuple[Coordinate, Coordinate]
    port_position: tuple[Coordinate, Coordinate] | None = None
    neighbors: tuple[str, ...] = ()
    polygon: Annotated[tuple[tuple[Coordinate, Coordinate], ...], Field(min_length=3)]

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid province id: {value!r}")
        return value

    @field_validator("neighbors")
    @classmethod
    def _validate_neighbor_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for neighbor in value:
            if not is_valid_id(neighbor):
                raise ValueError(f"invalid neighbor id: {neighbor!r}")
        return value


class SeaSpec(_StrictModel):
    """A logical sea node with a label anchor."""

    id: str
    label_position: tuple[Coordinate, Coordinate]

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid sea id: {value!r}")
        return value


class SeaRouteSpec(_StrictModel):
    """A schematic sea connection between two port provinces."""

    id: str
    source: str
    target: str
    seas: Annotated[tuple[str, ...], Field(min_length=1)]
    map_distance: Annotated[int, Field(gt=0)]

    @field_validator("id", "source", "target")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid id: {value!r}")
        return value

    @field_validator("seas")
    @classmethod
    def _validate_sea_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for sea_id in value:
            if not is_valid_id(sea_id):
                raise ValueError(f"invalid sea id: {sea_id!r}")
        return value


class LandEdgeSpec(_StrictModel):
    """A land connection not expressed by a shared polygon edge."""

    source: str
    target: str
    reason: str

    @field_validator("source", "target")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid id: {value!r}")
        return value

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("land edge reason must not be empty")
        return value


class MapDocument(_StrictModel):
    """The complete static map document from ``map.yaml``."""

    format: Literal[1]
    grid: GridSpec
    proconsulships: Annotated[tuple[ProconsulshipSpec, ...], Field(min_length=1)]
    provinces: Annotated[tuple[ProvinceSpec, ...], Field(min_length=1)]
    seas: tuple[SeaSpec, ...]
    sea_routes: tuple[SeaRouteSpec, ...]
    land_edges: tuple[LandEdgeSpec, ...] = ()


Government = Literal[
    "republic",
    "kingdom",
    "federation",
    "city_state",
    "theocracy",
    "tyranny",
    "tribe",
]


class PowerSpec(_StrictModel):
    """A playable or AI state."""

    id: str
    government: Government
    color: str = Field(pattern=_HEX_COLOR)
    playable: bool = False

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid power id: {value!r}")
        return value


class ScenarioProvinceSpec(_StrictModel):
    """Starting controller of one province."""

    id: str
    controller: str
    contested: bool = False

    @field_validator("id", "controller")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid id: {value!r}")
        return value


class ScenarioDocument(_StrictModel):
    """A starting political situation."""

    format: Literal[1]
    id: str
    start_tick: Annotated[int, Field(ge=0)]
    independent_color: str = Field(default="#7c7c72", pattern=_HEX_COLOR)
    powers: Annotated[tuple[PowerSpec, ...], Field(min_length=1)]
    provinces: Annotated[tuple[ScenarioProvinceSpec, ...], Field(min_length=1)]

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid scenario id: {value!r}")
        return value
