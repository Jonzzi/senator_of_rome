from __future__ import annotations

import pytest

from senator_of_rome.application.commands import EndTurn
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.journal import JournalEntry
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.persistence.state_codec import encode_state

_HASH_A = "sha256:" + "a" * 64
_HASH_B = "sha256:" + "b" * 64


def _entry(**overrides: object) -> JournalEntry:
    values: dict[str, object] = {
        "sequence": 1,
        "turn": 0,
        "tick": 0,
        "command_type": "end_turn",
        "payload": {},
        "actor_id": "player",
        "state_hash_before": _HASH_A,
        "state_hash_after": _HASH_B,
    }
    values.update(overrides)
    return JournalEntry(**values)  # type: ignore[arg-type]


def test_journal_entry_roundtrips_through_its_dict_form() -> None:
    entry = _entry(payload={"reason": "test", "nested": [1, 2]})

    restored = JournalEntry.from_dict(entry.to_dict())

    assert restored == entry
    assert dict(restored.payload) == {"reason": "test", "nested": [1, 2]}


@pytest.mark.parametrize(
    "payload",
    [
        {"value": 1.5},
        {"value": {1, 2}},
        {1: "bad key"},
    ],
)
def test_journal_payload_must_be_json_safe(payload: dict[object, object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        _entry(payload=payload)


@pytest.mark.parametrize(
    "overrides",
    [
        {"sequence": 0},
        {"turn": -1},
        {"tick": -1},
        {"command_type": "Not an id"},
        {"actor_id": ""},
        {"state_hash_before": "not-a-hash"},
    ],
)
def test_journal_entry_rejects_invalid_fields(overrides: dict[str, object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        _entry(**overrides)


def test_journal_is_not_part_of_campaign_state(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    session.execute(EndTurn())

    encoded = encode_state(session.state)

    assert "journal" not in encoded
    assert len(session.journal) == 1


def test_journal_keeps_only_the_last_500_entries(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    for _ in range(501):
        result = session.execute(EndTurn())
        assert result.accepted

    assert len(session.journal) == 500
    assert session.journal[0].sequence == 2
    assert session.journal[-1].sequence == 501
