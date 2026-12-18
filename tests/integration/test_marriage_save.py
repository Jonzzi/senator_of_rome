from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveHashMismatch,
    SaveIncompatible,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.domain.dynasty.character import CharacterStatus
from senator_of_rome.domain.dynasty.marriage import MarriageStatus
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
from senator_of_rome.infrastructure.persistence.migrations import migrate_state
from senator_of_rome.infrastructure.persistence.state_codec import encode_state

FIXED_NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
QUICKSAVE = SaveSlot(SaveSlotKind.QUICKSAVE)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
        now=lambda: FIXED_NOW,
    )


def _canonical_v5_payload(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> tuple[Path, dict[str, object], dict[str, object]]:
    repository = _repository(tmp_path, canonical_registry)
    session = GameSession.new(
        canonical_registry,
        campaign_seed=11,
        saves=repository,
    )
    session.quicksave()
    path = repository.paths.path_for(QUICKSAVE)
    payload = json.loads(path.read_text(encoding="utf-8"))
    legacy = copy.deepcopy(payload["state"])
    dynasty = legacy["dynasty"]
    assert isinstance(dynasty, dict)
    dynasty.pop("marriages")
    dynasty.pop("sequences")
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    for character in characters.values():
        assert isinstance(character, dict)
        character.pop("name_key")
    legacy["meta"]["schema_version"] = 5  # type: ignore[index]
    return path, payload, legacy


def _write_v5(path: Path, payload: dict[str, object], legacy: dict[str, object]) -> None:
    payload["schema_version"] = 5
    payload["state"] = legacy
    payload["state_hash"] = state_hash(legacy)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_schema_5_canonical_save_migrates_mutual_spouse_links_to_marriages(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> None:
    path, payload, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    _write_v5(path, payload, legacy)
    repository = _repository(tmp_path, canonical_registry)

    loaded = GameSession.load(canonical_registry, repository, QUICKSAVE)

    dynasty = loaded.state.dynasty
    assert loaded.state.meta.schema_version == 6
    assert len(dynasty.marriages) == 7
    assert sorted(dynasty.marriages) == [f"marriage_{index}" for index in range(1, 8)]
    assert dynasty.sequences == {"marriage": 7}
    assert all(character.name_key is None for character in dynasty.characters.values())

    for marriage in dynasty.marriages.values():
        husband = dynasty.character(marriage.husband_id)
        wife = dynasty.character(marriage.wife_id)
        assert marriage.status is MarriageStatus.ACTIVE
        assert marriage.start_tick == 0
        assert marriage.end_tick is None
        assert husband.spouse_id == wife.id
        assert wife.spouse_id == husband.id
        assert husband.gens_id == wife.gens_id
        assert wife.status is CharacterStatus.WIFE
        assert wife.natal_gens_id is not None
        assert wife.natal_gens_id != wife.gens_id
        assert dynasty.active_marriage_of(husband.id) is marriage

    assert loaded.state_hash() == state_hash(encode_state(loaded.state))
    assert loaded.state_hash() == state_hash(loaded.state)


def test_schema_5_migration_widows_a_living_wife_and_clears_spouse_links(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> None:
    path, payload, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    dynasty = legacy["dynasty"]
    assert isinstance(dynasty, dict)
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    husband = characters["char_lucius_cornelius_scipio_barbatus"]
    wife = characters["char_aemilia_cornelia"]
    assert isinstance(husband, dict)
    assert isinstance(wife, dict)
    husband["alive"] = False
    husband["death_tick"] = 48
    _write_v5(path, payload, legacy)
    repository = _repository(tmp_path, canonical_registry)

    loaded = GameSession.load(canonical_registry, repository, QUICKSAVE)

    loaded_dynasty = loaded.state.dynasty
    marriage = next(
        item
        for item in loaded_dynasty.marriages.values()
        if item.husband_id == "char_lucius_cornelius_scipio_barbatus"
    )
    assert marriage.status is MarriageStatus.WIDOWED
    assert marriage.end_tick == 48
    assert loaded_dynasty.character("char_lucius_cornelius_scipio_barbatus").spouse_id is None
    migrated_wife = loaded_dynasty.character("char_aemilia_cornelia")
    assert migrated_wife.spouse_id is None
    assert migrated_wife.alive
    assert migrated_wife.status is CharacterStatus.WIDOW
    assert loaded_dynasty.character("char_lucius_cornelius_scipio_barbatus").status == (
        CharacterStatus.SENATOR
    )
    assert loaded_dynasty.sequences == {"marriage": 7}


def test_schema_5_migration_keeps_the_husband_status_when_the_wife_died(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> None:
    path, payload, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    dynasty = legacy["dynasty"]
    assert isinstance(dynasty, dict)
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    husband = characters["char_lucius_cornelius_scipio_barbatus"]
    wife = characters["char_aemilia_cornelia"]
    assert isinstance(husband, dict)
    assert isinstance(wife, dict)
    wife["alive"] = False
    wife["death_tick"] = 36
    _write_v5(path, payload, legacy)
    repository = _repository(tmp_path, canonical_registry)

    loaded = GameSession.load(canonical_registry, repository, QUICKSAVE)

    loaded_dynasty = loaded.state.dynasty
    marriage = next(
        item
        for item in loaded_dynasty.marriages.values()
        if item.wife_id == "char_aemilia_cornelia"
    )
    assert marriage.status is MarriageStatus.WIDOWED
    assert marriage.start_tick == 0
    assert marriage.end_tick == 36
    assert loaded_dynasty.character("char_lucius_cornelius_scipio_barbatus").spouse_id is None
    assert loaded_dynasty.character("char_aemilia_cornelia").spouse_id is None
    assert loaded_dynasty.character("char_lucius_cornelius_scipio_barbatus").status == (
        CharacterStatus.SENATOR
    )
    assert loaded_dynasty.character("char_aemilia_cornelia").status is CharacterStatus.WIFE
    assert not loaded_dynasty.character("char_aemilia_cornelia").alive


def test_schema_5_migration_uses_created_tick_when_it_is_later_than_death(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> None:
    _, _, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    legacy["meta"]["created_tick"] = 100  # type: ignore[index]
    dynasty = legacy["dynasty"]
    assert isinstance(dynasty, dict)
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    wife = characters["char_aemilia_cornelia"]
    assert isinstance(wife, dict)
    wife["alive"] = False
    wife["death_tick"] = 36

    migrated = migrate_state(legacy, from_schema=5, to_schema=6)

    migrated_dynasty = migrated["dynasty"]
    assert isinstance(migrated_dynasty, dict)
    marriages = migrated_dynasty["marriages"]
    assert isinstance(marriages, dict)
    marriage = next(
        item
        for item in marriages.values()
        if isinstance(item, dict) and item["wife_id"] == "char_aemilia_cornelia"
    )
    assert marriage["status"] == "widowed"
    assert marriage["start_tick"] == 100
    assert marriage["end_tick"] == 100
    migrated_characters = migrated_dynasty["characters"]
    assert isinstance(migrated_characters, dict)
    assert all(character["name_key"] is None for character in migrated_characters.values())
    assert migrated_dynasty["sequences"] == {"marriage": 7}


@pytest.mark.parametrize(
    ("spouse_id", "message"),
    [
        ("char_ghost", "unknown character"),
        ("char_cornelia_valeria", "not mutual"),
    ],
)
def test_schema_5_migration_rejects_invalid_spouse_links(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
    spouse_id: str,
    message: str,
) -> None:
    path, payload, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    dynasty = legacy["dynasty"]
    assert isinstance(dynasty, dict)
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    character = characters["char_appius_claudius_caecus"]
    assert isinstance(character, dict)
    character["spouse_id"] = spouse_id
    _write_v5(path, payload, legacy)
    repository = _repository(tmp_path, canonical_registry)

    with pytest.raises(SaveIncompatible, match=message):
        GameSession.load(canonical_registry, repository, QUICKSAVE)


def test_schema_5_save_with_a_bad_legacy_hash_is_rejected(
    canonical_registry: ContentRegistry,
    tmp_path: Path,
) -> None:
    path, payload, legacy = _canonical_v5_payload(canonical_registry, tmp_path)
    _write_v5(path, payload, legacy)
    legacy["meta"]["created_tick"] = 5  # type: ignore[index]
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    repository = _repository(tmp_path, canonical_registry)

    with pytest.raises(SaveHashMismatch):
        GameSession.load(canonical_registry, repository, QUICKSAVE)
