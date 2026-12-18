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


_MIGRATED_CHARACTER_ID = "migrated_player"
_MIGRATED_GENS_ID = "migrated_gens"
_MIGRATED_SUCCESSION_LAW = "agnatic_primogeniture"
# TODO(migration): the legacy technical player had no age or birth date. The
# placeholder makes the migrated character an adult at the 300 BC campaign
# start; a future migration with real content should replace it.
_MIGRATED_BIRTH_YEAR = -340


def _rename_actor(value: object, old_actor: str, new_actor: str) -> None:
    """Rewrite actor references in one information sub-tree in place."""
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                (key == "actor_id" and item == old_actor)
                or (key == "recipient" and item == old_actor)
                or (key == "entity_id" and item == old_actor and value.get("kind") == "character")
            ):
                value[key] = new_actor
            elif key == "known_by" and isinstance(item, list):
                value[key] = [new_actor if entry == old_actor else entry for entry in item]
            elif key == "sender" and isinstance(item, dict):
                _rename_actor(item, old_actor, new_actor)
            else:
                _rename_actor(item, old_actor, new_actor)
    elif isinstance(value, list):
        for item in value:
            _rename_actor(item, old_actor, new_actor)


def _migrate_3_to_4(state: dict[str, object]) -> dict[str, object]:
    """Replace the technical player actor with a real gens and character.

    The information pipeline keeps every existing fact, claim and message, but
    references to the old ``player`` actor are rewritten to the migrated
    character. Archives are introduced empty: no old record was archived.
    """
    meta = _require_mapping(state.get("meta"), "state.meta")
    meta["schema_version"] = 4
    state["meta"] = meta

    dynasty = _require_mapping(state.get("dynasty"), "state.dynasty")
    player = _require_mapping(dynasty.get("player"), "state.dynasty.player")
    old_actor = player.get("actor_id", "player")
    if not isinstance(old_actor, str):
        raise MigrationError("state.dynasty.player.actor_id: expected string")
    new_actor = _MIGRATED_CHARACTER_ID
    state["dynasty"] = {
        "active_character_id": new_actor,
        "gens": {
            _MIGRATED_GENS_ID: {
                "id": _MIGRATED_GENS_ID,
                "succession_law": _MIGRATED_SUCCESSION_LAW,
            }
        },
        "characters": {
            new_actor: {
                "id": new_actor,
                "gens_id": _MIGRATED_GENS_ID,
                "birth": {"year": _MIGRATED_BIRTH_YEAR, "month": 1, "half": 0},
                "sex": "male",
                "father_id": None,
                "mother_id": None,
                "legitimate": True,
                "traits": [],
                "personality": {"ambition": 50, "loyalty": 50, "bond": 50},
                "alive": True,
                "death_tick": None,
            }
        },
        "wills": {},
        "rivalries": {},
    }

    information = _require_mapping(state.get("information"), "state.information")
    knowledge = _require_mapping(information.get("knowledge"), "state.information.knowledge")
    renamed_knowledge: dict[str, object] = {}
    for actor_id, entry in knowledge.items():
        key = new_actor if actor_id == old_actor else actor_id
        _rename_actor(entry, old_actor, new_actor)
        renamed_knowledge[key] = entry
    information["knowledge"] = renamed_knowledge
    for field in ("beliefs", "messages", "claims", "facts", "secrets", "investigations"):
        _rename_actor(information.get(field), old_actor, new_actor)
    information.setdefault("archives", {})
    state["information"] = information

    chronicle = _require_mapping(state.get("chronicle"), "state.chronicle")
    entries = chronicle.get("entries", [])
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict):
                entry.setdefault("data", {})
    state["chronicle"] = chronicle

    endgame = _require_mapping(state.get("endgame"), "state.endgame")
    endgame.setdefault("reason", None)
    if endgame.get("status") == "finished" and endgame.get("reason") is None:
        endgame["reason"] = "campaign_end"
    state["endgame"] = endgame
    return state


def _migrate_4_to_5(state: dict[str, object]) -> dict[str, object]:
    """Add gens metadata and character attributes introduced by ADR-0020.

    Migration never guesses started values. A legacy gens becomes plebeian with
    neutral reputation and no relations; a legacy character gets neutral
    attributes, no status, no offices, no epithets and no spouse.
    """
    meta = _require_mapping(state.get("meta"), "state.meta")
    meta["schema_version"] = 5
    state["meta"] = meta

    dynasty = _require_mapping(state.get("dynasty"), "state.dynasty")
    gens = _require_mapping(dynasty.get("gens"), "state.dynasty.gens")
    for gens_id, entry in gens.items():
        item = _require_mapping(entry, f"state.dynasty.gens.{gens_id}")
        item.setdefault("social_class", "plebeian")
        item.setdefault(
            "reputation",
            {"plebs": 0, "senate": 0, "army": 0, "priests": 0},
        )
        item.setdefault("relations", {})
        gens[gens_id] = item
    dynasty["gens"] = gens

    characters = _require_mapping(dynasty.get("characters"), "state.dynasty.characters")
    for character_id, entry in characters.items():
        item = _require_mapping(entry, f"state.dynasty.characters.{character_id}")
        item.setdefault(
            "attributes",
            {
                "virtus": 3,
                "prudentia": 3,
                "gratia": 3,
                "astutia": 3,
                "fama": 50,
                "pietas": 50,
            },
        )
        item.setdefault("status", None)
        item.setdefault("head_of_gens", False)
        item.setdefault("office", None)
        item.setdefault("former_offices", [])
        item.setdefault("epithets", [])
        item.setdefault("natal_gens_id", None)
        item.setdefault("spouse_id", None)
        characters[character_id] = item
    dynasty["characters"] = characters
    state["dynasty"] = dynasty
    return state


