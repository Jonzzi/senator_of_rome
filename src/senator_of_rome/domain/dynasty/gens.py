"""A Roman gens, its social class, reputation and inter-family relations."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import GensId, require_id


class SocialClass(StrEnum):
    """Legal estate of a gens."""

    PATRICIAN = "patrician"
    PLEBEIAN = "plebeian"


@dataclass(frozen=True, slots=True)
class Reputation:
    """Hidden gens reputation by audience, on a -100..+100 scale."""

    plebs: int = 0
    senate: int = 0
    army: int = 0
    priests: int = 0

    def __post_init__(self) -> None:
        for name in ("plebs", "senate", "army", "priests"):
            value = require_int(getattr(self, name), field=f"reputation.{name}")
            if not -100 <= value <= 100:
                raise ValueError(f"reputation.{name} must be in -100..100, got {value}")


@dataclass(frozen=True, slots=True)
class Gens:
    """A family whose members share a name and inheritance rules.

    ``succession_law`` is a content law ID. The dynasty domain only understands
    the rules implemented for that law; unknown laws are rejected by content
    validation rather than silently falling back.
    """

    id: GensId
    succession_law: str
    social_class: SocialClass = SocialClass.PLEBEIAN
    reputation: Reputation = Reputation()
    relations: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", GensId(require_id(self.id, field="gens.id")))
        object.__setattr__(
            self,
            "succession_law",
            require_id(self.succession_law, field="gens.succession_law"),
        )
        if not isinstance(self.social_class, SocialClass):
            raise TypeError("gens.social_class must be a SocialClass")
        if not isinstance(self.reputation, Reputation):
            raise TypeError("gens.reputation must be a Reputation")
        relations: dict[str, int] = {}
        for other_id, value in self.relations.items():
            other = require_id(other_id, field="gens.relations.key")
            if other == self.id:
                raise ValueError("a gens cannot have a relation with itself")
            amount = require_int(value, field=f"gens.relations[{other}]")
            if not -100 <= amount <= 100:
                raise ValueError(f"gens.relations[{other}] must be in -100..100, got {amount}")
            relations[other] = amount
        object.__setattr__(self, "relations", MappingProxyType(dict(sorted(relations.items()))))
