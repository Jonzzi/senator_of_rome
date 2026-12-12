from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from senator_of_rome.application.commands import ArchiveMessage, WriteWill
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.application.resolvers.succession import apply_death
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.dynasty.character import Personality
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

QUICKSAVE = SaveSlot(SaveSlotKind.QUICKSAVE)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    actor = session.state.dynasty.active_character_id
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id=actor,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    return message.id


def test_quicksave_roundtrips_succession_will_archive_and_rivalry(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=31, saves=repository)
    state = session.state
    marcus = state.dynasty.character("test_char_marcus")
    state.dynasty.replace_character(
        replace(
            marcus,
            personality=Personality(ambition=100, loyalty=0, bond=0),
        )
    )
    assert session.execute(WriteWill("test_char_gaius")).accepted
    message_id = _deliver_report(session, registry)
    assert session.execute(ArchiveMessage(message_id)).accepted
    outcome = apply_death(
        state,
        state.dynasty.active_character_id,
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )
    assert outcome.active_changed
    assert state.dynasty.active_character_id == "test_char_gaius"
    assert state.dynasty.rivalries

    session.quicksave()
    expected_hash = session.state_hash()

    loaded = GameSession.load(registry, repository, QUICKSAVE)

    assert loaded.state == session.state
    assert loaded.state_hash() == expected_hash
    assert loaded.state.dynasty.active_character_id == "test_char_gaius"
    assert not loaded.state.dynasty.character("test_char_manius").alive
    will = loaded.state.dynasty.will_of("test_char_manius")
    assert will is not None
    assert will.heir_id == "test_char_gaius"
    assert loaded.state.dynasty.rivalries_of("test_char_marcus")
    assert loaded.state.information.archive_for_message(message_id) is not None
    assert loaded.state.information.archives_for("test_gens_valeria")
    assert loaded.state.chronicle.entries
    assert loaded.player_view().player_name == registry.text("character.test_char_gaius.name")
