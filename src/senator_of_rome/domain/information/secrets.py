"""Secrets are layered truths discovered through investigations.

Only the storage shape is defined in this increment; the investigation engine
arrives with the seeds stage.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core.ids import FactId, SecretId, require_id


class SecretLayer(StrEnum):
    """Investigation layers from rumor to evidence."""

    RUMOR = "rumor"
    FRAGMENT = "fragment"
    NAMES = "names"
    MOTIVE = "motive"
    EVIDENCE = "evidence"


@dataclass(frozen=True, slots=True)
class Secret:
    """A hidden fact cluster with actors that already know it."""

    id: SecretId
    fact_ids: tuple[FactId, ...]
    layer: SecretLayer = SecretLayer.RUMOR
    known_by: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", SecretId(require_id(self.id, field="secret.id")))
        facts = tuple(require_id(fact_id, field="secret.fact_ids") for fact_id in self.fact_ids)
        if len(set(facts)) != len(facts):
            raise ValueError("secret.fact_ids must be unique")
        object.__setattr__(self, "fact_ids", tuple(sorted(facts)))
        if not isinstance(self.layer, SecretLayer):
            raise TypeError(f"secret.layer must be a SecretLayer, got {type(self.layer).__name__}")
        known = tuple(require_id(actor_id, field="secret.known_by") for actor_id in self.known_by)
        if len(set(known)) != len(known):
            raise ValueError("secret.known_by must be unique")
        object.__setattr__(self, "known_by", tuple(sorted(known)))
