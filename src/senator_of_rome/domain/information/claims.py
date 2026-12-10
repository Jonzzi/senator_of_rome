"""Claims are what messages assert, possibly inaccurately.

A claim may point at a fact, but its payload can differ from the fact's.  This
is the seam that makes rumors, lies and partial reports possible without ever
rewriting objective truth.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int, require_str
from senator_of_rome.core.ids import ClaimId, EntityRef, FactId, require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information.facts import Secrecy
from senator_of_rome.domain.information.values import (
    Scalar,
    normalize_entity_refs,
    normalize_scalar_mapping,
)


class ClaimTruth(StrEnum):
    """Objective accuracy of a claim; never shown to the player directly."""

    TRUE = "true"
    FALSE = "false"
    PARTIAL = "partial"
    UNKNOWN = "unknown"


class ClaimDisplay(StrEnum):
    """How numeric claim data is rendered in a message."""

    EXACT = "exact"
    VERBAL = "verbal"
    HIDDEN = "hidden"


@dataclass(frozen=True, slots=True)
class Claim:
    """One statement carried by messages."""

    id: ClaimId
    fact_id: FactId | None
    statement_key: str
    subjects: tuple[EntityRef, ...]
    data: Mapping[str, Scalar]
    truth: ClaimTruth = ClaimTruth.UNKNOWN
    secrecy: Secrecy = Secrecy.RESTRICTED
    display: ClaimDisplay = ClaimDisplay.VERBAL
    created_tick: Tick = Tick(0)

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", ClaimId(require_id(self.id, field="claim.id")))
        if self.fact_id is not None:
            object.__setattr__(
                self,
                "fact_id",
                FactId(require_id(self.fact_id, field="claim.fact_id")),
            )
        object.__setattr__(
            self,
            "statement_key",
            require_str(self.statement_key, field="claim.statement_key"),
        )
        object.__setattr__(
            self,
            "subjects",
            normalize_entity_refs(self.subjects, field="claim.subjects"),
        )
        object.__setattr__(self, "data", normalize_scalar_mapping(self.data, field="claim.data"))
        if not isinstance(self.truth, ClaimTruth):
            raise TypeError(f"claim.truth must be a ClaimTruth, got {type(self.truth).__name__}")
        if not isinstance(self.secrecy, Secrecy):
            raise TypeError(f"claim.secrecy must be a Secrecy, got {type(self.secrecy).__name__}")
        if not isinstance(self.display, ClaimDisplay):
            raise TypeError(
                f"claim.display must be a ClaimDisplay, got {type(self.display).__name__}"
            )
        tick = require_int(self.created_tick, field="claim.created_tick")
        if tick < 0:
            raise ValueError(f"claim.created_tick must be non-negative, got {tick}")
        object.__setattr__(self, "created_tick", Tick(tick))
