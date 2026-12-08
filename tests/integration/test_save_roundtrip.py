from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveCorrupted,
    SaveHashMismatch,
    SaveIncompatible,
    SaveNotFound,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.time.turn import Phase
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

FIXED_NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
        now=lambda: FIXED_NOW,
    )


@pytest.fixture()
def session_and_repository(
    tmp_path: Path,
    registry: ContentRegistry,
) -> tuple[GameSession, JsonSaveRepository]:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=7, saves=repository)
    return session, repository


def test_quicksave_roundtrip_and_envelope(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
    registry: ContentRegistry,
) -> None:
    session, repository = session_and_repository
    original_hash = session.state_hash()
    session.quicksave()

    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["format"] == "senator_of_rome.save"
    assert payload["schema_version"] == registry.schema_version
    assert payload["content_version"] == registry.content_version
    assert payload["game_version"] == "0.1.0"
    assert payload["campaign_id"] == session.state.meta.campaign_id
    assert payload["campaign_seed"] == 7
    assert payload["turn"] == 0
    assert payload["date"] == {"historical_year": -300, "month": 1, "half": 0}
    assert payload["state_hash"] == original_hash
    assert payload["saved_at"].startswith("2026-12-08T12:00:00")
    assert payload["state"]["meta"]["campaign_id"] == session.state.meta.campaign_id
    assert payload["journal"] == []

    loaded = GameSession.load(registry, repository, SaveSlot(SaveSlotKind.QUICKSAVE))
    assert loaded.state == session.state
    assert loaded.state_hash() == original_hash
    assert loaded.player_view().date.month == "Январь"


def test_save_is_atomic_and_leaves_no_temporary_files(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
    tmp_path: Path,
) -> None:
    session, _ = session_and_repository
    session.quicksave()
    session.quicksave()

    leftovers = [path.name for path in tmp_path.iterdir() if path.name.endswith(".tmp")]
    assert leftovers == []
    assert sorted(path.name for path in tmp_path.iterdir()) == ["quicksave.json"]


def test_missing_slots_are_reported(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    _, repository = session_and_repository
    with pytest.raises(SaveNotFound):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))
    with pytest.raises(SaveNotFound):
        repository.load_latest_autosave()


def test_autosave_rotates_and_loads_the_latest_turn(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    session, repository = session_and_repository
    chosen: list[SaveSlot] = []
    for turn in range(4):
        session.state.turn.index = turn
        session.state.turn.phase = Phase.LETTERS
        chosen.append(session.autosave())

    assert chosen == [
        SaveSlot(SaveSlotKind.AUTOSAVE, 0),
        SaveSlot(SaveSlotKind.AUTOSAVE, 1),
        SaveSlot(SaveSlotKind.AUTOSAVE, 2),
        SaveSlot(SaveSlotKind.AUTOSAVE, 0),
    ]

    latest = repository.load_latest_autosave()
    assert latest.state.turn.index == 3
    assert latest.state.turn.phase is Phase.LETTERS


def test_corrupted_json_is_rejected(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    _, repository = session_and_repository
    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(SaveCorrupted):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))


def test_invalid_envelope_is_rejected(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    _, repository = session_and_repository
    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")

    with pytest.raises(SaveCorrupted):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))


def test_state_hash_mismatch_is_rejected(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    session, repository = session_and_repository
    session.quicksave()
    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["state"]["world"]["controllers"]["latium"] = "carthage"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(SaveHashMismatch):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))


def test_mirrored_identity_mismatch_is_rejected(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
) -> None:
    session, repository = session_and_repository
    session.quicksave()
    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["turn"] = 99
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(SaveCorrupted):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))


def test_content_version_mismatch_is_incompatible(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session, _ = session_and_repository
    session.quicksave()

    other = JsonSaveRepository(
        tmp_path,
        content_version="9.9.9",
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )
    with pytest.raises(SaveIncompatible):
        other.load(SaveSlot(SaveSlotKind.QUICKSAVE))


def test_schema_version_mismatch_is_incompatible(
    session_and_repository: tuple[GameSession, JsonSaveRepository],
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session, _ = session_and_repository
    session.quicksave()

    other = JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=99,
        calendar=registry.calendar_info.calendar,
    )
    with pytest.raises(SaveIncompatible):
        other.load(SaveSlot(SaveSlotKind.QUICKSAVE))
