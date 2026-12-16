from __future__ import annotations

from dataclasses import replace

import pytest

from senator_of_rome.application.commands import (
    AdvancePhase,
    AnswerMessage,
    EndTurn,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import EntityKind
from senator_of_rome.domain.information import MessageStatus
from senator_of_rome.domain.time.turn import Phase


def _actor(session: GameSession) -> str:
    return session.state.dynasty.active_character_id


def _session(registry: ContentRegistry) -> GameSession:
    return GameSession.new(registry, campaign_seed=7)


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    actor = _actor(session)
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


def _goto_personal(session: GameSession) -> None:
    for _ in range(4):
        assert session.execute(AdvancePhase()).accepted
    assert session.state.turn.phase is Phase.PERSONAL


def _message_by_kind(session: GameSession, kind: str):
    return next(message for message in session.state.information.messages if message.kind == kind)


def test_read_message_marks_it_read_and_reports_it_in_the_view(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)
    before = session.state_hash()

    result = session.execute(ReadMessage(message_id))

    assert result.accepted
    assert result.error is None
    assert session.state.information.message(message_id).status is MessageStatus.READ
    assert session.state.information.message(message_id).read_tick == 0
    assert session.state_hash() != before
    letter = result.view.letters[0]
    assert letter.id == message_id
    assert not letter.unread
    assert not letter.can_read
    assert letter.status == registry.text("ui.desk.status.read")
    entry = session.journal[-1]
    assert entry.command_type == "read_message"
    assert entry.payload == {"message_id": message_id}
    assert entry.actor_id == _actor(session)


def test_reading_twice_is_a_no_op_and_unknown_messages_are_rejected(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(message_id)).accepted
    after_first = session.state_hash()

    second = session.execute(ReadMessage(message_id))
    assert second.accepted
    assert session.state_hash() == after_first

    before = session.state_hash()
    journal_length = len(session.journal)
    rejected = session.execute(ReadMessage("msg_000099"))
    assert not rejected.accepted
    assert rejected.error is not None
    assert rejected.error.code == "unknown_message"
    assert session.state_hash() == before
    assert len(session.journal) == journal_length


def test_scheduled_messages_cannot_be_read_or_shown(registry: ContentRegistry) -> None:
    session = _session(registry)
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=_actor(session),
        delay_ticks=1,
    )

    result = session.execute(ReadMessage(message.id))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "message_not_available"
    assert result.view.letters == ()
    assert result.view.unread_letters == 0


def test_answer_message_applies_effects_and_creates_a_deterministic_obligation(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)
    before = session.state_hash()

    result = session.execute(AnswerMessage(message_id, "thanks"))

    assert result.accepted
    message = session.state.information.message(message_id)
    assert message.status is MessageStatus.ANSWERED
    assert message.read_tick == 0
    assert message.answered_tick == 0
    assert len(session.state.obligations.entries) == 1
    obligation = session.state.obligations.entries[0]
    assert obligation.id == "ob_000001"
    assert obligation.kind == "thank_test_senator"
    assert obligation.due_tick == 4
    assert session.state_hash() != before
    entry = session.journal[-1]
    assert entry.command_type == "answer_message"
    assert entry.payload == {"message_id": message_id, "option_id": "thanks"}
    assert result.view.letters[0].status == registry.text("ui.desk.status.answered")
    assert all(not reply.enabled for reply in result.view.letters[0].replies)


