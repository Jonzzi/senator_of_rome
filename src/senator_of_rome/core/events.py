"""Base type for domain events.

Domain events describe what happened in the simulation. The information
context later turns them into facts, claims and messages; events themselves
are never shown to the player directly.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import ClassVar

from senator_of_rome.core.time import Tick


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Base class for immutable events emitted by domain contexts.

    Subclasses must override ``event_type`` with a stable snake_case name.
    """

    tick: Tick
    event_type: ClassVar[str] = "domain_event"

    def __post_init__(self) -> None:
        if isinstance(self.tick, bool) or not isinstance(self.tick, int):
            raise TypeError(f"tick must be an int, got {type(self.tick).__name__}")
        if self.tick < 0:
            raise ValueError(f"tick must be non-negative, got {self.tick}")

    def to_dict(self) -> dict[str, object]:
        """Return event fields plus ``event_type`` for journals and tests."""
        data: dict[str, object] = {"event_type": self.event_type}
        for field in fields(self):
            data[field.name] = getattr(self, field.name)
        return data
