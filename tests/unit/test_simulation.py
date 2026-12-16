from __future__ import annotations

from collections.abc import Callable

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.simulation import (
    TICK_STAGE_ORDER,
    CampaignSimulation,
    TickContext,
    TickPipeline,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.obligations.events import ObligationExpired
from senator_of_rome.domain.obligations.state import (
    Obligation,
    ObligationsState,
    ObligationStatus,
)


def _context(registry: ContentRegistry, tick: int) -> TickContext:
    state = create_campaign(registry, campaign_seed=7)
    state.tick = Tick(tick)
    return TickContext(state=state, tick=Tick(tick), rng=RngService(7), events=[])


def test_pipeline_runs_registered_stages_in_canonical_order(
    registry: ContentRegistry,
) -> None:
    calls: list[str] = []

    def stage(name: str) -> Callable[[TickContext], None]:
        def run(context: TickContext) -> None:
            calls.append(name)

        return run

    pipeline = TickPipeline(
        (
            ("scheduler", stage("scheduler")),
            ("world", stage("world")),
            ("economy", stage("economy")),
            ("endgame", stage("endgame")),
        )
    )

    pipeline.tick(_context(registry, 0))

    assert calls == ["scheduler", "world", "economy", "endgame"]
    assert pipeline.stage_names == ("scheduler", "world", "economy", "endgame")
    assert tuple(name for name in pipeline.stage_names) == TICK_STAGE_ORDER[:2] + (
        "economy",
        "endgame",
    )


def test_pipeline_rejects_unknown_duplicate_and_out_of_order_stages() -> None:
    def noop(context: TickContext) -> None:
        return None

    with pytest.raises(ValueError, match="unknown"):
        TickPipeline((("bogus", noop),))
    with pytest.raises(ValueError, match="duplicate"):
        TickPipeline((("scheduler", noop), ("scheduler", noop)))
    with pytest.raises(ValueError, match="canonical order"):
        TickPipeline((("world", noop), ("scheduler", noop)))


def test_obligation_expires_only_after_its_due_tick(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    state.obligations = ObligationsState(
        entries=(
            Obligation(id="ob_letter", kind="letter", due_tick=Tick(3)),
            Obligation(id="ob_deadline", kind="deadline", due_tick=Tick(5)),
            Obligation(
                id="ob_done",
                kind="letter",
                due_tick=Tick(1),
                status=ObligationStatus.DONE,
            ),
        )
    )
    simulation = CampaignSimulation()

    state.tick = Tick(3)
    context = TickContext(state=state, tick=Tick(3), rng=RngService(7), events=[])
    simulation.tick(context)
    assert context.events == []
    assert state.obligations.entries[0].status is ObligationStatus.OPEN

    state.tick = Tick(4)
    context = TickContext(state=state, tick=Tick(4), rng=RngService(7), events=[])
    simulation.tick(context)
    assert len(context.events) == 1
    event = context.events[0]
    assert isinstance(event, ObligationExpired)
    assert event.obligation_id == "ob_letter"
    assert event.kind == "letter"
    assert event.tick == 4
    assert state.obligations.entries[0].status is ObligationStatus.EXPIRED
    assert state.obligations.entries[1].status is ObligationStatus.OPEN
    assert state.obligations.entries[2].status is ObligationStatus.DONE
    chronicle_entry = state.chronicle.entries[-1]
    assert chronicle_entry.tick == Tick(4)
    assert chronicle_entry.event_type == "obligation_expired"
    assert chronicle_entry.summary_key == "chronicle.obligation_expired"
    assert chronicle_entry.data["obligation_id"] == "ob_letter"
    assert chronicle_entry.data["obligation_kind"] == "letter"

    state.tick = Tick(6)
    context = TickContext(state=state, tick=Tick(6), rng=RngService(7), events=[])
    simulation.tick(context)
    assert [
        event.obligation_id for event in context.events if isinstance(event, ObligationExpired)
    ] == ["ob_deadline"]
    assert state.obligations.entries[1].status is ObligationStatus.EXPIRED


def test_tick_context_rejects_a_mismatched_state_tick(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    state.tick = Tick(1)

    with pytest.raises(ValueError, match="does not match"):
        TickContext(state=state, tick=Tick(2), rng=RngService(7), events=[])
