"""Pydantic schemas for static content.

Schemas live on the content boundary: YAML is parsed and validated here, then
converted to plain domain objects.  IDs are stable Latin ``snake_case`` strings;
localized names never appear in these files.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

from senator_of_rome.core.ids import EntityKind, is_valid_id
from senator_of_rome.core.time import TICKS_PER_MONTH, TICKS_PER_YEAR

_HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
_SEMVER = r"^[0-9]+\.[0-9]+\.[0-9]+$"
Coordinate = Annotated[int, Field(ge=-100_000, le=100_000)]
LifeStageName = Literal["childhood", "cursus", "full"]
ScalarValue = StrictStr | StrictInt | StrictBool
SecrecyName = Literal["public", "restricted", "secret"]
ClaimTruthName = Literal["true", "false", "partial", "unknown"]
ClaimDisplayName = Literal["exact", "verbal", "hidden"]
MessageCategoryName = Literal[
    "official",
    "administrative",
    "military",
    "personal",
    "economic",
    "religious",
    "political",
    "external",
    "rumor",
    "urgent",
]
ChannelName = Literal["familia", "clientela", "amicitia", "kin", "women", "public_life"]
DeliveryModeName = Literal["letter", "rumor", "personal", "public"]
PhaseName = Literal["letters", "economy", "senate", "army", "personal"]


def _validate_identifier(value: str) -> str:
    if not is_valid_id(value):
        raise ValueError(f"invalid id: {value!r}")
    return value


def _validate_scalar_mapping(value: dict[str, ScalarValue]) -> dict[str, ScalarValue]:
    for key in value:
        if not is_valid_id(key):
            raise ValueError(f"invalid data key: {key!r}")
    return value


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


class InformationBalanceSpec(_StrictModel):
    """Message queue and perception coefficients."""

    queue_limit: Annotated[int, Field(ge=1)]
    history_limit: Annotated[int, Field(ge=0)]
    priority_urgency_weight: Annotated[int, Field(ge=0)]
    priority_importance_weight: Annotated[int, Field(ge=0)]
    quantity_low_max: Annotated[int, Field(ge=0)]
    quantity_high_min: Annotated[int, Field(gt=0)]

    @model_validator(mode="after")
    def _validate_quantity_thresholds(self) -> InformationBalanceSpec:
        if self.quantity_high_min <= self.quantity_low_max:
            raise ValueError("information.quantity_high_min must be greater than quantity_low_max")
        return self


class BalanceDocument(_StrictModel):
    """All balance coefficients that are safe to expose as content."""

    format: Literal[1]
    turn: TurnBalanceSpec
    information: InformationBalanceSpec


class EntityRefSpec(_StrictModel):
    """Typed reference to a domain entity."""

    kind: EntityKind
    id: str

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        return _validate_identifier(value)


class CreateObligationEffectSpec(_StrictModel):
    """Effect that opens an obligation with a relative deadline."""

    type: Literal["create_obligation"]
    kind: str
    due_in_ticks: Annotated[int, Field(ge=0)]

    @field_validator("kind")
    @classmethod
    def _validate_kind(cls, value: str) -> str:
        return _validate_identifier(value)


class CreateFactEffectSpec(_StrictModel):
    """Effect that records an objective fact."""

    type: Literal["create_fact"]
    kind: str
    subjects: tuple[EntityRefSpec, ...] = ()
    data: dict[str, ScalarValue] = Field(default_factory=dict)
    secrecy: SecrecyName = "restricted"

    @field_validator("kind")
    @classmethod
    def _validate_kind(cls, value: str) -> str:
        return _validate_identifier(value)

    @field_validator("data")
    @classmethod
    def _validate_data(cls, value: dict[str, ScalarValue]) -> dict[str, ScalarValue]:
        return _validate_scalar_mapping(value)


class QueueMessageEffectSpec(_StrictModel):
    """Effect that schedules a content-defined message."""

    type: Literal["queue_message"]
    message_id: str
    delay_ticks: Annotated[int, Field(ge=0)] = 0
    recipient: str = "player"

    @field_validator("message_id", "recipient")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        return _validate_identifier(value)


class AdjustApEffectSpec(_StrictModel):
    """Effect that changes the current turn's remaining AP."""

    type: Literal["adjust_ap"]
    delta: int


