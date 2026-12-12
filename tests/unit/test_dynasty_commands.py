from __future__ import annotations

from senator_of_rome.application.commands import (
    AnswerMessage,
    ArchiveMessage,
    ReadMessage,
    WriteWill,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.endgame.state import EndgameReason
from senator_of_rome.domain.information.archive import ArchiveKind
from senator_of_rome.domain.information.messages import MessageStatus


def _session(registry: ContentRegistry) -> GameSession:
    return GameSession.new(registry, campaign_seed=7)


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


def _assert_rejected(session: GameSession, command, code: str) -> None:  # type: ignore[no-untyped-def]
    before = session.state_hash()
    journal_length = len(session.journal)
    result = session.execute(command)
    assert not result.accepted
    assert result.error is not None
    assert result.error.code == code
    assert session.state_hash() == before
    assert len(session.journal) == journal_length


def test_write_will_names_a_heir_and_archives_the_testament(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)

    result = session.execute(WriteWill("test_char_gaius"))

    assert result.accepted
    will = session.state.dynasty.will_of("test_char_manius")
    assert will is not None
    assert will.heir_id == "test_char_gaius"
    assert session.state.turn.ap_remaining == 2
    entries = session.player_view().archive
    assert any(entry.kind_name == registry.text("archive.will.title") for entry in entries)


def test_writing_a_new_will_replaces_the_previous_one(registry: ContentRegistry) -> None:
    session = _session(registry)
    assert session.execute(WriteWill("test_char_gaius")).accepted
    assert session.execute(WriteWill("test_char_marcus")).accepted

    will = session.state.dynasty.will_of("test_char_manius")
    assert will is not None
    assert will.heir_id == "test_char_marcus"
    assert len(session.state.dynasty.wills) == 1
    assert session.state.turn.ap_remaining == 1


def test_write_will_rejects_invalid_heirs(registry: ContentRegistry) -> None:
    session = _session(registry)

    _assert_rejected(session, WriteWill("test_char_unknown"), "unknown_character")
    _assert_rejected(session, WriteWill("test_char_manius"), "cannot_inherit")

    session.state.dynasty.mark_dead("test_char_gaius", session.state.tick)
    _assert_rejected(session, WriteWill("test_char_gaius"), "cannot_inherit")

    other_gens = Gens(
        id=GensId("test_gens_other"),
        succession_law="agnatic_primogeniture",
    )
    session.state.dynasty.gens[other_gens.id] = other_gens
    session.state.dynasty.add_character(
        Character(
            id=CharacterId("test_char_outsider"),
            gens_id=other_gens.id,
            birth=BirthDate(year=-330),
        )
    )
    _assert_rejected(session, WriteWill("test_char_outsider"), "cannot_inherit")


def test_write_will_requires_action_points_and_a_running_campaign(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    session.state.turn.ap_remaining = 0
    _assert_rejected(session, WriteWill("test_char_gaius"), "will_too_expensive")

    session.state.turn.ap_remaining = 1
    session.state.endgame.finish(session.state.tick, reason=EndgameReason.CAMPAIGN_END)
    session.state.turn.finished = True
    _assert_rejected(session, WriteWill("test_char_gaius"), "campaign_finished")


def test_archive_message_keeps_a_letter_and_is_idempotent(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(message_id)).accepted
    assert session.execute(AnswerMessage(message_id, "ignore")).accepted
    assert session.state.information.message(message_id).status is MessageStatus.ANSWERED

    result = session.execute(ArchiveMessage(message_id))

    assert result.accepted
    entry = session.state.information.archive_for_message(message_id)
    assert entry is not None
    assert entry.kind is ArchiveKind.LETTER
    first_hash = session.state_hash()
    again = session.execute(ArchiveMessage(message_id))
    assert again.accepted
    assert session.state_hash() == first_hash
    assert len(session.state.information.archives) == 1


def test_archived_letter_survives_history_pruning(registry: ContentRegistry) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(message_id)).accepted
    assert session.execute(AnswerMessage(message_id, "ignore")).accepted
    assert session.execute(ArchiveMessage(message_id)).accepted

    session.state.information.prune_history(0)

    assert session.state.information.message(message_id).id == message_id
    entry = session.state.information.archive_for_message(message_id)
    assert entry is not None


def test_archive_message_rejects_undeliverable_and_foreign_letters(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    _assert_rejected(session, ArchiveMessage("msg_000099"), "unknown_message")

    scheduled = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=session.state.dynasty.active_character_id,
        delay_ticks=5,
    )
    _assert_rejected(session, ArchiveMessage(scheduled.id), "message_not_archivable")

    foreign = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient="test_char_gaius",
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id="test_char_gaius",
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    _assert_rejected(session, ArchiveMessage(foreign.id), "message_not_archivable")
