"""Marriage records shared by the dynasty simulation and the family view."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, require_id
from senator_of_rome.core.time import Tick


class MarriageStatus(StrEnum):
    """Lifecycle state of a marriage."""

    ACTIVE = "active"
    WIDOWED = "widowed"


@dataclass(frozen=True, slots=True)
class Marriage:
    """One monogamous marriage between two characters.

    The record is kept after the marriage ends so the family archive can show
    its history. ``spouse_id`` on the characters always points at the current
    active partner and is cleared when the marriage is widowed.
    """

    id: str
    husband_id: CharacterId
    wife_id: CharacterId
    start_tick: Tick
    end_tick: Tick | None = None
    status: MarriageStatus = MarriageStatus.ACTIVE

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="marriage.id"))
        object.__setattr__(
            self,
            "husband_id",
            CharacterId(require_id(self.husband_id, field="marriage.husband_id")),
        )
        object.__setattr__(
            self,
            "wife_id",
            CharacterId(require_id(self.wife_id, field="marriage.wife_id")),
        )
        start = Tick(require_int(self.start_tick, field="marriage.start_tick"))
        if start < 0:
            raise ValueError("marriage.start_tick must be non-negative")
        object.__setattr__(self, "start_tick", start)
        if not isinstance(self.status, MarriageStatus):
            raise TypeError("marriage.status must be a MarriageStatus")
        if self.husband_id == self.wife_id:
            raise ValueError("a character cannot marry themselves")
        if self.end_tick is not None:
            end = Tick(require_int(self.end_tick, field="marriage.end_tick"))
            if end < start:
                raise ValueError("marriage.end_tick must not precede start_tick")
            object.__setattr__(self, "end_tick", end)
        if self.status is MarriageStatus.ACTIVE and self.end_tick is not None:
            raise ValueError("an active marriage cannot have an end tick")
        if self.status is MarriageStatus.WIDOWED and self.end_tick is None:
            raise ValueError("a widowed marriage requires an end tick")

    @property
    def is_active(self) -> bool:
        """Return whether the marriage is still in force."""
        return self.status is MarriageStatus.ACTIVE
