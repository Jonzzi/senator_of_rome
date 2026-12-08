from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from senator_of_rome.application.commands import EndTurn
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveCorrupted,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.content.registry import ContentRegistry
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


def _run_turns(session: GameSession, count: int) -> None:
    for _ in range(count):
        result = session.execute(EndTurn())
        assert result.accepted


def test_end_turn_autosaves_state_and_journal(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=7, saves=repository)

    result = session.execute(EndTurn())

    assert result.accepted
    assert result.autosave
    autosave = SaveSlot(SaveSlotKind.AUTOSAVE, 0)
    assert repository.paths.path_for(autosave).is_file()
    bundle = repository.load(autosave)
    assert bundle.state == session.state
    assert bundle.journal == session.journal
    assert len(bundle.journal) == 1

    loaded = GameSession.load(registry, repository, autosave)
    assert loaded.state_hash() == session.state_hash()
    assert loaded.journal == session.journal


def test_save_load_mid_campaign_continues_the_journal_and_hash(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    reference = GameSession.new(registry, campaign_seed=7)
    _run_turns(reference, 12)
    reference_hash = reference.state_hash()

    session = GameSession.new(registry, campaign_seed=7)
    _run_turns(session, 6)
    session.saves = repository
    session.quicksave()
    session.saves = None

    loaded = GameSession.load(
        registry,
        repository,
        SaveSlot(SaveSlotKind.QUICKSAVE),
    )
    assert loaded.state == session.state
    assert len(loaded.journal) == 6
    assert loaded.journal[-1].sequence == 6

    loaded.saves = None
    _run_turns(loaded, 6)

    assert loaded.state_hash() == reference_hash
    assert len(loaded.journal) == 12
    assert [entry.sequence for entry in loaded.journal] == list(range(1, 13))
    assert loaded.state.tick == 12


def test_envelope_stores_the_journal_outside_the_hashed_state(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=7, saves=repository)
    _run_turns(session, 3)
    session.quicksave()

    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert "journal" not in payload["state"]
    assert len(payload["journal"]) == 3
    assert payload["journal"][0]["command_type"] == "end_turn"
    assert payload["state_hash"] == session.state_hash()

    loaded = GameSession.load(
        registry,
        repository,
        SaveSlot(SaveSlotKind.QUICKSAVE),
    )
    assert loaded.state_hash() == session.state_hash()
    assert len(loaded.journal) == 3


def test_corrupted_journal_is_rejected(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=7, saves=repository)
    session.execute(EndTurn())
    session.quicksave()

    path = repository.paths.path_for(SaveSlot(SaveSlotKind.QUICKSAVE))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["journal"][0]["payload"]["bad"] = 1.5
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(SaveCorrupted, match="journal"):
        repository.load(SaveSlot(SaveSlotKind.QUICKSAVE))
