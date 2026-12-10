"""What one actor believes after learning a claim."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import BeliefId, ClaimId, MessageId, require_id
from senator_of_rome.core.time import Tick


class Confidence(StrEnum):
    """Reliability of a belief as perceived by its holder."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class Belief:
    """A claim held by an actor, optionally linked to its source message."""

    id: BeliefId
    actor_id: str
    claim_id: ClaimId
    confidence: Confidence
    learned_tick: Tick
    source_message_id: MessageId | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", BeliefId(require_id(self.id, field="belief.id")))
        object.__setattr__(
            self,
            "actor_id",
            require_id(self.actor_id, field="belief.actor_id"),
        )
        object.__setattr__(
            self,
            "claim_id",
            ClaimId(require_id(self.claim_id, field="belief.claim_id")),
        )
        if not isinstance(self.confidence, Confidence):
            raise TypeError(
                f"belief.confidence must be a Confidence, got {type(self.confidence).__name__}"
            )
        tick = require_int(self.learned_tick, field="belief.learned_tick")
        if tick < 0:
            raise ValueError(f"belief.learned_tick must be non-negative, got {tick}")
        object.__setattr__(self, "learned_tick", Tick(tick))
        if self.source_message_id is not None:
            object.__setattr__(
                self,
                "source_message_id",
                MessageId(require_id(self.source_message_id, field="belief.source_message_id")),
            )
