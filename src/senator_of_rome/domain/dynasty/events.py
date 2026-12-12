"""Domain events emitted by the dynasty lifecycle."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core.events import DomainEvent


@dataclass(frozen=True, slots=True)
class CharacterDied(DomainEvent):
    """A living character has died."""

    character_id: str
    gens_id: str
    age: int
    was_active: bool
    event_type = "character_died"


@dataclass(frozen=True, slots=True)
class SuccessionResolved(DomainEvent):
    """A dead active character's heir took over the campaign."""

    gens_id: str
    deceased_id: str
    heir_id: str
    via_will: bool
    event_type = "succession_resolved"


@dataclass(frozen=True, slots=True)
class GensExtinct(DomainEvent):
    """The active gens has no eligible heir left."""

    gens_id: str
    last_character_id: str
    event_type = "gens_extinct"


@dataclass(frozen=True, slots=True)
class RivalryFormed(DomainEvent):
    """A bypassed relative now actively resents the new heir."""

    rivalry_id: str
    character_id: str
    against_id: str
    reason_key: str
    event_type = "rivalry_formed"