def _migrate_5_to_6(state: dict[str, object]) -> dict[str, object]:
    """Add marriage records, sequences and procedural name keys.

    Existing mutual ``spouse_id`` links become marriage records with stable
    ``marriage_N`` ids. Pairs with a dead spouse become widowed marriages and
    have their ``spouse_id`` cleared; a living widow keeps a ``widow`` status.
    """
    meta = _require_mapping(state.get("meta"), "state.meta")
    meta["schema_version"] = 6
    created_tick_raw = meta.get("created_tick", 0)
    if isinstance(created_tick_raw, bool) or not isinstance(created_tick_raw, int):
        raise MigrationError("state.meta.created_tick: expected integer")
    created_tick = created_tick_raw
    state["meta"] = meta

    dynasty = _require_mapping(state.get("dynasty"), "state.dynasty")
    characters = _require_mapping(dynasty.get("characters"), "state.dynasty.characters")
    for character_id, entry in characters.items():
        item = _require_mapping(entry, f"state.dynasty.characters.{character_id}")
        item.setdefault("spouse_id", None)
        item.setdefault("name_key", None)
        characters[character_id] = item

    seen: set[str] = set()
    pairs: list[tuple[str, str]] = []
    for character_id in sorted(characters):
        character = _require_mapping(
            characters[character_id],
            f"state.dynasty.characters.{character_id}",
        )
        spouse_id = character.get("spouse_id")
        if spouse_id is None or character_id in seen:
            continue
        if not isinstance(spouse_id, str):
            raise MigrationError(
                f"state.dynasty.characters.{character_id}.spouse_id: expected string or null"
            )
        spouse_raw = characters.get(spouse_id)
        if spouse_raw is None:
            raise MigrationError(
                f"state.dynasty.characters.{character_id}.spouse_id: unknown character"
            )
        spouse = _require_mapping(
            spouse_raw,
            f"state.dynasty.characters.{spouse_id}",
        )
        if spouse.get("spouse_id") != character_id:
            raise MigrationError(
                f"spouse link between {character_id!r} and {spouse_id!r} is not mutual"
            )
        sex = character.get("sex")
        spouse_sex = spouse.get("sex")
        if sex == spouse_sex or {sex, spouse_sex} != {"male", "female"}:
            raise MigrationError(f"spouses {character_id!r} and {spouse_id!r} must be opposite sex")
        husband_id, wife_id = (
            (character_id, spouse_id) if sex == "male" else (spouse_id, character_id)
        )
        seen.add(husband_id)
        seen.add(wife_id)
        pairs.append((husband_id, wife_id))

    marriages: dict[str, object] = {}
    for index, (husband_id, wife_id) in enumerate(pairs, start=1):
        marriage_id = f"marriage_{index}"
        husband = _require_mapping(
            characters[husband_id],
            f"state.dynasty.characters.{husband_id}",
        )
        wife = _require_mapping(
            characters[wife_id],
            f"state.dynasty.characters.{wife_id}",
        )
        both_alive = husband.get("alive") is True and wife.get("alive") is True
        if both_alive:
            status = "active"
            end_tick: int | None = None
        else:
            status = "widowed"
            death_ticks = [
                value
                for value in (husband.get("death_tick"), wife.get("death_tick"))
                if isinstance(value, int) and not isinstance(value, bool)
            ]
            end_tick = max([created_tick, *death_ticks])
            husband["spouse_id"] = None
            wife["spouse_id"] = None
            if wife.get("alive") is True and wife.get("status") == "wife":
                wife["status"] = "widow"
            characters[husband_id] = husband
            characters[wife_id] = wife
        marriages[marriage_id] = {
            "id": marriage_id,
            "husband_id": husband_id,
            "wife_id": wife_id,
            "start_tick": created_tick,
            "end_tick": end_tick,
            "status": status,
        }

    dynasty["characters"] = characters
    dynasty["marriages"] = marriages
    sequences = _require_mapping(dynasty.get("sequences", {}), "state.dynasty.sequences")
    if pairs:
        sequences["marriage"] = len(pairs)
    dynasty["sequences"] = sequences
    state["dynasty"] = dynasty
    return state


_MIGRATIONS: dict[int, Callable[[dict[str, object]], dict[str, object]]] = {
    2: _migrate_2_to_3,
    3: _migrate_3_to_4,
    4: _migrate_4_to_5,
    5: _migrate_5_to_6,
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
