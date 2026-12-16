from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.commands import (
    AnswerMessage,
    CompleteObligation,
    EndTurn,
    ReadMessage,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information import MessageStatus
from senator_of_rome.domain.obligations.state import ObligationStatus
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


def test_canonical_summons_becomes_an_obligation_before_the_delayed_letters(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=3)
    actor = session.state.dynasty.active_character_id
    starting = tuple(
        message
        for message in session.state.information.messages_for(actor)
        if message.status is MessageStatus.QUEUED
    )
    assert len(starting) == 5
    for message in starting:
        assert session.execute(ReadMessage(message.id)).accepted

    summons = next(message for message in starting if message.kind == "senate_summons")
    assert session.execute(AnswerMessage(summons.id, "attend")).accepted
    obligation = session.state.obligations.entries[0]
    assert obligation.kind == "attend_senate"
    assert obligation.due_tick == Tick(2)
    assert obligation.status is ObligationStatus.OPEN

    result = session.execute(CompleteObligation(obligation.id))

    assert result.accepted
    assert session.state.obligations.entries[0].status is ObligationStatus.DONE
    assert result.view.chronicle[0].text == canonical_registry.text(
        "chronicle.obligation_fulfilled"
    ).format(obligation=canonical_registry.text("obligation.kind.attend_senate"))

    assert session.execute(EndTurn()).accepted
    assert session.execute(EndTurn()).accepted
    assert session.state.tick == Tick(2)
    queued_kinds = [
        message.kind
        for message in session.state.information.messages_for(actor)
        if message.status is MessageStatus.QUEUED
    ]
    assert queued_kinds == ["province_money_request"]
    assert session.state.obligations.entries[0].status is ObligationStatus.DONE
    assert [entry.event_type for entry in session.state.chronicle.entries] == [
        "obligation_fulfilled"
    ]


def test_quicksave_preserves_obligations_stats_and_chronicle(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=17, saves=repository)
    message_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(message_id)).accepted
    assert session.execute(AnswerMessage(message_id, "thanks")).accepted
    assert session.execute(CompleteObligation("ob_000001")).accepted
    original_hash = session.state_hash()
    original_view = session.player_view()

    session.quicksave()
    session.saves = None
    loaded = GameSession.load(registry, repository, QUICKSAVE)
    loaded.saves = None

    assert loaded.state == session.state
    assert loaded.state_hash() == original_hash
    assert loaded.state.obligations.entries[0].status is ObligationStatus.DONE
    loaded_view = loaded.player_view()
    assert loaded_view.obligations == original_view.obligations
    assert loaded_view.chronicle == original_view.chronicle
    assert loaded_view.family == original_view.family
    assert loaded_view.gens_reputation == original_view.gens_reputation
    assert loaded_view.social_class_name == original_view.social_class_name

    reference = session.execute(EndTurn())
    resumed = loaded.execute(EndTurn())
    assert reference.accepted and resumed.accepted
    assert loaded.state_hash() == session.state_hash()
