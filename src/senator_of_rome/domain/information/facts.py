"""Objective facts recorded by the simulation.

A fact is the truth layer of the information model.  It is never serialized
into a player view; messages reference claims that may or may not describe a
fact accurately.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import EntityRef, FactId, require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information.values import (
    Scalar,
    normalize_entity_refs,
    normalize_scalar_mapping,
)


class Secrecy(StrEnum):
    """How widely a fact or claim may circulate."""

    PUBLIC = "public"
    RESTRICTED = "restricted"
    SECRET = "secret"


@dataclass(frozen=True, slots=True)
class Fact:
    """One objective event or situation with a structured payload."""

    id: FactId
    tick: Tick
    kind: str
    subjects: tuple[EntityRef, ...]
    data: Mapping[str, Scalar]
    secrecy: Secrecy = Secrecy.RESTRICTED

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", FactId(require_id(self.id, field="fact.id")))
        tick = require_int(self.tick, field="fact.tick")
        if tick < 0:
            raise ValueError(f"fact.tick must be non-negative, got {tick}")
        object.__setattr__(self, "tick", Tick(tick))
        object.__setattr__(self, "kind", require_id(self.kind, field="fact.kind"))
        object.__setattr__(
            self,
            "subjects",
            normalize_entity_refs(self.subjects, field="fact.subjects"),
        )
        object.__setattr__(self, "data", normalize_scalar_mapping(self.data, field="fact.data"))
        if not isinstance(self.secrecy, Secrecy):
            raise TypeError(f"fact.secrecy must be a Secrecy, got {type(self.secrecy).__name__}")
