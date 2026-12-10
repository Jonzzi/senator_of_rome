from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from senator_of_rome.application.commands import (
    AnswerMessage,
    EndTurn,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveHashMismatch,
    SaveIncompatible,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository

FIXED_NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
ACTOR = "player"
QUICKSAVE = SaveSlot(SaveSlotKind.QUICKSAVE)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
        now=lambda: FIXED_NOW,
    )


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=ACTOR,
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id=ACTOR,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    return message.id


def test_save_roundtrip_preserves_messages_obligations_and_sequences(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=17, saves=repository)
    report_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(report_id)).accepted
    assert session.execute(AnswerMessage(report_id, "thanks")).accepted
    assert session.execute(WriteLetter("test_ask_harvest")).accepted
    assert session.execute(EndTurn()).accepted
    reply = next(
        message
        for message in session.state.information.messages
        if message.kind == "test_harvest_reply"
    )
    assert session.execute(ReadMessage(reply.id)).accepted

    original_hash = session.state_hash()
    session.quicksave()
    session.saves = None

    loaded = GameSession.load(registry, repository, QUICKSAVE)
    loaded.saves = None

    assert loaded.state == session.state
    assert loaded.state_hash() == original_hash
    assert loaded.state.information.sequences == {"claim": 2, "fact": 1, "msg": 2}
    assert loaded.state.obligations.sequences == {"ob": 1}
    assert loaded.player_view().letters == session.player_view().letters

    reference = session.execute(EndTurn())
    resumed = loaded.execute(EndTurn())
    assert reference.accepted and resumed.accepted
    assert loaded.state_hash() == session.state_hash()


def _v2_payload(
    session: GameSession,
    repository: JsonSaveRepository,
) -> tuple[Path, dict[str, object], dict[str, object]]:
    session.quicksave()
    path = repository.paths.path_for(QUICKSAVE)
    payload = json.loads(path.read_text(encoding="utf-8"))
    legacy = copy.deepcopy(payload["state"])
    legacy["meta"]["schema_version"] = 2  # type: ignore[index]
    information = legacy["information"]
    for key in (
        "facts",
        "claims",
        "beliefs",
        "messages",
        "secrets",
        "investigations",
        "sequences",
    ):
        information.pop(key, None)  # type: ignore[union-attr]
    legacy["obligations"].pop("sequences", None)  # type: ignore[union-attr]
    payload["schema_version"] = 2
    payload["state"] = legacy
    payload["state_hash"] = state_hash(legacy)
    return path, payload, legacy


def test_schema_2_save_is_migrated_to_schema_3(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=19, saves=repository)
    path, payload, _ = _v2_payload(session, repository)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    loaded = GameSession.load(registry, repository, QUICKSAVE)

    assert loaded.state.meta.schema_version == 3
    assert loaded.state.information.facts == {}
    assert loaded.state.information.claims == {}
    assert loaded.state.information.beliefs == ()
    assert loaded.state.information.messages == ()
    assert loaded.state.information.secrets == {}
    assert loaded.state.information.investigations == {}
    assert loaded.state.information.sequences == {}
    assert loaded.state.obligations.sequences == {}
    assert loaded.state == session.state
    assert loaded.state_hash() == session.state_hash()


def test_schema_2_save_with_a_bad_legacy_hash_is_rejected(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=19, saves=repository)
    path, payload, legacy = _v2_payload(session, repository)
    legacy["meta"]["created_tick"] = 5  # type: ignore[index]
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(SaveHashMismatch):
        GameSession.load(registry, repository, QUICKSAVE)


def test_unmigratable_or_structurally_broken_v2_saves_are_incompatible(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=19, saves=repository)
    path, payload, legacy = _v2_payload(session, repository)
    del legacy["information"]
    payload["state_hash"] = state_hash(legacy)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(SaveIncompatible):
        GameSession.load(registry, repository, QUICKSAVE)

    payload["schema_version"] = 1
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SaveIncompatible):
        GameSession.load(registry, repository, QUICKSAVE)
