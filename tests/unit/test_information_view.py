from __future__ import annotations

from dataclasses import fields

from senator_of_rome.application.commands import AdvancePhase, WriteLetter
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.views.player_view import LetterView
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.time.turn import Phase


def test_fresh_view_has_no_letters_and_only_localized_topics(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)

    view = session.player_view()

    assert view.letters == ()
    assert view.actions == ()
    assert view.unread_letters == 0
    topic = next(topic for topic in view.letter_topics if topic.id == "test_ask_harvest")
    assert topic.name == registry.text("letter_topic.test_ask_harvest.name")
    assert topic.description == registry.text("letter_topic.test_ask_harvest.description")
    assert topic.recipient == registry.text("correspondent.test_senator.name")
    assert topic.cost_ap == 1
    assert topic.enabled


def test_actions_appear_only_in_their_phase_and_follow_ap(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    for _ in range(4):
        assert session.execute(AdvancePhase()).accepted
    assert session.state.turn.phase is Phase.PERSONAL

    view = session.player_view()

    assert len(view.actions) == 1
    action = view.actions[0]
    assert action.id == "consult_rumors"
    assert action.name == registry.text("action.consult_rumors.name")
    assert action.description == registry.text("action.consult_rumors.description")
    assert action.cost_ap == 1
    assert action.enabled

    session.state.turn.ap_remaining = 0
    disabled = session.player_view()
    assert not disabled.actions[0].enabled
    assert not disabled.letter_topics[0].enabled


def test_scheduled_and_lost_letters_are_not_visible(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    assert session.execute(WriteLetter("test_ask_harvest")).accepted

    scheduled_view = session.player_view()
    assert scheduled_view.letters == ()
    assert scheduled_view.unread_letters == 0

    reply = next(
        message
        for message in session.state.information.messages
        if message.kind == "test_harvest_reply"
    )
    session.state.information.mark_lost(reply.id)

    lost_view = session.player_view()
    assert lost_view.letters == ()
    assert lost_view.unread_letters == 0


def test_letter_view_has_no_truth_layer_fields(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    session.player_view()

    names = {field.name for field in fields(LetterView)}
    assert names == {
        "id",
        "sender",
        "category",
        "channel",
        "text",
        "status",
        "unread",
        "can_read",
        "replies",
        "can_archive",
        "archived",
    }
    assert "claim_ids" not in names
    assert "fact_id" not in names
