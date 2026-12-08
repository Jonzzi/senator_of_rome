"""Bounded command journal stored next to campaign state in a save."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from senator_of_rome.core._validation import require_int, require_str
from senator_of_rome.core.ids import require_id
from senator_of_rome.core.serialization import canonical_json
from senator_of_rome.core.time import Tick

JOURNAL_TAIL_LIMIT = 500

_HASH_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class JournalEntry:
    """One accepted command and the state hashes around it."""

    sequence: int
    turn: int
    tick: Tick
    command_type: str
    payload: Mapping[str, object] = field(default_factory=dict)
    actor_id: str = "player"
    state_hash_before: str = ""
    state_hash_after: str = ""

    def __post_init__(self) -> None:
        sequence = require_int(self.sequence, field="journal.sequence")
        turn = require_int(self.turn, field="journal.turn")
        tick = require_int(self.tick, field="journal.tick")
        if sequence < 1:
            raise ValueError(f"journal.sequence must be positive, got {sequence}")
        if turn < 0:
            raise ValueError(f"journal.turn must be non-negative, got {turn}")
        if tick < 0:
            raise ValueError(f"journal.tick must be non-negative, got {tick}")
        object.__setattr__(self, "sequence", sequence)
        object.__setattr__(self, "turn", turn)
        object.__setattr__(self, "tick", Tick(tick))
        object.__setattr__(
            self,
            "command_type",
            require_id(self.command_type, field="journal.command_type"),
        )
        object.__setattr__(
            self,
            "actor_id",
            require_id(self.actor_id, field="journal.actor_id"),
        )
        for name in ("state_hash_before", "state_hash_after"):
            value = require_str(getattr(self, name), field=f"journal.{name}")
            if _HASH_PATTERN.fullmatch(value) is None:
                raise ValueError(f"journal.{name} must be a sha256 hash")
        if not isinstance(self.payload, Mapping):
            raise TypeError("journal.payload must be a mapping")
        payload = dict(self.payload)
        try:
            canonical_json(payload)
        except (TypeError, ValueError) as exc:
            raise ValueError("journal.payload must be JSON-safe") from exc
        object.__setattr__(self, "payload", MappingProxyType(payload))

    def to_dict(self) -> dict[str, object]:
        """Return the JSON-ready representation stored in a save envelope."""
        return {
            "sequence": self.sequence,
            "turn": self.turn,
            "tick": self.tick,
            "command_type": self.command_type,
            "payload": dict(self.payload),
            "actor_id": self.actor_id,
            "state_hash_before": self.state_hash_before,
            "state_hash_after": self.state_hash_after,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, object], *, field: str = "journal") -> JournalEntry:
        """Rebuild an entry from a save envelope record."""
        return cls(
            sequence=_int(data, "sequence", field),
            turn=_int(data, "turn", field),
            tick=Tick(_int(data, "tick", field)),
            command_type=_str(data, "command_type", field),
            payload=_mapping(data, "payload", field),
            actor_id=_str(data, "actor_id", field),
            state_hash_before=_str(data, "state_hash_before", field),
            state_hash_after=_str(data, "state_hash_after", field),
        )


def _required(data: Mapping[str, object], key: str, field: str) -> object:
    try:
        return data[key]
    except KeyError as exc:
        raise ValueError(f"{field}.{key}: missing") from exc


def _int(data: Mapping[str, object], key: str, field: str) -> int:
    value = _required(data, key, field)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field}.{key}: expected integer")
    return value


def _str(data: Mapping[str, object], key: str, field: str) -> str:
    value = _required(data, key, field)
    if not isinstance(value, str):
        raise ValueError(f"{field}.{key}: expected string")
    return value


def _mapping(data: Mapping[str, object], key: str, field: str) -> Mapping[str, object]:
    value = _required(data, key, field)
    if not isinstance(value, Mapping):
        raise ValueError(f"{field}.{key}: expected object")
    result: dict[str, object] = {}
    for item_key, item_value in value.items():
        if not isinstance(item_key, str):
            raise ValueError(f"{field}.{key}: keys must be strings")
        result[item_key] = item_value
    return result
