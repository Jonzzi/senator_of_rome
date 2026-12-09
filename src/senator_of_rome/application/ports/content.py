"""Application ports and small DTOs for static content."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from senator_of_rome.application.ports.text import TextPort
from senator_of_rome.application.views.map_view import MapView
from senator_of_rome.core.ids import ScenarioId, require_id
from senator_of_rome.core.time import MONTHS_PER_YEAR, CampaignCalendar
from senator_of_rome.domain.dynasty.life_stage import LifeStage


@dataclass(frozen=True, slots=True)
class CalendarInfo:
    """Campaign calendar plus ordered month IDs for presentation."""

    calendar: CampaignCalendar
    month_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(self.month_ids) != MONTHS_PER_YEAR:
            raise ValueError(
                f"calendar must have {MONTHS_PER_YEAR} month ids, got {len(self.month_ids)}"
            )
        if len(set(self.month_ids)) != len(self.month_ids):
            raise ValueError("calendar month ids must be unique")


@dataclass(frozen=True, slots=True)
class TurnRules:
    """Turn-loop coefficients loaded from ``balance.yaml``."""

    ap_by_life_stage: Mapping[LifeStage, int]
    span_ticks_by_life_stage: Mapping[LifeStage, int]
    default_life_stage: LifeStage
    skip_personal_stress: int

    def __post_init__(self) -> None:
        for name, mapping in (
            ("ap_by_life_stage", self.ap_by_life_stage),
            ("span_ticks_by_life_stage", self.span_ticks_by_life_stage),
        ):
            missing = sorted(stage.value for stage in LifeStage if stage not in mapping)
            if missing:
                raise ValueError(f"{name} is missing life stages: {missing}")
            if any(value < 1 for value in mapping.values()):
                raise ValueError(f"{name} values must be positive")
            object.__setattr__(self, name, MappingProxyType(dict(mapping)))
        if not isinstance(self.default_life_stage, LifeStage):
            raise TypeError("default_life_stage must be a LifeStage")
        if self.skip_personal_stress < 0:
            raise ValueError("skip_personal_stress must be non-negative")

    def ap_for(self, stage: LifeStage) -> int:
        """Return base action points for a life stage."""
        try:
            return self.ap_by_life_stage[stage]
        except KeyError as exc:
            raise ValueError(f"no AP rule for life stage {stage.value}") from exc

    def span_for(self, stage: LifeStage) -> int:
        """Return the number of ticks consumed by one turn."""
        try:
            return self.span_ticks_by_life_stage[stage]
        except KeyError as exc:
            raise ValueError(f"no turn span rule for life stage {stage.value}") from exc


@dataclass(frozen=True, slots=True)
class ScenarioStart:
    """The starting political situation in a presentation-independent form."""

    id: ScenarioId
    start_tick: int
    independent_color: str
    controllers: Mapping[str, str]
    contested: tuple[str, ...]
    playable_power_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", ScenarioId(require_id(self.id, field="scenario.id")))
        if self.start_tick < 0:
            raise ValueError("start_tick must be non-negative")
        if not self.controllers:
            raise ValueError("scenario must define at least one province controller")
        object.__setattr__(
            self,
            "playable_power_id",
            require_id(self.playable_power_id, field="scenario.playable_power_id"),
        )
        controllers = {
            require_id(province_id, field="scenario.controllers.key"): require_id(
                controller_id,
                field=f"scenario.controllers[{province_id}]",
            )
            for province_id, controller_id in self.controllers.items()
        }
        object.__setattr__(self, "controllers", MappingProxyType(controllers))
        object.__setattr__(self, "contested", tuple(sorted(set(self.contested))))


class ContentPort(TextPort, Protocol):
    """Read-only access to static content needed by the application layer."""

    @property
    def content_version(self) -> str: ...

    @property
    def schema_version(self) -> int: ...

    @property
    def calendar_info(self) -> CalendarInfo: ...

    @property
    def turn_rules(self) -> TurnRules: ...

    def scenario_start(self) -> ScenarioStart: ...

    def build_map_view(
        self,
        *,
        known_provinces: Collection[str] | None = None,
        owners: Mapping[str, str] | None = None,
        contested: Collection[str] = (),
    ) -> MapView: ...
