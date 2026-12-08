"""Immutable content registry assembled at startup."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from senator_of_rome.application.ports.content import (
    CalendarInfo,
    ScenarioStart,
    TurnRules,
)
from senator_of_rome.application.views.map_view import MapView
from senator_of_rome.content.loader import (
    ContentError,
    load_balance,
    load_calendar,
    load_localization,
    load_manifest,
    load_map,
    load_scenario,
)
from senator_of_rome.content.schema import (
    BalanceDocument,
    CalendarDocument,
    ManifestDocument,
    MapDocument,
    ScenarioDocument,
)
from senator_of_rome.core.ids import ScenarioId
from senator_of_rome.core.time import CampaignCalendar
from senator_of_rome.domain.dynasty.life_stage import LifeStage


@dataclass(frozen=True, slots=True)
class ContentRegistry:
    """All static content needed for one session.

    The registry is the infrastructure implementation of
    :class:`~senator_of_rome.application.ports.content.ContentPort`. It exposes
    plain DTOs so the application layer never imports content modules.
    """

    map: MapDocument
    scenario: ScenarioDocument
    localization: Mapping[str, str]
    manifest: ManifestDocument
    calendar: CalendarDocument
    balance: BalanceDocument

    @classmethod
    def from_root(
        cls,
        root: Path,
        *,
        language: str = "ru",
        scenario: str = "start_300bc",
    ) -> ContentRegistry:
        """Load content from a ``content/`` directory."""
        localization = load_localization(root / "localization" / f"{language}.yaml")
        return cls(
            map=load_map(root / "core" / "map.yaml"),
            scenario=load_scenario(root / "scenarios" / f"{scenario}.yaml"),
            localization=MappingProxyType(localization),
            manifest=load_manifest(root / "manifest.yaml"),
            calendar=load_calendar(root / "core" / "calendar.yaml"),
            balance=load_balance(root / "core" / "balance.yaml"),
        )

    @property
    def content_version(self) -> str:
        """Content version pinned into every campaign save."""
        return self.manifest.content_version

    @property
    def schema_version(self) -> int:
        """Save-schema version the content was authored for."""
        return self.manifest.schema_version

    @property
    def calendar_info(self) -> CalendarInfo:
        """Campaign calendar plus month IDs for presentation."""
        return CalendarInfo(
            calendar=CampaignCalendar(
                start_year=self.calendar.start_year,
                year_count=self.calendar.year_count,
            ),
            month_ids=tuple(month.id for month in self.calendar.months),
        )

    @property
    def turn_rules(self) -> TurnRules:
        """Turn-loop coefficients from ``balance.yaml``."""
        turn = self.balance.turn
        return TurnRules(
            ap_by_life_stage={
                LifeStage.CHILDHOOD: turn.ap.childhood,
                LifeStage.CURSUS: turn.ap.cursus,
                LifeStage.FULL: turn.ap.full,
            },
            span_ticks_by_life_stage={
                LifeStage.CHILDHOOD: turn.span_ticks.childhood,
                LifeStage.CURSUS: turn.span_ticks.cursus,
                LifeStage.FULL: turn.span_ticks.full,
            },
            default_life_stage=LifeStage(turn.default_life_stage),
            skip_personal_stress=turn.skip_personal_stress,
        )

    def scenario_start(self) -> ScenarioStart:
        """Convert the scenario document into an application DTO."""
        playable = [power.id for power in self.scenario.powers if power.playable]
        if len(playable) != 1:
            raise ContentError(
                f"scenario {self.scenario.id!r} must have exactly one playable power, "
                f"got {playable}"
            )
        return ScenarioStart(
            id=ScenarioId(self.scenario.id),
            start_tick=self.scenario.start_tick,
            independent_color=self.scenario.independent_color,
            controllers={row.id: row.controller for row in self.scenario.provinces},
            contested=tuple(row.id for row in self.scenario.provinces if row.contested),
            playable_power_id=playable[0],
        )

    def text(self, key: str) -> str:
        """Return a localized string or raise a clear error."""
        try:
            return self.localization[key]
        except KeyError as exc:
            raise KeyError(f"missing localization key: {key}") from exc

    def build_map_view(
        self,
        *,
        known_provinces: Collection[str] | None = None,
        owners: Mapping[str, str] | None = None,
        contested: Collection[str] = (),
    ) -> MapView:
        """Build a presentation-safe map view without leaking world state."""
        # Lazy import: view_builder imports ContentRegistry for its type.
        from senator_of_rome.content.view_builder import build_map_view

        return build_map_view(
            self,
            known_provinces=known_provinces,
            owners=owners,
            contested=contested,
        )
