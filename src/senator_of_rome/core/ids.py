"""Typed entity identifiers and references.

Identifiers are stable Latin ``snake_case`` strings. ``NewType`` gives them a
distinct static type without changing their runtime representation, so they
serialize as ordinary strings.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import NewType

from senator_of_rome.core._validation import require_int, require_str

_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
_LOC_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")


def is_valid_id(value: str) -> bool:
    """Return whether ``value`` is a valid stable content identifier."""
    return isinstance(value, str) and _ID_PATTERN.fullmatch(value) is not None


def require_id(value: object, *, field: str = "id") -> str:
    """Validate and return a stable identifier."""
    text = require_str(value, field=field)
    if not is_valid_id(text):
        raise ValueError(f"{field} must be lowercase snake_case ASCII: {text!r}")
    return text


def is_valid_loc_key(value: str) -> bool:
    """Return whether ``value`` is a valid dotted localization key."""
    return isinstance(value, str) and _LOC_KEY_PATTERN.fullmatch(value) is not None


def require_loc_key(value: object, *, field: str = "key") -> str:
    """Validate and return a dotted localization key."""
    text = require_str(value, field=field)
    if not is_valid_loc_key(text):
        raise ValueError(f"{field} must be a dotted lowercase localization key: {text!r}")
    return text


def derive_campaign_id(
    campaign_seed: int,
    scenario_id: str,
    content_version: str,
    variant: str = "",
) -> CampaignId:
    """Derive a stable campaign id from the inputs that define a new run.

    The id is deterministic so replaying the same seed and content produces the
    same campaign identity and state hash. ``variant`` distinguishes starting
    characters without changing the identity of campaigns created without one.
    """
    seed = require_int(campaign_seed, field="campaign_seed")
    if seed < 0:
        raise ValueError(f"campaign_seed must be non-negative, got {seed}")
    scenario = require_id(scenario_id, field="scenario_id")
    version = require_str(content_version, field="content_version")
    suffix = require_str(variant, field="variant", allow_empty=True)
    material = f"{seed}:{scenario}:{version}"
    if suffix:
        material = f"{material}:{suffix}"
    digest = hashlib.blake2b(material.encode(), digest_size=12).hexdigest()
    return CampaignId(f"campaign_{digest}")


CampaignId = NewType("CampaignId", str)
CharacterId = NewType("CharacterId", str)
GensId = NewType("GensId", str)
ProvinceId = NewType("ProvinceId", str)
RegionId = NewType("RegionId", str)
SeaRegionId = NewType("SeaRegionId", str)
PowerId = NewType("PowerId", str)
PeopleId = NewType("PeopleId", str)
ArmyId = NewType("ArmyId", str)
FleetId = NewType("FleetId", str)
LegionId = NewType("LegionId", str)
MessageId = NewType("MessageId", str)
FactId = NewType("FactId", str)
ClaimId = NewType("ClaimId", str)
SecretId = NewType("SecretId", str)
BeliefId = NewType("BeliefId", str)
SeedId = NewType("SeedId", str)
LawId = NewType("LawId", str)
OfficeId = NewType("OfficeId", str)
TraitId = NewType("TraitId", str)
FactionId = NewType("FactionId", str)
ElectionId = NewType("ElectionId", str)
ObligationId = NewType("ObligationId", str)
EventId = NewType("EventId", str)
BattleId = NewType("BattleId", str)
ScenarioId = NewType("ScenarioId", str)


class EntityKind(StrEnum):
    """Kinds of entities that can be referenced by messages and events."""

    CAMPAIGN = "campaign"
    CHARACTER = "character"
    GENS = "gens"
    PROVINCE = "province"
    REGION = "region"
    SEA_REGION = "sea_region"
    POWER = "power"
    PEOPLE = "people"
    ARMY = "army"
    FLEET = "fleet"
    LEGION = "legion"
    MESSAGE = "message"
    FACT = "fact"
    CLAIM = "claim"
    SECRET = "secret"
    BELIEF = "belief"
    SEED = "seed"
    LAW = "law"
    OFFICE = "office"
    TRAIT = "trait"
    FACTION = "faction"
    ELECTION = "election"
    OBLIGATION = "obligation"
    EVENT = "event"
    BATTLE = "battle"
    SCENARIO = "scenario"


@dataclass(frozen=True, slots=True)
class EntityRef:
    """Typed reference to a domain entity."""

    kind: EntityKind
    entity_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.kind, EntityKind):
            raise TypeError(f"kind must be an EntityKind, got {type(self.kind).__name__}")
        object.__setattr__(self, "entity_id", require_id(self.entity_id, field="entity_id"))

    def to_dict(self) -> dict[str, str]:
        """Return a JSON-ready representation."""
        return {"kind": self.kind.value, "id": self.entity_id}

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> EntityRef:
        """Build a reference from its JSON representation."""
        kind = data.get("kind")
        entity_id = data.get("id")
        if not isinstance(kind, str):
            raise TypeError("kind must be a str")
        if not isinstance(entity_id, str):
            raise TypeError("id must be a str")
        return cls(kind=EntityKind(kind), entity_id=entity_id)
