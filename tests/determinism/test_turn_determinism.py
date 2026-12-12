from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.commands import EndTurn
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

MID_CAMPAIGN_TICK = 480
LAST_TICK = 9599


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _run_until_tick_or_finish(session: GameSession, target_tick: int) -> None:
    while not session.state.endgame.is_finished and session.state.tick < target_tick:
        result = session.execute(EndTurn())
        assert result.accepted


def test_full_campaign_is_deterministic_across_a_mid_campaign_save_load(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    reference = GameSession.new(registry, campaign_seed=42)
    _run_until_tick_or_finish(reference, LAST_TICK + 1)

    # Mortal characters with no births cannot fill 400 years: the run ends when
    # the gens dies out. Determinism must hold for that ending too.
    assert reference.state.endgame.is_finished
    assert reference.state.endgame.is_extinct
    assert reference.state.tick < LAST_TICK
    assert reference.state.endgame.finished_tick == reference.state.tick

    repository = _repository(tmp_path, registry)
    interrupted = GameSession.new(registry, campaign_seed=42)
    _run_until_tick_or_finish(interrupted, MID_CAMPAIGN_TICK)

    interrupted.saves = repository
    interrupted.quicksave()
    interrupted.saves = None

    resumed = GameSession.load(
        registry,
        repository,
        SaveSlot(SaveSlotKind.QUICKSAVE),
    )
    resumed.saves = None
    _run_until_tick_or_finish(resumed, LAST_TICK + 1)

    assert resumed.state_hash() == reference.state_hash()
    assert resumed.state == reference.state
    assert resumed.state.endgame.finished_tick == reference.state.endgame.finished_tick
    assert resumed.journal[-1].sequence == reference.journal[-1].sequence
    assert len(resumed.journal) == len(reference.journal)
