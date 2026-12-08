"""Pydantic schemas for static content.

Schemas live on the content boundary: YAML is parsed and validated here, then
converted to plain domain objects.  IDs are stable Latin ``snake_case`` strings;
localized names never appear in these files.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from senator_of_rome.core.ids import is_valid_id
from senator_of_rome.core.time import TICKS_PER_MONTH, TICKS_PER_YEAR

_HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
_SEMVER = r"^[0-9]+\.[0-9]+\.[0-9]+$"
Coordinate = Annotated[int, Field(ge=-100_000, le=100_000)]
LifeStageName = Literal["childhood", "cursus", "full"]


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


class ManifestDocument(_StrictModel):
    """Content version and the explicit list of loaded files."""

    format: Literal[1]
    content_version: str = Field(pattern=_SEMVER)
    schema_version: Annotated[int, Field(ge=1)]
    files: Annotated[tuple[str, ...], Field(min_length=1)]

    @field_validator("files")
    @classmethod
    def _validate_files(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        seen: set[str] = set()
        for item in value:
            pure = PurePosixPath(item)
            if pure.is_absolute() or ".." in pure.parts or pure.suffix != ".yaml":
                raise ValueError(f"manifest path must be a relative YAML path: {item!r}")
            if item in seen:
                raise ValueError(f"duplicate manifest path: {item!r}")
            seen.add(item)
        return value


class CalendarMonthSpec(_StrictModel):
    """One month with its stable ID and Latin display name."""

    id: str
    latin: str

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not is_valid_id(value):
            raise ValueError(f"invalid month id: {value!r}")
        return value

    @field_validator("latin")
    @classmethod
    def _validate_latin(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("month latin name must not be empty")
        return value


class CalendarDocument(_StrictModel):
    """Campaign horizon and month names.

    The half-month tick is a structural invariant in the current model, so the
    document must agree with :mod:`senator_of_rome.core.time`.
    """

    format: Literal[1]
    start_year: int
    year_count: Annotated[int, Field(gt=0)]
    ticks_per_year: Literal[24]
    ticks_per_month: Literal[2]
    leap_policy: Literal["absorb"]
    months: Annotated[tuple[CalendarMonthSpec, ...], Field(min_length=12, max_length=12)]

    @field_validator("start_year")
    @classmethod
    def _validate_start_year(cls, value: int) -> int:
        if value == 0:
            raise ValueError("start_year zero does not exist")
        return value

    @field_validator("ticks_per_year")
    @classmethod
    def _validate_ticks_per_year(cls, value: int) -> int:
        if value != TICKS_PER_YEAR:
            raise ValueError(f"ticks_per_year must be {TICKS_PER_YEAR}, got {value}")
        return value

    @field_validator("ticks_per_month")
    @classmethod
    def _validate_ticks_per_month(cls, value: int) -> int:
        if value != TICKS_PER_MONTH:
            raise ValueError(f"ticks_per_month must be {TICKS_PER_MONTH}, got {value}")
        return value

    @model_validator(mode="after")
    def _validate_months(self) -> CalendarDocument:
        ids = [month.id for month in self.months]
        if len(set(ids)) != len(ids):
            raise ValueError("calendar month ids must be unique")
        return self


class ApByLifeStageSpec(_StrictModel):
    """Base action points for the three life phases."""

    childhood: Annotated[int, Field(ge=1)]
    cursus: Annotated[int, Field(ge=1)]
    full: Annotated[int, Field(ge=1)]


class SpanByLifeStageSpec(_StrictModel):
    """Ticks consumed by one player turn in each life phase."""

    childhood: Annotated[int, Field(ge=1)]
    cursus: Annotated[int, Field(ge=1)]
    full: Annotated[int, Field(ge=1)]


class TurnBalanceSpec(_StrictModel):
    """Turn-loop coefficients."""

    default_life_stage: LifeStageName
    ap: ApByLifeStageSpec
    span_ticks: SpanByLifeStageSpec
    skip_personal_stress: Annotated[int, Field(ge=0)]


class BalanceDocument(_StrictModel):
    """All balance coefficients that are safe to expose as content."""

    format: Literal[1]
    turn: TurnBalanceSpec
