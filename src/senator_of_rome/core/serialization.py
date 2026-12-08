"""Canonical JSON and state hashing.

Save-state hashing must be stable across processes, machines and dictionary
insertion order. Floats and unordered collections are rejected because they
make the hash unstable; game state stores integers and sorted sequences.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from decimal import Decimal
from enum import Enum

STATE_HASH_PREFIX = "sha256:"


class CanonicalJsonError(TypeError):
    """Raised when a value cannot be represented as canonical game state."""


def _normalize(value: object) -> object:
    if isinstance(value, Enum):
        return _normalize(value.value)
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        raise CanonicalJsonError(
            "floating-point values are forbidden in canonical game state; use integers"
        )
    if isinstance(value, Decimal):
        raise CanonicalJsonError(
            "Decimal values are forbidden in canonical game state; store scaled integers"
        )
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: _normalize(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        normalized: dict[str, object] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalJsonError(f"mapping keys must be strings, got {type(key).__name__}")
            normalized[key] = _normalize(item)
        return normalized
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if isinstance(value, (set, frozenset)):
        raise CanonicalJsonError(
            "unordered collections are forbidden in canonical game state; sort them first"
        )
    raise CanonicalJsonError(f"unsupported canonical value: {type(value).__name__}")


def to_jsonable(value: object) -> object:
    """Convert core value objects, dataclasses, enums and tuples to JSON-ready data.

    This is the same normalization used for state hashing, so persistence and
    ``state_hash`` always see the same bytes for the same state.
    """
    return _normalize(value)


def canonical_json(value: object) -> str:
    """Serialize ``value`` to compact, key-sorted, UTF-8-preserving JSON."""
    return json.dumps(
        to_jsonable(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def canonical_json_bytes(value: object) -> bytes:
    """Return :func:`canonical_json` encoded as UTF-8."""
    return canonical_json(value).encode("utf-8")


def state_digest(state: object) -> str:
    """Return the hexadecimal SHA-256 digest of canonical state."""
    return hashlib.sha256(canonical_json_bytes(state)).hexdigest()


def state_hash(state: object) -> str:
    """Return the save-state hash in ``sha256:<hex>`` form."""
    return f"{STATE_HASH_PREFIX}{state_digest(state)}"