def test_answer_message_rejects_unknown_replies_and_repeated_answers(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    message_id = _deliver_report(session, registry)

    before = session.state_hash()
    unknown = session.execute(AnswerMessage(message_id, "no_such_reply"))
    assert not unknown.accepted
    assert unknown.error is not None
    assert unknown.error.code == "unknown_reply"
    assert session.state_hash() == before

    assert session.execute(AnswerMessage(message_id, "ignore")).accepted
    repeated = session.execute(AnswerMessage(message_id, "ignore"))
    assert not repeated.accepted
    assert repeated.error is not None
    assert repeated.error.code == "message_already_answered"


def test_answer_message_rejects_scheduled_and_unknown_messages(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    scheduled = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=_actor(session),
        delay_ticks=1,
    )

    result = session.execute(AnswerMessage(scheduled.id, "thanks"))
    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "message_not_available"

    missing = session.execute(AnswerMessage("msg_000099", "thanks"))
    assert not missing.accepted
    assert missing.error is not None
    assert missing.error.code == "unknown_message"


def test_write_letter_records_a_fact_and_schedules_the_reply(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    before = session.state_hash()

    result = session.execute(WriteLetter("test_ask_harvest"))

    assert result.accepted
    assert session.state.turn.ap_remaining == 2
    fact = session.state.information.facts["fact_000001"]
    assert fact.kind == "letter_sent"
    assert fact.subjects[0].kind is EntityKind.CHARACTER
    assert fact.subjects[0].entity_id == "test_senator"
    assert fact.data == {"topic": "test_ask_harvest"}
    reply = _message_by_kind(session, "test_harvest_reply")
    assert reply.id == "msg_000001"
    assert reply.status is MessageStatus.SCHEDULED
    assert reply.deliver_tick == 1
    assert reply.sender is not None
    assert reply.sender.entity_id == "test_senator"
    assert session.state_hash() != before
    assert result.view.letters == ()
    assert result.view.unread_letters == 0
    entry = session.journal[-1]
    assert entry.command_type == "write_letter"
    assert entry.payload == {"topic_id": "test_ask_harvest"}


def test_write_letter_reply_arrives_after_the_next_tick(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    assert session.execute(WriteLetter("test_ask_harvest")).accepted

    assert session.execute(EndTurn()).accepted

    reply = _message_by_kind(session, "test_harvest_reply")
    assert reply.status is MessageStatus.QUEUED
    assert reply.delivered_tick == 1
    view = session.player_view()
    assert view.unread_letters == 1
    letter = view.letters[0]
    assert letter.sender == registry.text("correspondent.test_senator.name")
    assert letter.category == registry.text("message_category.personal.name")
    assert letter.channel == registry.text("channel.amicitia.name")
    assert letter.status == registry.text("ui.desk.status.queued")
    assert "Благодарю за письмо" in letter.text


def test_write_letter_rejects_unknown_topics_and_missing_ap(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    before = session.state_hash()

    unknown = session.execute(WriteLetter("no_such_topic"))
    assert not unknown.accepted
    assert unknown.error is not None
    assert unknown.error.code == "unknown_letter_topic"
    assert session.state_hash() == before

    session.state.turn.ap_remaining = 0
    no_ap = session.execute(WriteLetter("test_ask_harvest"))
    assert not no_ap.accepted
    assert no_ap.error is not None
    assert no_ap.error.code == "not_enough_ap"
    assert session.state.information.facts == {}


def test_perform_action_is_phase_bound_and_queues_its_message(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)

    wrong_phase = session.execute(PerformAction("consult_rumors"))
    assert not wrong_phase.accepted
    assert wrong_phase.error is not None
    assert wrong_phase.error.code == "wrong_phase"

    _goto_personal(session)
    result = session.execute(PerformAction("consult_rumors"))

    assert result.accepted
    assert session.state.turn.ap_remaining == 2
    rumor = _message_by_kind(session, "test_harvest_rumor")
    assert rumor.status is MessageStatus.QUEUED
    assert rumor.delivered_tick == 0
    view = result.view
    assert view.unread_letters == 1
    letter = view.letters[0]
    assert letter.status == registry.text("ui.desk.status.queued")
    assert letter.category == registry.text("message_category.rumor.name")
    assert letter.channel == registry.text("channel.public_life.name")
    assert "На форуме шепчутся" in letter.text
    assert session.journal[-1].command_type == "perform_action"
    assert session.journal[-1].payload == {"action_id": "consult_rumors"}


def test_perform_action_writes_its_result_to_the_chronicle(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    _goto_personal(session)

    result = session.execute(PerformAction("consult_rumors"))

    assert result.accepted
    entry = session.state.chronicle.entries[-1]
    assert entry.event_type == "action_performed"
    assert entry.summary_key == "chronicle.action.consult_rumors"
    assert entry.data["action_id"] == "consult_rumors"
    assert entry.data["character_id"] == _actor(session)
    view = result.view
    assert view.actions[0].result == registry.text("ui.action.consult_rumors.result")
    assert view.chronicle[0].text == registry.text("chronicle.action.consult_rumors").format(
        character=view.player_name
    )


def test_perform_action_rejects_unknown_actions_and_missing_ap(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    assert session.execute(PerformAction("no_such_action")).error is not None

    _goto_personal(session)
    session.state.turn.ap_remaining = 0
    result = session.execute(PerformAction("consult_rumors"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "not_enough_ap"
    assert session.state.information.messages == ()


def test_immediate_effects_are_rejected_when_the_unread_queue_is_full(
    registry: ContentRegistry,
) -> None:
    session = _session(registry)
    actor = _actor(session)
    base = registry.message_definition("test_harvest_rumor")
    for index in range(registry.information_rules.queue_limit):
        definition = replace(base, id=f"test_filler_{index}")
        schedule_message(session.state, definition, recipient=actor, delay_ticks=0)
    deliver_due(
        session.state,
        actor_id=actor,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    assert session.state.information.unread_count(actor) == 5
    _goto_personal(session)
    before_hash = session.state_hash()
    before_claims = len(session.state.information.claims)

    result = session.execute(PerformAction("consult_rumors"))

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "queue_full"
    assert session.state_hash() == before_hash
    assert len(session.state.information.claims) == before_claims
    assert session.state.turn.ap_remaining == 3


@pytest.mark.parametrize(
    "command",
    [
        ReadMessage("msg_000001"),
        AnswerMessage("msg_000001", "thanks"),
        WriteLetter("test_ask_harvest"),
        PerformAction("consult_rumors"),
    ],
)
def test_information_commands_require_a_running_campaign(
    registry: ContentRegistry,
    command,
) -> None:
    session = _session(registry)
    last_tick = registry.calendar_info.calendar.last_tick
    session.state.tick = last_tick
    session.state.endgame.finish(last_tick)
    session.state.turn.finished = True

    result = session.execute(command)

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "campaign_finished"
