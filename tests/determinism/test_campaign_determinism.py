from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository


def test_same_seed_and_content_produce_the_same_state_hash(
    registry: ContentRegistry,
) -> None:
    first = create_campaign(registry, campaign_seed=42)
    second = create_campaign(registry, campaign_seed=42)

    assert first == second
    assert state_hash(first) == state_hash(second)
    assert first.meta.campaign_id == second.meta.campaign_id


def test_different_seeds_produce_different_campaigns(registry: ContentRegistry) -> None:
    first = create_campaign(registry, campaign_seed=42)
    second = create_campaign(registry, campaign_seed=43)

    assert first.meta.campaign_id != second.meta.campaign_id
    assert state_hash(first) != state_hash(second)


def test_save_load_preserves_the_state_hash(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )
    session = GameSession.new(registry, campaign_seed=42, saves=repository)
    original = session.state_hash()
    session.quicksave()

    loaded = GameSession.load(registry, repository, SaveSlot(SaveSlotKind.QUICKSAVE))

    assert loaded.state_hash() == original
    assert loaded.state == session.state
