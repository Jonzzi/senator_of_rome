"""A character's written will naming an heir."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, require_id
from senator_of_rome.core.time import Tick


@dataclass(frozen=True, slots=True)
class Will:
    """One testament kept by the gens until the testator dies.

    The will may override the default succession law. It never creates a new
    person: the named heir must already be a living member of the same gens.
    """

    id: str
    testator_id: CharacterId
    heir_id: CharacterId
    written_tick: Tick

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="will.id"))
        object.__setattr__(
            self,
            "testator_id",
            CharacterId(require_id(self.testator_id, field="will.testator_id")),
        )
        object.__setattr__(
            self,
            "heir_id",
            CharacterId(require_id(self.heir_id, field="will.heir_id")),
        )
        if self.testator_id == self.heir_id:
            raise ValueError("a character cannot name themselves as heir")
        tick = require_int(self.written_tick, field="will.written_tick")
        if tick < 0:
            raise ValueError("will.written_tick must be non-negative")
        object.__setattr__(self, "written_tick", Tick(tick))
