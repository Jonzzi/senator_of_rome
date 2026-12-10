"""Turn phases and per-turn state."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int


class Phase(StrEnum):
    """The fixed five-phase order of a player turn."""

    LETTERS = "letters"
    ECONOMY = "economy"
    SENATE = "senate"
    ARMY = "army"
    PERSONAL = "personal"


@dataclass(slots=True)
class TurnState:
    """Mutable state of the current player turn."""

    index: int
    phase: Phase
    ap_total: int
    ap_remaining: int
    span_ticks: int
    finished: bool = False

    def __post_init__(self) -> None:
        index = require_int(self.index, field="turn.index")
        total = require_int(self.ap_total, field="turn.ap_total")
        remaining = require_int(self.ap_remaining, field="turn.ap_remaining")
        span = require_int(self.span_ticks, field="turn.span_ticks")
        if index < 0:
            raise ValueError(f"turn.index must be non-negative, got {index}")
        if total < 1:
            raise ValueError(f"turn.ap_total must be positive, got {total}")
        if not 0 <= remaining <= total:
            raise ValueError(f"turn.ap_remaining must be in 0..{total}, got {remaining}")
        if span < 1:
            raise ValueError(f"turn.span_ticks must be positive, got {span}")
        if not isinstance(self.phase, Phase):
            raise TypeError(f"turn.phase must be a Phase, got {type(self.phase).__name__}")
        if not isinstance(self.finished, bool):
            raise TypeError("turn.finished must be a bool")

    def spend_ap(self, amount: int) -> None:
        """Spend action points, rejecting an unaffordable cost."""
        cost = require_int(amount, field="turn.spend_ap")
        if cost < 0:
            raise ValueError(f"turn.spend_ap must be non-negative, got {cost}")
        if cost > self.ap_remaining:
            raise ValueError(f"not enough action points: need {cost}, have {self.ap_remaining}")
        self.ap_remaining -= cost

    def adjust_ap(self, delta: int) -> None:
        """Shift remaining AP, clamping to the current turn's total."""
        amount = require_int(delta, field="turn.adjust_ap")
        self.ap_remaining = max(0, min(self.ap_total, self.ap_remaining + amount))
