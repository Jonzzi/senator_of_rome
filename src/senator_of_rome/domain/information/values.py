"""Validated scalar payloads and entity references for information objects.

Facts and claims carry small JSON-like maps.  They never contain floats,
nested structures or unordered collections, so canonical hashing stays stable.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from senator_of_rome.core.ids import EntityRef, require_id

Scalar = str | int | bool


def require_scalar(value: object, *, field: str) -> Scalar:
    """Return a scalar payload value, rejecting floats and containers."""
    if isinstance(value, (str, bool, int)):
        return value
    raise TypeError(f"{field} must be str, int or bool, got {type(value).__name__}")


def normalize_scalar_mapping(
    value: Mapping[str, object],
    *,
    field: str,
) -> Mapping[str, Scalar]:
    """Validate and return a sorted, immutable scalar mapping."""
    if not isinstance(value, Mapping):
        raise TypeError(f"{field} must be a mapping, got {type(value).__name__}")
    normalized: dict[str, Scalar] = {}
    for key, item in value.items():
        name = require_id(key, field=f"{field}.key")
        normalized[name] = require_scalar(item, field=f"{field}[{name}]")
    return MappingProxyType({key: normalized[key] for key in sorted(normalized)})


def normalize_entity_refs(
    value: Iterable[EntityRef],
    *,
    field: str,
) -> tuple[EntityRef, ...]:
    """Validate, sort and de-duplicate typed entity references."""
    try:
        refs = tuple(value)
    except TypeError as exc:
        raise TypeError(f"{field} must be iterable") from exc
    for ref in refs:
        if not isinstance(ref, EntityRef):
            raise TypeError(f"{field} must contain EntityRef values")
    return tuple(sorted(set(refs), key=lambda ref: (ref.kind.value, ref.entity_id)))
