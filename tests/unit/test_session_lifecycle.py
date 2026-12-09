from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.commands import AdvancePhase
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.time.turn import Phase
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository


def test_restart_starts_a_fresh_campaign_and_journal(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    session.execute(AdvancePhase())
    old_campaign_id = session.state.meta.campaign_id
    assert session.journal

    session.restart(campaign_seed=8)

    assert session.state.meta.campaign_seed == 8
    assert session.state.meta.campaign_id != old_campaign_id
    assert session.state.turn.index == 0
    assert session.state.turn.phase is Phase.LETTERS
    assert session.journal == ()


def test_session_without_repository_cannot_continue(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)

    assert not session.has_any_save()


def test_load_newest_replaces_the_current_campaign(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )
    saved = GameSession.new(registry, campaign_seed=7, saves=repository)
    saved.state.turn.index = 4
    saved.quicksave()

    current = GameSession.new(registry, campaign_seed=99, saves=repository)
    assert current.state.turn.index == 0

    current.load_newest()

    assert current.state.turn.index == 4
    assert current.state.meta.campaign_seed == 7
    assert current.has_any_save()
