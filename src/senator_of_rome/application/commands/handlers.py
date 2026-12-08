"""Handlers for the system commands."""

from __future__ import annotations

from typing import Protocol

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.outcome import CommandOutcome
from senator_of_rome.application.commands.system import AdvancePhase, EndTurn
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.rng import RngService
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.time.turn import Phase

_CAMPAIGN_FINISHED = ErrorInfo(
    code="campaign_finished",
    localization_key="command.error.campaign_finished",
)
_PERSONAL_PHASE_LAST = ErrorInfo(
    code="personal_phase_last",
    localization_key="command.error.personal_phase_last",
)


class CommandHandler(Protocol):
    """One handler per concrete command type."""

    command_type: type[Command]

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome: ...


class AdvancePhaseHandler:
    """Move to the next phase; free but never backwards."""

    command_type: type[Command] = AdvancePhase

    __slots__ = ("_engine",)

    def __init__(self, engine: TurnEngine) -> None:
        self._engine = engine

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, AdvancePhase):
            raise TypeError("AdvancePhaseHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        if state.turn.phase is Phase.PERSONAL:
            return CommandOutcome.reject(_PERSONAL_PHASE_LAST)
        self._engine.advance_phase(state)
        return CommandOutcome.ok()


class EndTurnHandler:
    """Burn the current turn's ticks and request an autosave."""

    command_type: type[Command] = EndTurn

    __slots__ = ("_engine", "_rng")

    def __init__(self, engine: TurnEngine, rng: RngService) -> None:
        self._engine = engine
        self._rng = rng

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, EndTurn):
            raise TypeError("EndTurnHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        self._engine.end_turn(state, self._rng)
        return CommandOutcome.ok(autosave=True)
