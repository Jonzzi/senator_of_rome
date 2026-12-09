from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveBundle,
    SaveCorrupted,
    SaveNotFound,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

BASE_TIME = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class Clock:
    """Controllable clock for deterministic save timestamps."""

    def __init__(self) -> None:
        self._now = BASE_TIME

    def advance(self, seconds: int) -> None:
        self._now += timedelta(seconds=seconds)

    def __call__(self) -> datetime:
        return self._now


@pytest.fixture()
def clock() -> Clock:
    return Clock()


@pytest.fixture()
def repository(
    tmp_path: Path,
    registry: ContentRegistry,
    clock: Clock,
) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
        now=clock,
    )


@pytest.fixture()
def session(registry: ContentRegistry, repository: JsonSaveRepository) -> GameSession:
    return GameSession.new(registry, campaign_seed=7, saves=repository)


def _save(
    session: GameSession,
    repository: JsonSaveRepository,
    clock: Clock,
    slot: SaveSlot,
    *,
    turn: int,
    seconds: int,
) -> None:
    session.state.turn.index = turn
    clock.advance(seconds)
    repository.save(SaveBundle(state=session.state, journal=session.journal), slot)


def test_has_any_save_is_false_for_an_empty_directory(repository: JsonSaveRepository) -> None:
    assert not repository.has_any_save()


def test_has_any_save_sees_quicksave_and_manual_slots(
    session: GameSession,
    repository: JsonSaveRepository,
    clock: Clock,
) -> None:
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.MANUAL, 3),
        turn=1,
        seconds=1,
    )
    assert repository.has_any_save()


def test_load_newest_prefers_the_last_written_save_over_the_furthest_turn(
    session: GameSession,
    repository: JsonSaveRepository,
    clock: Clock,
) -> None:
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.AUTOSAVE, 0),
        turn=9,
        seconds=1,
    )
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.QUICKSAVE),
        turn=1,
        seconds=2,
    )

    newest = repository.load_newest()

    assert newest.state.turn.index == 1


def test_load_newest_uses_turn_as_a_timestamp_tie_breaker(
    session: GameSession,
    repository: JsonSaveRepository,
    clock: Clock,
) -> None:
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.QUICKSAVE),
        turn=1,
        seconds=0,
    )
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.AUTOSAVE, 0),
        turn=9,
        seconds=0,
    )

    newest = repository.load_newest()

    assert newest.state.turn.index == 9


def test_load_newest_skips_unreadable_slots(
    session: GameSession,
    repository: JsonSaveRepository,
    clock: Clock,
) -> None:
    _save(
        session,
        repository,
        clock,
        SaveSlot(SaveSlotKind.QUICKSAVE),
        turn=1,
        seconds=1,
    )
    broken = repository.paths.path_for(SaveSlot(SaveSlotKind.AUTOSAVE, 0))
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{not json", encoding="utf-8")

    newest = repository.load_newest()

    assert newest.state.turn.index == 1


def test_load_newest_reports_corruption_when_nothing_is_readable(
    repository: JsonSaveRepository,
) -> None:
    for slot in (
        SaveSlot(SaveSlotKind.QUICKSAVE),
        SaveSlot(SaveSlotKind.AUTOSAVE, 0),
    ):
        path = repository.paths.path_for(slot)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")

    assert repository.has_any_save()
    with pytest.raises(SaveCorrupted):
        repository.load_newest()


def test_load_newest_raises_when_no_slots_exist(repository: JsonSaveRepository) -> None:
    with pytest.raises(SaveNotFound):
        repository.load_newest()
