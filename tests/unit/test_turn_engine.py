from __future__ import annotations

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.simulation import TickContext
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.life_stage import LifeStage
from senator_of_rome.domain.time.turn import Phase


class RecordingSimulation:
    """Test double that records processed ticks in order."""

    def __init__(self) -> None:
        self.ticks: list[int] = []

    def tick(self, context: TickContext) -> None:
        self.ticks.append(context.tick)


def _engine(registry: ContentRegistry, simulation: RecordingSimulation) -> TurnEngine:
    return TurnEngine(
        registry.turn_rules,
        registry.calendar_info.calendar,
        simulation,
    )


def test_begin_turn_applies_life_stage_rules(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    simulation = RecordingSimulation()
    engine = _engine(registry, simulation)

    state.dynasty.player.life_stage = LifeStage.CURSUS
    state.turn.phase = Phase.SENATE
    state.turn.ap_total = 1
    state.turn.ap_remaining = 0
    engine.begin_turn(state)

    assert state.turn.phase is Phase.LETTERS
    assert state.turn.ap_total == 2
    assert state.turn.ap_remaining == 2
    assert state.turn.span_ticks == 2

    state.dynasty.player.life_stage = LifeStage.CHILDHOOD
    engine.begin_turn(state)
    assert state.turn.ap_total == 1
    assert state.turn.span_ticks == 24


def test_advance_phase_moves_forward_only(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    engine = _engine(registry, RecordingSimulation())

    assert engine.advance_phase(state) is Phase.ECONOMY
    assert engine.advance_phase(state) is Phase.SENATE
    assert engine.advance_phase(state) is Phase.ARMY
    assert engine.advance_phase(state) is Phase.PERSONAL
    with pytest.raises(ValueError, match="last phase"):
        engine.advance_phase(state)
    assert state.turn.phase is Phase.PERSONAL


def test_end_turn_processes_the_whole_span_and_begins_the_next_turn(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    state.dynasty.player.life_stage = LifeStage.CHILDHOOD
    simulation = RecordingSimulation()
    engine = _engine(registry, simulation)
    engine.begin_turn(state)
    state.turn.ap_remaining = 0

    report = engine.end_turn(state, RngService(7))

    assert report.ticks_processed == 24
    assert not report.campaign_finished
    assert simulation.ticks == list(range(24))
    assert state.tick == 24
    assert state.turn.index == 1
    assert state.turn.phase is Phase.LETTERS
    assert state.turn.ap_total == 1
    assert state.turn.ap_remaining == 1
    assert state.turn.span_ticks == 24
    assert not state.turn.finished
    assert not state.endgame.is_finished


def test_last_turn_finishes_the_campaign_at_the_last_tick(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    simulation = RecordingSimulation()
    engine = _engine(registry, simulation)
    last_tick = registry.calendar_info.calendar.last_tick
    state.tick = last_tick
    state.turn.index = 9599
    state.turn.span_ticks = 1
    state.turn.ap_remaining = 2

    report = engine.end_turn(state, RngService(7))

    assert report.campaign_finished
    assert report.ticks_processed == 1
    assert simulation.ticks == [9599]
    assert state.tick == last_tick
    assert state.endgame.is_finished
    assert state.endgame.finished_tick == last_tick
    assert state.turn.finished
    assert state.turn.ap_remaining == 0


def test_turn_span_is_clamped_to_the_campaign_horizon(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    simulation = RecordingSimulation()
    engine = _engine(registry, simulation)
    state.dynasty.player.life_stage = LifeStage.CHILDHOOD
    state.tick = Tick(9594)
    engine.begin_turn(state)

    assert state.turn.span_ticks == 6
    report = engine.end_turn(state, RngService(7))

    assert report.campaign_finished
    assert simulation.ticks == [9594, 9595, 9596, 9597, 9598, 9599]
    assert state.tick == 9599
    assert state.endgame.finished_tick == 9599


def test_finished_campaign_cannot_start_or_end_more_turns(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    engine = _engine(registry, RecordingSimulation())
    state.tick = registry.calendar_info.calendar.last_tick
    state.endgame.finish(state.tick)
    state.turn.finished = True

    with pytest.raises(ValueError, match="finished"):
        engine.begin_turn(state)
    with pytest.raises(ValueError, match="finished"):
        engine.end_turn(state, RngService(7))
    with pytest.raises(ValueError, match="finished"):
        engine.advance_phase(state)
