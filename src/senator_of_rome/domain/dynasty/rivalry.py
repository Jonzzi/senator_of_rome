"""Family resentment left by a disputed succession."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, require_id
from senator_of_rome.core.time import Tick


@dataclass(frozen=True, slots=True)
class Rivalry:
    """A living relative who believes the inheritance was unjust.

    ``resentment`` is an objective hidden value. The UI only sees the localized
    ``reason_key`` and the fact that a rivalry exists.
    """

    id: str
    character_id: CharacterId
    against_id: CharacterId
    reason_key: str
    created_tick: Tick
    resentment: int
    active: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="rivalry.id"))
        object.__setattr__(
            self,
            "character_id",
            CharacterId(require_id(self.character_id, field="rivalry.character_id")),
        )
        object.__setattr__(
            self,
            "against_id",
            CharacterId(require_id(self.against_id, field="rivalry.against_id")),
        )
        if self.character_id == self.against_id:
            raise ValueError("a character cannot be their own rival")
        if not isinstance(self.reason_key, str) or not self.reason_key:
            raise TypeError("rivalry.reason_key must be a non-empty string")
        tick = require_int(self.created_tick, field="rivalry.created_tick")
        if tick < 0:
            raise ValueError("rivalry.created_tick must be non-negative")
        resentment = require_int(self.resentment, field="rivalry.resentment")
        if not 0 <= resentment <= 100:
            raise ValueError(f"rivalry.resentment must be in 0..100, got {resentment}")
        if not isinstance(self.active, bool):
            raise TypeError("rivalry.active must be a bool")
        object.__setattr__(self, "created_tick", Tick(tick))
