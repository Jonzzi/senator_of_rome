"""Schema migrations for campaign saves.

Migrations transform the raw JSON state between save-schema versions. They run
before :func:`decode_state`, so the domain codec only ever sees the current
shape and never accumulates legacy branches.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping

from senator_of_rome.core.serialization import state_hash


class MigrationError(ValueError):
    """Raised when a save cannot be migrated to the current schema."""


def _require_mapping(value: object, field: str) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise MigrationError(f"{field}: expected object")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise MigrationError(f"{field}: keys must be strings")
        result[key] = item
    return result


def _migrate_2_to_3(state: dict[str, object]) -> dict[str, object]:
    """Add the information pipeline and deterministic obligation sequences."""
    meta = _require_mapping(state.get("meta"), "state.meta")
    meta["schema_version"] = 3
    state["meta"] = meta

    information = _require_mapping(state.get("information"), "state.information")
    information.setdefault("facts", {})
    information.setdefault("claims", {})
    information.setdefault("beliefs", [])
    information.setdefault("messages", [])
    information.setdefault("secrets", {})
    information.setdefault("investigations", {})
    information.setdefault("sequences", {})
    state["information"] = information

    obligations = _require_mapping(state.get("obligations"), "state.obligations")
    obligations.setdefault("sequences", {})
    state["obligations"] = obligations
    return state


_MIGRATIONS: dict[int, Callable[[dict[str, object]], dict[str, object]]] = {
    2: _migrate_2_to_3,
}


def can_migrate(from_schema: int, to_schema: int) -> bool:
    """Return whether a complete migration path exists."""
    if from_schema < 1 or to_schema < 1:
        return False
    version = from_schema
    while version < to_schema:
        if version not in _MIGRATIONS:
            return False
        version += 1
    return True


def migrate_state(
    state: Mapping[str, object],
    *,
    from_schema: int,
    to_schema: int,
) -> dict[str, object]:
    """Return ``state`` transformed to ``to_schema``.

    The caller must verify the source hash before calling this function; the
    migrated payload intentionally has a different hash because its metadata
    records the new schema version.
    """
    if from_schema == to_schema:
        return _require_mapping(state, "state")
    if from_schema > to_schema:
        raise MigrationError(f"cannot downgrade save schema {from_schema} to {to_schema}")
    migrated = copy.deepcopy(_require_mapping(state, "state"))
    version = from_schema
    while version < to_schema:
        migration = _MIGRATIONS.get(version)
        if migration is None:
            raise MigrationError(f"no migration from save schema {version} to {version + 1}")
        try:
            migrated = migration(migrated)
        except MigrationError:
            raise
        except (TypeError, ValueError) as exc:
            raise MigrationError(f"save schema {version} migration failed: {exc}") from exc
        version += 1
    return migrated


def verify_legacy_hash(
    state: Mapping[str, object],
    expected_hash: str,
    *,
    from_schema: int,
) -> None:
    """Verify a pre-migration payload against its stored hash."""
    try:
        actual = state_hash(state)
    except (TypeError, ValueError) as exc:
        raise MigrationError(f"cannot hash save schema {from_schema} payload: {exc}") from exc
    if actual != expected_hash:
        raise MigrationError(
            f"save schema {from_schema} payload hash mismatch: "
            f"stored {expected_hash}, actual {actual}"
        )


__all__ = [
    "MigrationError",
    "can_migrate",
    "migrate_state",
    "verify_legacy_hash",
]
