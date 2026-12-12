"""Compressed campaign history.

Chronicle entries are written by later stages; the save format carries the
slice from the start so old saves remain structurally complete.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from senator_of_rome.core._validation import require_int, require_str
from senator_of_rome.core.ids import require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information.values import Scalar, normalize_scalar_mapping


@dataclass(frozen=True, slots=True)
class ChronicleEntry:
    """One short historical record with data for localization placeholders."""

    tick: Tick
    event_type: str
    summary_key: str
    data: dict[str, Scalar] = field(default_factory=dict)

    def __post_init__(self) -> None:
        tick = require_int(self.tick, field="chronicle.tick")
        if tick < 0:
            raise ValueError(f"chronicle.tick must be non-negative, got {tick}")
        object.__setattr__(self, "tick", Tick(tick))
        object.__setattr__(
            self,
            "event_type",
            require_id(self.event_type, field="chronicle.event_type"),
        )
        object.__setattr__(
            self,
            "summary_key",
            require_str(self.summary_key, field="chronicle.summary_key"),
        )
        object.__setattr__(
            self, "data", dict(normalize_scalar_mapping(self.data, field="chronicle.data"))
        )


@dataclass(slots=True)
class ChronicleState:
    """Compressed campaign history, newest last."""

    entries: tuple[ChronicleEntry, ...] = ()

    def __post_init__(self) -> None:
        for entry in self.entries:
            if not isinstance(entry, ChronicleEntry):
                raise TypeError("chronicle.entries must contain ChronicleEntry values")

    def add(self, entry: ChronicleEntry) -> None:
        """Append one historical record."""
        if not isinstance(entry, ChronicleEntry):
            raise TypeError("chronicle.add expects a ChronicleEntry")
        self.entries = (*self.entries, entry)
