"""Player and NPC knowledge, separated from objective world state."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from senator_of_rome.core.ids import require_id


@dataclass(slots=True)
class KnowledgeState:
    """What one actor believes about province ownership."""

    actor_id: str
    known_provinces: tuple[str, ...]
    perceived_owners: dict[str, str]
    contested: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.actor_id = require_id(self.actor_id, field="knowledge.actor_id")
        known = tuple(sorted(set(self.known_provinces)))
        for province_id in known:
            require_id(province_id, field="knowledge.known_provinces")
        owned: dict[str, str] = {}
        for province_id, controller_id in self.perceived_owners.items():
            province = require_id(province_id, field="knowledge.perceived_owners.key")
            if province not in known:
                raise ValueError(f"perceived owner for unknown province: {province}")
            owned[province] = require_id(
                controller_id,
                field=f"knowledge.perceived_owners[{province}]",
            )
        contested = tuple(sorted(set(self.contested)))
        for province_id in contested:
            require_id(province_id, field="knowledge.contested")
            if province_id not in known:
                raise ValueError(f"contested province is unknown: {province_id}")
        self.known_provinces = known
        self.perceived_owners = owned
        self.contested = contested


@dataclass(slots=True)
class InformationState:
    """Knowledge bases and, later, facts, claims, secrets and messages."""

    knowledge: dict[str, KnowledgeState]

    def __post_init__(self) -> None:
        if not isinstance(self.knowledge, Mapping):
            raise TypeError("information.knowledge must be a mapping")
        knowledge: dict[str, KnowledgeState] = {}
        for actor_id, entry in self.knowledge.items():
            require_id(actor_id, field="information.knowledge.key")
            if not isinstance(entry, KnowledgeState):
                raise TypeError("information.knowledge values must be KnowledgeState")
            if entry.actor_id != actor_id:
                raise ValueError(
                    f"knowledge key {actor_id!r} does not match actor {entry.actor_id!r}"
                )
            knowledge[actor_id] = entry
        if not knowledge:
            raise ValueError("information.knowledge must not be empty")
        self.knowledge = knowledge

    def for_actor(self, actor_id: str) -> KnowledgeState:
        """Return the knowledge of an actor or raise a clear error."""
        try:
            return self.knowledge[actor_id]
        except KeyError as exc:
            raise KeyError(f"unknown actor knowledge: {actor_id}") from exc
