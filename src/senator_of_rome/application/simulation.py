"""Per-tick simulation pipeline and the campaign's tick stages."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from senator_of_rome.application.ports.content import ContentPort, InformationRules
from senator_of_rome.application.resolvers.demography import run_demography
from senator_of_rome.application.resolvers.information import create_fact, deliver_due
from senator_of_rome.application.resolvers.succession import apply_death
from senator_of_rome.core.events import DomainEvent
from senator_of_rome.core.ids import EntityKind, EntityRef
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import CampaignCalendar, Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.mortality import roll_deaths
from senator_of_rome.domain.dynasty.rules import DynastyRules
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry
from senator_of_rome.domain.obligations.events import ObligationExpired

# Canonical end_turn order from docs/architecture.md section 7.2. Stages that
# are not implemented yet may be absent, but present stages must keep this order.
TICK_STAGE_ORDER: tuple[str, ...] = (
    "scheduler",
    "world",
    "powers",
    "seeds",
    "npc",
    "economy",
    "politics",
    "military",
    "information",
    "lifecycle",
    "endgame",
)


@dataclass(slots=True)
class TickContext:
    """Everything one simulation stage may read or mutate for a single tick."""

    state: CampaignState
    tick: Tick
    rng: RngService
    events: list[DomainEvent]

    def __post_init__(self) -> None:
        if not isinstance(self.state, CampaignState):
            raise TypeError("tick context state must be a CampaignState")
        if not isinstance(self.tick, int) or isinstance(self.tick, bool):
            raise TypeError("tick context tick must be an int")
        if self.state.tick != self.tick:
            raise ValueError(
                f"tick context tick {self.tick} does not match state.tick {self.state.tick}"
            )
        if not isinstance(self.rng, RngService):
            raise TypeError("tick context rng must be an RngService")
        if not isinstance(self.events, list):
            raise TypeError("tick context events must be a list")


TickStage = Callable[[TickContext], None]


class SimulationPort(Protocol):
    """Application-facing seam for advancing the world by one tick."""

    def tick(self, context: TickContext) -> None: ...


class TickPipeline:
    """Ordered collection of tick stages.

    Construction rejects unknown stages, duplicate names and stages registered
    out of the canonical order. A valid subset is allowed: unimplemented
    domains simply do not register a stage yet.
    """

    __slots__ = ("_stages",)

    def __init__(self, stages: Iterable[tuple[str, TickStage]]) -> None:
        prepared = tuple(stages)
        names = [name for name, _ in prepared]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate tick stages: {duplicates}")
        unknown = sorted(set(names) - set(TICK_STAGE_ORDER))
        if unknown:
            raise ValueError(f"unknown tick stages: {unknown}")
        positions = [TICK_STAGE_ORDER.index(name) for name in names]
        if positions != sorted(positions):
            raise ValueError(f"tick stages must follow the canonical order {TICK_STAGE_ORDER}")
        self._stages = prepared

    @property
    def stage_names(self) -> tuple[str, ...]:
        """Registered stage names in execution order."""
        return tuple(name for name, _ in self._stages)

    def tick(self, context: TickContext) -> None:
        """Run every registered stage exactly once for ``context``."""
        for _, stage in self._stages:
            stage(context)


class CampaignSimulation:
    """The campaign's tick simulation.

    The scheduler stage expires obligations; the information stage turns those
    domain events into facts and delivers due messages. When content and the
    campaign calendar are supplied, the lifecycle stage also rolls mortality and
    resolves succession.
    """

    __slots__ = ("_calendar", "_content", "_dynasty_rules", "_information_rules", "_pipeline")

    def __init__(
        self,
        information_rules: InformationRules | None = None,
        *,
        content: ContentPort | None = None,
        dynasty_rules: DynastyRules | None = None,
        calendar: CampaignCalendar | None = None,
    ) -> None:
        self._information_rules = information_rules
        self._content = content
        self._dynasty_rules = dynasty_rules
        self._calendar = calendar
        stages: list[tuple[str, TickStage]] = [
            ("scheduler", self._run_scheduler),
            ("information", self._run_information),
        ]
        if content is not None and dynasty_rules is not None and calendar is not None:
            stages.append(("lifecycle", self._run_lifecycle))
        self._pipeline = TickPipeline(stages)

    @property
    def pipeline(self) -> TickPipeline:
        """Exposed for diagnostics and tests."""
        return self._pipeline

    def tick(self, context: TickContext) -> None:
        self._pipeline.tick(context)

    def _run_scheduler(self, context: TickContext) -> None:
        for obligation in context.state.obligations.expire_due(context.tick):
            context.events.append(
                ObligationExpired(
                    tick=context.tick,
                    obligation_id=obligation.id,
                    kind=obligation.kind,
                )
            )

    def _run_information(self, context: TickContext) -> None:
        for event in context.events:
            if isinstance(event, ObligationExpired):
                create_fact(
                    context.state,
                    kind="obligation_expired",
                    tick=context.tick,
                    subjects=(
                        EntityRef(
                            kind=EntityKind.OBLIGATION,
                            entity_id=event.obligation_id,
                        ),
                    ),
                    data={"obligation_kind": event.kind},
                )
                context.state.chronicle.add(
                    ChronicleEntry(
                        tick=context.tick,
                        event_type="obligation_expired",
                        summary_key="chronicle.obligation_expired",
                        data={
                            "obligation_kind": event.kind,
                            "obligation_id": event.obligation_id,
                            "character_id": context.state.dynasty.active_character_id,
                        },
                    )
                )
        if self._information_rules is not None:
            deliver_due(
                context.state,
                actor_id=context.state.dynasty.active_character_id,
                tick=context.tick,
                rules=self._information_rules,
            )

    def _run_lifecycle(self, context: TickContext) -> None:
        content = self._content
        rules = self._dynasty_rules
        calendar = self._calendar
        if content is None or rules is None or calendar is None:  # pragma: no cover
            return
        run_demography(
            context.state,
            tick=context.tick,
            calendar=calendar,
            rng=context.rng,
            content=content,
            rules=rules.demography,
            life_stage=rules.life_stage,
        )
        deaths = roll_deaths(
            context.state.dynasty,
            tick=context.tick,
            calendar=calendar,
            rng=context.rng,
            rules=rules.mortality,
        )
        for character_id in deaths:
            outcome = apply_death(
                context.state,
                character_id,
                tick=context.tick,
                content=content,
                succession_rules=rules.succession,
            )
            if outcome.gens_extinct:
                break
