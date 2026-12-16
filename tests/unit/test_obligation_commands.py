from __future__ import annotations

from senator_of_rome.application.commands import CompleteObligation
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import EntityKind
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.life_stage import LifeStage
from senator_of_rome.domain.obligations.state import (
    Obligation,
    ObligationStatus,
)


def _session(registry: ContentRegistry) -> GameSession:
    return GameSession.new(registry, campaign_seed=7)


def _add_obligation(
    session: GameSession,
    *,
    due_tick: int = 4,
    status: ObligationStatus = ObligationStatus.OPEN,
) -> None:
    session.state.obligations.add(
        Obligation(
            id="ob_000001",
            kind="thank_test_senator",
            due_tick=Tick(due_tick),
            status=status,
        )
    )


def test_complete_obligation_spends_ap_records_a_fact_and_chronicle(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    _add_obligation(session)
    actor = session.state.dynasty.active_character_id
    before = session.state_hash()

    result = session.execute(CompleteObligation("ob_000001"))

    assert result.accepted
    assert result.error is None
    assert session.state_hash() != before
    assert session.state.turn.ap_remaining == registry.turn_rules.ap_for(LifeStage.FULL) - 1
    obligation = session.state.obligations.entries[0]
    assert obligation.status is ObligationStatus.DONE

    fact = session.state.information.facts["fact_000001"]
    assert fact.kind == "obligation_fulfilled"
    assert fact.subjects[0].kind is EntityKind.OBLIGATION
    assert fact.subjects[0].entity_id == "ob_000001"
    assert fact.data == {"obligation_kind": "thank_test_senator"}

    entry = session.state.chronicle.entries[-1]
    assert entry.tick == Tick(0)
    assert entry.event_type == "obligation_fulfilled"
    assert entry.summary_key == "chronicle.obligation_fulfilled"
    assert entry.data["obligation_id"] == "ob_000001"
    assert entry.data["obligation_kind"] == "thank_test_senator"
    assert entry.data["character_id"] == actor

    view = result.view
    obligation_view = view.obligations[0]
    assert obligation_view.id == "ob_000001"
    assert not obligation_view.is_open
    assert not obligation_view.can_complete
    assert obligation_view.status_name == registry.text("obligation.status.done")
    assert view.chronicle[0].text == registry.text("chronicle.obligation_fulfilled").format(
        obligation=registry.text("obligation.kind.thank_test_senator")
    )

    journal_entry = session.journal[-1]
    assert journal_entry.command_type == "complete_obligation"
    assert journal_entry.payload == {"obligation_id": "ob_000001"}
    assert journal_entry.actor_id == actor


def test_completing_twice_is_rejected_without_mutating_state(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    _add_obligation(session)
    assert session.execute(CompleteObligation("ob_000001")).accepted
    after_first = session.state_hash()
    journal_length = len(session.journal)

    result = session.execute(CompleteObligation("ob_000001"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "obligation_not_open"
    assert session.state_hash() == after_first
    assert len(session.journal) == journal_length


def test_unknown_obligations_are_rejected(registry: ContentRegistry) -> None:
    session = _session(registry)
    before = session.state_hash()

    result = session.execute(CompleteObligation("ob_000099"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "unknown_obligation"
    assert session.state_hash() == before


def test_expired_and_closed_obligations_cannot_be_completed(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    _add_obligation(session, due_tick=4)
    session.state.tick = Tick(5)
    before = session.state_hash()

    expired = session.execute(CompleteObligation("ob_000001"))

    assert not expired.accepted
    assert expired.error is not None
    assert expired.error.code == "obligation_not_open"
    assert session.state.obligations.entries[0].status is ObligationStatus.OPEN
    assert session.state_hash() == before

    session.state.obligations.entries = (
        Obligation(
            id="ob_000001",
            kind="thank_test_senator",
            due_tick=Tick(4),
            status=ObligationStatus.CANCELLED,
        ),
    )
    session.state.tick = Tick(0)
    closed = session.execute(CompleteObligation("ob_000001"))
    assert not closed.accepted
    assert closed.error is not None
    assert closed.error.code == "obligation_not_open"


def test_complete_obligation_requires_ap(registry: ContentRegistry) -> None:
    session = _session(registry)
    _add_obligation(session)
    session.state.turn.ap_remaining = 0
    before = session.state_hash()

    result = session.execute(CompleteObligation("ob_000001"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "not_enough_ap"
    assert session.state.obligations.entries[0].status is ObligationStatus.OPEN
    assert session.state_hash() == before


def test_complete_obligation_requires_a_running_campaign(registry: ContentRegistry) -> None:
    session = _session(registry)
    _add_obligation(session)
    last_tick = registry.calendar_info.calendar.last_tick
    session.state.tick = last_tick
    session.state.endgame.finish(last_tick)
    session.state.turn.finished = True

    result = session.execute(CompleteObligation("ob_000001"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "campaign_finished"
    assert session.state.obligations.entries[0].status is ObligationStatus.OPEN


def test_complete_obligation_command_roundtrips_its_payload() -> None:
    command = CompleteObligation("ob_000001")

    assert command.to_payload() == {"obligation_id": "ob_000001"}
    assert command.command_type == "complete_obligation"
