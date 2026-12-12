"""Player and NPC knowledge, separated from objective world state."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import TypeVar

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information.archive import ArchiveEntry
from senator_of_rome.domain.information.beliefs import Belief
from senator_of_rome.domain.information.claims import Claim
from senator_of_rome.domain.information.facts import Fact
from senator_of_rome.domain.information.investigations import Investigation
from senator_of_rome.domain.information.messages import Message, MessageStatus
from senator_of_rome.domain.information.secrets import Secret

_ID_PREFIXES = frozenset({"fact", "claim", "belief", "msg", "secret", "investigation", "archive"})
_ACTIVE_STATUSES = frozenset({MessageStatus.SCHEDULED, MessageStatus.QUEUED, MessageStatus.READ})
EntityT = TypeVar(
    "EntityT",
    Fact,
    Claim,
    Secret,
    Investigation,
    Belief,
    Message,
    ArchiveEntry,
)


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
    """Knowledge bases plus the full fact/claim/message pipeline."""

    knowledge: dict[str, KnowledgeState]
    facts: dict[str, Fact] = field(default_factory=dict)
    claims: dict[str, Claim] = field(default_factory=dict)
    beliefs: tuple[Belief, ...] = ()
    messages: tuple[Message, ...] = ()
    secrets: dict[str, Secret] = field(default_factory=dict)
    investigations: dict[str, Investigation] = field(default_factory=dict)
    archives: dict[str, ArchiveEntry] = field(default_factory=dict)
    sequences: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.knowledge = self._normalize_knowledge(self.knowledge)
        self.facts = self._normalize_map(self.facts, Fact, "information.facts")
        self.claims = self._normalize_map(self.claims, Claim, "information.claims")
        self.secrets = self._normalize_map(self.secrets, Secret, "information.secrets")
        self.investigations = self._normalize_map(
            self.investigations,
            Investigation,
            "information.investigations",
        )
        self.archives = self._normalize_map(self.archives, ArchiveEntry, "information.archives")
        self.beliefs = self._normalize_tuple(self.beliefs, Belief, "information.beliefs")
        self.messages = self._normalize_tuple(self.messages, Message, "information.messages")
        self.sequences = self._normalize_sequences(self.sequences)
        self._validate_references()

    # -- construction helpers ------------------------------------------------

    @staticmethod
    def _normalize_knowledge(value: Mapping[str, KnowledgeState]) -> dict[str, KnowledgeState]:
        if not isinstance(value, Mapping):
            raise TypeError("information.knowledge must be a mapping")
        knowledge: dict[str, KnowledgeState] = {}
        for actor_id, entry in value.items():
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
        return knowledge

    @staticmethod
    def _normalize_map(
        value: Mapping[str, EntityT],
        expected: type[EntityT],
        field_name: str,
    ) -> dict[str, EntityT]:
        if not isinstance(value, Mapping):
            raise TypeError(f"{field_name} must be a mapping")
        result: dict[str, EntityT] = {}
        for entry_id, entry in value.items():
            require_id(entry_id, field=f"{field_name}.key")
            if not isinstance(entry, expected):
                raise TypeError(f"{field_name} values must be {expected.__name__}")
            if entry.id != entry_id:
                raise ValueError(f"{field_name} key {entry_id!r} does not match entity id")
            result[entry_id] = entry
        return result

    @staticmethod
    def _normalize_tuple(
        value: tuple[EntityT, ...] | list[EntityT],
        expected: type[EntityT],
        field_name: str,
    ) -> tuple[EntityT, ...]:
        try:
            entries = tuple(value)
        except TypeError as exc:
            raise TypeError(f"{field_name} must be an iterable") from exc
        for entry in entries:
            if not isinstance(entry, expected):
                raise TypeError(f"{field_name} values must be {expected.__name__}")
        return entries

    @staticmethod
    def _normalize_sequences(value: Mapping[str, int]) -> dict[str, int]:
        if not isinstance(value, Mapping):
            raise TypeError("information.sequences must be a mapping")
        result: dict[str, int] = {}
        for prefix, counter in value.items():
            name = require_id(prefix, field="information.sequences.key")
            if name not in _ID_PREFIXES:
                raise ValueError(f"unknown information sequence prefix: {name}")
            number = require_int(counter, field=f"information.sequences[{name}]")
            if number < 0:
                raise ValueError(f"information.sequences[{name}] must be non-negative")
            result[name] = number
        return result

    def _validate_references(self) -> None:
        seen_beliefs: set[tuple[str, str]] = set()
        for belief in self.beliefs:
            if belief.claim_id not in self.claims:
                raise ValueError(f"belief references unknown claim {belief.claim_id!r}")
            key = (belief.actor_id, belief.claim_id)
            if key in seen_beliefs:
                raise ValueError(f"duplicate belief for {key!r}")
            seen_beliefs.add(key)
        seen_messages: set[str] = set()
        for message in self.messages:
            if message.id in seen_messages:
                raise ValueError(f"duplicate message id: {message.id}")
            seen_messages.add(message.id)
            for claim_id in message.claim_ids:
                if claim_id not in self.claims:
                    raise ValueError(f"message references unknown claim {claim_id!r}")
        for claim in self.claims.values():
            if claim.fact_id is not None and claim.fact_id not in self.facts:
                raise ValueError(f"claim references unknown fact {claim.fact_id!r}")
        for secret in self.secrets.values():
            for fact_id in secret.fact_ids:
                if fact_id not in self.facts:
                    raise ValueError(f"secret references unknown fact {fact_id!r}")
        for investigation in self.investigations.values():
            if investigation.secret_id not in self.secrets:
                raise ValueError(
                    f"investigation references unknown secret {investigation.secret_id!r}"
                )

    # -- identifiers ---------------------------------------------------------

    def next_id(self, prefix: str) -> str:
        """Return the next deterministic id for an information entity."""
        name = require_id(prefix, field="information.next_id.prefix")
        if name not in _ID_PREFIXES:
            raise ValueError(f"unknown information id prefix: {name}")
        number = self.sequences.get(name, 0) + 1
        self.sequences[name] = number
        return f"{name}_{number:06d}"

    # -- knowledge and beliefs ----------------------------------------------

    def for_actor(self, actor_id: str) -> KnowledgeState:
        """Return the knowledge of an actor or raise a clear error."""
        try:
            return self.knowledge[actor_id]
        except KeyError as exc:
            raise KeyError(f"unknown actor knowledge: {actor_id}") from exc

    def beliefs_for(self, actor_id: str) -> tuple[Belief, ...]:
        """Return one actor's beliefs in deterministic order."""
        return tuple(
            sorted(
                (belief for belief in self.beliefs if belief.actor_id == actor_id),
                key=lambda belief: belief.id,
            )
        )

    def add_fact(self, fact: Fact) -> None:
        if not isinstance(fact, Fact):
            raise TypeError("information.facts values must be Fact")
        if fact.id in self.facts:
            raise ValueError(f"duplicate fact id: {fact.id}")
        self.facts[fact.id] = fact

    def add_claim(self, claim: Claim) -> None:
        if not isinstance(claim, Claim):
            raise TypeError("information.claims values must be Claim")
        if claim.id in self.claims:
            raise ValueError(f"duplicate claim id: {claim.id}")
        if claim.fact_id is not None and claim.fact_id not in self.facts:
            raise ValueError(f"claim references unknown fact {claim.fact_id!r}")
        self.claims[claim.id] = claim

    def add_belief(self, belief: Belief) -> None:
        if not isinstance(belief, Belief):
            raise TypeError("information.beliefs values must be Belief")
        if belief.claim_id not in self.claims:
            raise ValueError(f"belief references unknown claim {belief.claim_id!r}")
        if any(
            entry.actor_id == belief.actor_id and entry.claim_id == belief.claim_id
            for entry in self.beliefs
        ):
            raise ValueError(f"duplicate belief for {(belief.actor_id, belief.claim_id)!r}")
        self.beliefs = (*self.beliefs, belief)

    def add_message(self, message: Message) -> None:
        if not isinstance(message, Message):
            raise TypeError("information.messages values must be Message")
        if any(entry.id == message.id for entry in self.messages):
            raise ValueError(f"duplicate message id: {message.id}")
        for claim_id in message.claim_ids:
            if claim_id not in self.claims:
                raise ValueError(f"message references unknown claim {claim_id!r}")
        self.messages = (*self.messages, message)

    # -- family archive ------------------------------------------------------

    def add_archive(self, entry: ArchiveEntry) -> None:
        """Register one family archive record."""
        if not isinstance(entry, ArchiveEntry):
            raise TypeError("information.archives values must be ArchiveEntry")
        if entry.id in self.archives:
            raise ValueError(f"duplicate archive id: {entry.id}")
        if entry.source_message_id is not None and not any(
            message.id == entry.source_message_id for message in self.messages
        ):
            raise ValueError(
                f"archive entry references unknown message {entry.source_message_id!r}"
            )
        self.archives[entry.id] = entry

    def archive_for_message(self, message_id: str) -> ArchiveEntry | None:
        """Return the archive entry that preserves a message, if any."""
        for entry in self.archives.values():
            if entry.source_message_id == message_id:
                return entry
        return None

    def archives_for(self, gens_id: str) -> tuple[ArchiveEntry, ...]:
        """Return a gens archive in deterministic creation order."""
        return tuple(
            sorted(
                (entry for entry in self.archives.values() if entry.gens_id == gens_id),
                key=lambda entry: (entry.created_tick, entry.id),
            )
        )

    # -- messages ------------------------------------------------------------

    def message(self, message_id: str) -> Message:
        """Return a message by id or raise ``KeyError``."""
        for message in self.messages:
            if message.id == message_id:
                return message
        raise KeyError(f"unknown message: {message_id}")

    def messages_for(self, actor_id: str) -> tuple[Message, ...]:
        """Return every message addressed to an actor, oldest id first."""
        return tuple(
            sorted(
                (message for message in self.messages if message.recipient == actor_id),
                key=lambda message: (message.created_tick, message.id),
            )
        )

    def active_messages(self, actor_id: str) -> tuple[Message, ...]:
        """Return queued and read messages addressed to an actor."""
        return tuple(
            message
            for message in self.messages_for(actor_id)
            if message.status in (MessageStatus.QUEUED, MessageStatus.READ)
        )

    def unread_count(self, actor_id: str) -> int:
        """Return the number of queued, not yet read messages."""
        return sum(
            1
            for message in self.messages
            if message.recipient == actor_id and message.status is MessageStatus.QUEUED
        )

    def deliver(self, message_id: str, tick: Tick) -> Message:
        """Move a scheduled message to the queue."""
        message = self.message(message_id)
        if message.status is not MessageStatus.SCHEDULED:
            raise ValueError(f"message {message_id} is not scheduled")
        updated = replace(message, status=MessageStatus.QUEUED, delivered_tick=tick)
        self._replace_message(updated)
        return updated

    def mark_read(self, message_id: str, tick: Tick) -> Message:
        """Mark a queued message as read; reading twice is a no-op."""
        message = self.message(message_id)
        if message.status is MessageStatus.READ:
            return message
        if message.status is not MessageStatus.QUEUED:
            raise ValueError(f"message {message_id} cannot be read from {message.status.value}")
        updated = replace(
            message,
            status=MessageStatus.READ,
            read_tick=tick,
        )
        self._replace_message(updated)
        return updated

    def mark_answered(self, message_id: str, tick: Tick) -> Message:
        """Mark a queued or read message as answered."""
        message = self.message(message_id)
        if message.status is MessageStatus.ANSWERED:
            raise ValueError(f"message {message_id} is already answered")
        if message.status not in (MessageStatus.QUEUED, MessageStatus.READ):
            raise ValueError(f"message {message_id} cannot be answered from {message.status.value}")
        updated = replace(
            message,
            status=MessageStatus.ANSWERED,
            read_tick=message.read_tick if message.read_tick is not None else tick,
            answered_tick=tick,
        )
        self._replace_message(updated)
        return updated

    def mark_lost(self, message_id: str) -> Message:
        """Mark a scheduled message as lost before delivery."""
        message = self.message(message_id)
        if message.status is not MessageStatus.SCHEDULED:
            raise ValueError(f"message {message_id} is not scheduled")
        updated = replace(message, status=MessageStatus.LOST)
        self._replace_message(updated)
        return updated

    def _replace_message(self, updated: Message) -> None:
        self.messages = tuple(
            updated if message.id == updated.id else message for message in self.messages
        )

    def prune_history(self, limit: int) -> int:
        """Drop the oldest answered/lost messages above ``limit``.

        Scheduled, queued and read messages are never removed. Messages kept in
        the family archive are protected as well. Returns the number of removed
        messages.
        """
        maximum = require_int(limit, field="information.history_limit")
        if maximum < 0:
            raise ValueError("information.history_limit must be non-negative")
        archived = {
            entry.source_message_id
            for entry in self.archives.values()
            if entry.source_message_id is not None
        }
        active = [
            message
            for message in self.messages
            if message.status in _ACTIVE_STATUSES or message.id in archived
        ]
        history = [
            message
            for message in self.messages
            if message.status not in _ACTIVE_STATUSES and message.id not in archived
        ]
        allowed = max(0, maximum - len(active))
        if len(history) <= allowed:
            return 0
        keep = {
            message.id
            for message in sorted(history, key=lambda item: (item.created_tick, item.id))[
                len(history) - allowed :
            ]
        }
        before = len(self.messages)
        protected = _ACTIVE_STATUSES
        self.messages = tuple(
            message
            for message in self.messages
            if message.status in protected or message.id in archived or message.id in keep
        )
        return before - len(self.messages)
