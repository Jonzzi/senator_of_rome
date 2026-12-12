from __future__ import annotations

from dataclasses import replace

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.resolvers.succession import apply_death
from senator_of_rome.application.simulation import TickContext
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.birth import BirthDate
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
        life_stage_policy=registry.dynasty_rules.life_stage,
    )


def _set_stage(state, registry: ContentRegistry, stage: LifeStage) -> None:  # type: ignore[no-untyped-def]
    year = registry.calendar_info.calendar.to_date(state.tick).historical_year
    if stage is LifeStage.CHILDHOOD:
        age = registry.dynasty_rules.life_stage.childhood_max_age - 1
    elif stage is LifeStage.CURSUS:
        age = registry.dynasty_rules.life_stage.childhood_max_age + 1
    else:
        age = registry.dynasty_rules.life_stage.cursus_max_age + 1
    character = state.dynasty.active_character
    state.dynasty.replace_character(replace(character, birth=BirthDate.from_age(year, age)))


def test_begin_turn_applies_life_stage_rules(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    simulation = RecordingSimulation()
    engine = _engine(registry, simulation)

    _set_stage(state, registry, LifeStage.CURSUS)
    state.turn.phase = Phase.SENATE
    state.turn.ap_total = 1
    state.turn.ap_remaining = 0
    engine.begin_turn(state)

    assert state.turn.phase is Phase.LETTERS
    assert state.turn.ap_total == 2
    assert state.turn.ap_remaining == 2
    assert state.turn.span_ticks == 2

    _set_stage(state, registry, LifeStage.CHILDHOOD)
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
    _set_stage(state, registry, LifeStage.CHILDHOOD)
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
    state.tick = Tick(9594)
    _set_stage(state, registry, LifeStage.CHILDHOOD)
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


class KillingSimulation:
    """Test double that applies a death at one configured tick."""

    def __init__(
        self,
        registry: ContentRegistry,
        *,
        kill_tick: int,
        kill_all: bool = False,
    ) -> None:
        self._registry = registry
        self._kill_tick = kill_tick
        self._kill_all = kill_all

    def tick(self, context: TickContext) -> None:
        if context.tick != self._kill_tick:
            return
        active = context.state.dynasty.active_character_id
        if self._kill_all:
            for character in list(context.state.dynasty.characters.values()):
                if character.alive and character.id != active:
                    context.state.dynasty.mark_dead(character.id, context.tick)
        apply_death(
            context.state,
            active,
            tick=context.tick,
            content=self._registry,
            succession_rules=self._registry.dynasty_rules.succession,
        )


def test_active_death_interrupts_the_turn_and_the_heir_starts_a_new_one(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    state.turn.span_ticks = 3
    state.turn.ap_remaining = 1
    simulation = KillingSimulation(registry, kill_tick=1)
    engine = TurnEngine(
        registry.turn_rules,
        registry.calendar_info.calendar,
        simulation,
        life_stage_policy=registry.dynasty_rules.life_stage,
    )

    report = engine.end_turn(state, RngService(7))

    assert report.active_character_changed
    assert not report.campaign_finished
    assert report.ticks_processed == 2
    assert state.dynasty.active_character_id == "test_char_marcus"
    assert state.tick == 2
    assert state.turn.index == 1
    assert state.turn.span_ticks == 24
    assert state.turn.ap_total == 1
    assert state.turn.ap_remaining == 1
    assert not state.endgame.is_finished


def test_extinction_interrupts_the_turn_and_finishes_the_campaign(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    state.turn.span_ticks = 3
    simulation = KillingSimulation(registry, kill_tick=0, kill_all=True)
    engine = TurnEngine(
        registry.turn_rules,
        registry.calendar_info.calendar,
        simulation,
        life_stage_policy=registry.dynasty_rules.life_stage,
    )

    report = engine.end_turn(state, RngService(7))

    assert report.campaign_finished
    assert not report.active_character_changed
    assert report.ticks_processed == 1
    assert state.turn.finished
    assert state.endgame.is_finished
    assert state.endgame.is_extinct
    assert state.endgame.finished_tick == Tick(0)