EffectSpec = Annotated[
    CreateObligationEffectSpec | CreateFactEffectSpec | QueueMessageEffectSpec | AdjustApEffectSpec,
    Field(discriminator="type"),
]


class ClaimTemplateSpec(_StrictModel):
    """Content instructions for creating one fact and claim pair."""

    statement_key: str = Field(min_length=1)
    truth: ClaimTruthName
    secrecy: SecrecyName = "restricted"
    display: ClaimDisplayName = "verbal"
    subjects: tuple[EntityRefSpec, ...] = ()
    data: dict[str, ScalarValue] = Field(default_factory=dict)
    fact_kind: str | None = None
    fact_data: dict[str, ScalarValue] = Field(default_factory=dict)

    @field_validator("data", "fact_data")
    @classmethod
    def _validate_data(cls, value: dict[str, ScalarValue]) -> dict[str, ScalarValue]:
        return _validate_scalar_mapping(value)

    @field_validator("fact_kind")
    @classmethod
    def _validate_fact_kind(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_identifier(value)

    @model_validator(mode="after")
    def _validate_fact_pair(self) -> ClaimTemplateSpec:
        if self.fact_kind is None and self.fact_data:
            raise ValueError("claim fact_data requires fact_kind")
        return self


class ReplySpec(_StrictModel):
    """One reply option attached to a message."""

    id: str
    cost_ap: Annotated[int, Field(ge=0)] = 0
    effects: tuple[EffectSpec, ...] = ()

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        return _validate_identifier(value)


class MessageSpec(_StrictModel):
    """Content definition of one kind of message."""

    id: str
    category: MessageCategoryName
    channel: ChannelName
    delivery: DeliveryModeName
    sender: str | None = None
    urgency: Annotated[int, Field(ge=1, le=4)] = 2
    importance: Annotated[int, Field(ge=1, le=3)] = 2
    reliability: Annotated[int, Field(ge=1, le=3)] = 2
    claim: ClaimTemplateSpec
    replies: tuple[ReplySpec, ...] = ()

    @field_validator("id", "sender")
    @classmethod
    def _validate_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_identifier(value)

    @model_validator(mode="after")
    def _validate_replies(self) -> MessageSpec:
        ids = [reply.id for reply in self.replies]
        if len(set(ids)) != len(ids):
            raise ValueError(f"message {self.id!r} has duplicate reply ids")
        return self


class MessageDocument(_StrictModel):
    """A file of message definitions."""

    format: Literal[1]
    messages: Annotated[tuple[MessageSpec, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _validate_ids(self) -> MessageDocument:
        ids = [message.id for message in self.messages]
        if len(set(ids)) != len(ids):
            raise ValueError("message ids must be unique")
        return self


class ActionSpec(_StrictModel):
    """Content definition of a phase-bound action."""

    id: str
    phase: PhaseName
    cost_ap: Annotated[int, Field(ge=0)] = 0
    effects: tuple[EffectSpec, ...] = ()

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        return _validate_identifier(value)


class ActionDocument(_StrictModel):
    """A file of player actions."""

    format: Literal[1]
    actions: Annotated[tuple[ActionSpec, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _validate_ids(self) -> ActionDocument:
        ids = [action.id for action in self.actions]
        if len(set(ids)) != len(ids):
            raise ValueError("action ids must be unique")
        return self


class LetterTopicSpec(_StrictModel):
    """Content definition of a letter the player may write."""

    id: str
    recipient: str
    cost_ap: Annotated[int, Field(ge=0)] = 0
    reply_message: str
    reply_delay_ticks: Annotated[int, Field(ge=0)] = 1

    @field_validator("id", "recipient", "reply_message")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        return _validate_identifier(value)


class LetterDocument(_StrictModel):
    """A file of letter topics."""

    format: Literal[1]
    topics: Annotated[tuple[LetterTopicSpec, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _validate_ids(self) -> LetterDocument:
        ids = [topic.id for topic in self.topics]
        if len(set(ids)) != len(ids):
            raise ValueError("letter topic ids must be unique")
        return self
