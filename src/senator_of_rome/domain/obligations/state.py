"""Scheduled obligations with deadlines.

The first campaign increment keeps the engine empty; the turn-loop increment
will populate this slice. The interface is real so saves already carry it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import require_id
from senator_of_rome.core.time import Tick


class ObligationStatus(StrEnum):
    """Lifecycle of an obligation."""

    OPEN = "open"
    DONE = "done"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class Obligation:
    """One deadline-bearing obligation."""

    id: str
    kind: str
    due_tick: Tick
    status: ObligationStatus = ObligationStatus.OPEN

    def __post_init__(self) -> None:
        self.id = require_id(self.id, field="obligation.id")
        self.kind = require_id(self.kind, field="obligation.kind")
        due = require_int(self.due_tick, field="obligation.due_tick")
        if due < 0:
            raise ValueError(f"obligation.due_tick must be non-negative, got {due}")
        self.due_tick = Tick(due)
        if not isinstance(self.status, ObligationStatus):
            raise TypeError(
                f"obligation.status must be an ObligationStatus, got {type(self.status).__name__}"
            )


@dataclass(slots=True)
class ObligationsState:
    """All obligations known to the simulation."""

    entries: tuple[Obligation, ...] = ()

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for entry in self.entries:
            if not isinstance(entry, Obligation):
                raise TypeError("obligations.entries must contain Obligation values")
            if entry.id in seen:
                raise ValueError(f"duplicate obligation id: {entry.id}")
            seen.add(entry.id)

    def expire_due(self, tick: Tick) -> tuple[Obligation, ...]:
        """Expire open obligations whose due tick has passed.

        An obligation due during ``tick`` is still on time for the whole tick;
        it expires only once the clock moves past ``due_tick``. Returns the
        expired obligations in their original order.
        """
        current = require_int(tick, field="tick")
        if current < 0:
            raise ValueError(f"tick must be non-negative, got {current}")
        expired: list[Obligation] = []
        updated: list[Obligation] = []
        for entry in self.entries:
            if entry.status is ObligationStatus.OPEN and entry.due_tick < current:
                expired_entry = Obligation(
                    id=entry.id,
                    kind=entry.kind,
                    due_tick=entry.due_tick,
                    status=ObligationStatus.EXPIRED,
                )
                updated.append(expired_entry)
                expired.append(expired_entry)
            else:
                updated.append(entry)
        if expired:
            self.entries = tuple(updated)
        return tuple(expired)
