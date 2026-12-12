"""Canonical player turn lifecycle: begin, advance phase and end."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.application.ports.content import InformationRules, TurnRules
from senator_of_rome.application.resolvers.information import deliver_due
from senator_of_rome.application.simulation import SimulationPort, TickContext
from senator_of_rome.core.events import DomainEvent
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import CampaignCalendar, Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.life_stage import LifeStage, LifeStagePolicy
from senator_of_rome.domain.time.turn import Phase


@dataclass(frozen=True, slots=True)
class EndTurnReport:
    """What one ``end_turn`` call did to the campaign clock."""

    ticks_processed: int
    campaign_finished: bool
    active_character_changed: bool = False


class TurnEngine:
    """Apply the fixed turn rules to ``CampaignState``.

    The engine knows nothing about saves, content files or the UI. It is shared
    by ``CommandBus``, simlab and tests so turn semantics cannot drift.
    """

    __slots__ = ("_calendar", "_information_rules", "_life_stage_policy", "_rules", "_simulation")

    def __init__(
        self,
        rules: TurnRules,
        calendar: CampaignCalendar,
        simulation: SimulationPort,
        information_rules: InformationRules | None = None,
        life_stage_policy: LifeStagePolicy | None = None,
    ) -> None:
        self._rules = rules
        self._calendar = calendar
        self._simulation = simulation
        self._information_rules = information_rules
        self._life_stage_policy = life_stage_policy

    def life_stage(self, state: CampaignState) -> LifeStage:
        """Return the active character's life phase for the current tick."""
        if self._life_stage_policy is None:
            return self._rules.default_life_stage
        year = self._calendar.to_date(state.tick).historical_year
        age = state.dynasty.active_character.age_at(year)
        return self._life_stage_policy.stage_for_age(age)

    def begin_turn(self, state: CampaignState) -> None:
        """Reset phases and action points for the turn starting at ``state.tick``."""
        if state.endgame.is_finished:
            raise ValueError("cannot begin a turn after the campaign has finished")
        if not self._calendar.contains(state.tick):
            raise ValueError(f"cannot begin a turn outside the campaign: tick {state.tick}")

        stage = self.life_stage(state)
        remaining = self._calendar.total_ticks - state.tick
        span = min(self._rules.span_for(stage), remaining)
        if span < 1:
            raise ValueError(f"turn span must be positive, got {span}")

        # TODO(turn): start-of-turn effects, then AP modifiers from health,
        # location and office. The base value comes from balance.yaml.
        action_points = self._rules.ap_for(stage)
        state.turn.phase = Phase.LETTERS
        state.turn.ap_total = action_points
        state.turn.ap_remaining = action_points
        state.turn.span_ticks = span
        state.turn.finished = False
        if self._information_rules is not None:
            deliver_due(
                state,
                actor_id=state.dynasty.active_character_id,
                tick=state.tick,
                rules=self._information_rules,
            )

    def advance_phase(self, state: CampaignState) -> Phase:
        """Move to the next phase and return it."""
        if state.endgame.is_finished:
            raise ValueError("cannot advance phases after the campaign has finished")
        phases = tuple(Phase)
        index = phases.index(state.turn.phase)
        if index + 1 >= len(phases):
            raise ValueError("phase personal is the last phase; end the turn instead")
        state.turn.phase = phases[index + 1]
        return state.turn.phase

    def end_turn(self, state: CampaignState, rng: RngService) -> EndTurnReport:
        """Burn ticks, finish the turn and either continue or finish the campaign."""
        if state.endgame.is_finished:
            raise ValueError("cannot end a turn after the campaign has finished")

        # TODO(turn): apply consequences of skipped phases. They need letters,
        # economy, senate and army content that does not exist yet.
        state.turn.ap_remaining = 0
        # TODO(turn): add skip-personal stress once actions exist. The
        # coefficient is already loaded as TurnRules.skip_personal_stress.

        start_tick = state.tick
        span = min(state.turn.span_ticks, self._calendar.total_ticks - start_tick)
        if span < 1:
            raise ValueError(f"turn span must be positive, got {span}")
        actor_at_start = state.dynasty.active_character_id
        events: list[DomainEvent] = []
        processed = 0

        for offset in range(span):
            tick = Tick(start_tick + offset)
            state.tick = tick
            self._simulation.tick(TickContext(state=state, tick=tick, rng=rng, events=events))
            # TODO(info): route tick events into facts, messages and obligations.
            events.clear()
            processed += 1

            if state.endgame.is_finished:
                state.turn.finished = True
                return EndTurnReport(ticks_processed=processed, campaign_finished=True)

            if state.dynasty.active_character_id != actor_at_start:
                if tick >= self._calendar.last_tick:
                    state.endgame.finish(self._calendar.last_tick)
                    state.turn.finished = True
                    return EndTurnReport(
                        ticks_processed=processed,
                        campaign_finished=True,
                        active_character_changed=True,
                    )
                if self._information_rules is not None:
                    state.information.prune_history(self._information_rules.history_limit)
                state.tick = Tick(tick + 1)
                state.turn.index += 1
                self.begin_turn(state)
                return EndTurnReport(
                    ticks_processed=processed,
                    campaign_finished=False,
                    active_character_changed=True,
                )

        last_processed = start_tick + processed - 1
        if last_processed >= self._calendar.last_tick:
            state.endgame.finish(self._calendar.last_tick)
            state.turn.finished = True
            return EndTurnReport(ticks_processed=processed, campaign_finished=True)

        if self._information_rules is not None:
            state.information.prune_history(self._information_rules.history_limit)
        state.tick = Tick(last_processed + 1)
        state.turn.index += 1
        self.begin_turn(state)
        return EndTurnReport(ticks_processed=processed, campaign_finished=False)
