"""Acceptance checks for the canonical Wave 0 content pack."""

from __future__ import annotations

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.validation import (
    CANONICAL_ACTIONS,
    CANONICAL_CORRESPONDENTS,
    CANONICAL_INCOMING_CATEGORIES,
    CANONICAL_LETTER_TOPICS,
    CANONICAL_REPLY_LETTERS,
    CANONICAL_SYSTEM_NOTICES,
    validate_dynasties,
    validate_scenario,
    validate_wave0_information,
    validate_wave0_roster,
)
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.domain.information.messages import MessageStatus


def test_canonical_manifest_pins_wave0_versions(canonical_registry: ContentRegistry) -> None:
    assert canonical_registry.content_version == "0.2.0"
    assert canonical_registry.schema_version == 5


def test_canonical_families_have_seven_gentes_and_thirty_five_characters(
    canonical_registry: ContentRegistry,
) -> None:
    validate_dynasties(
        canonical_registry.families,
        canonical_registry.traits,
        canonical_registry.laws,
        start_year=canonical_registry.calendar.start_year,
        localization=canonical_registry.localization,
    )
    validate_wave0_roster(canonical_registry.families)

    assert len(canonical_registry.families.dynasties) == 7
    members = [
        member for dynasty in canonical_registry.families.dynasties for member in dynasty.members
    ]
    assert len(members) == 35
    assert len({member.id for member in members}) == 35


def test_canonical_gentes_have_three_men_wife_and_daughter(
    canonical_registry: ContentRegistry,
) -> None:
    for dynasty in canonical_registry.families.dynasties:
        counts = {"senator": 0, "equestrian": 0, "wife": 0, "daughter": 0, "child": 0}
        for member in dynasty.members:
            assert member.status is not None
            counts[member.status] += 1
        assert counts["senator"] + counts["equestrian"] == 3
        assert counts["wife"] == 1
        assert counts["daughter"] == 1
        assert counts["child"] == 0


def test_canonical_spouses_are_mutual_and_wives_keep_their_natal_gens(
    canonical_registry: ContentRegistry,
) -> None:
    for dynasty in canonical_registry.families.dynasties:
        members = {member.id: member for member in dynasty.members}
        for member in dynasty.members:
            if member.spouse is None:
                continue
            spouse = members[member.spouse]
            assert spouse.spouse == member.id
            assert spouse.sex != member.sex
            if member.status == "wife":
                assert member.natal_gens is not None
                assert member.natal_gens != dynasty.id


def test_canonical_characters_have_two_or_three_starting_traits(
    canonical_registry: ContentRegistry,
) -> None:
    for dynasty in canonical_registry.families.dynasties:
        for member in dynasty.members:
            assert 2 <= len(member.traits) <= 3
            assert len(set(member.traits)) == len(member.traits)


def test_canonical_text_ids_are_not_test_placeholders(
    canonical_registry: ContentRegistry,
) -> None:
    for dynasty in canonical_registry.families.dynasties:
        assert not dynasty.id.startswith("test_")
        for member in dynasty.members:
            assert not member.id.startswith("test_")
    for trait in canonical_registry.traits.traits:
        assert not trait.id.startswith("test_")
    for law in canonical_registry.laws.laws:
        assert not law.id.startswith("test_")


def test_canonical_traits_are_thirty_and_have_unique_ids(
    canonical_registry: ContentRegistry,
) -> None:
    traits = canonical_registry.traits.traits
    assert len(traits) == 30
    assert len({trait.id for trait in traits}) == 30
    assert sum(trait.kind == "positive" for trait in traits) == 12
    assert sum(trait.kind == "negative" for trait in traits) == 12
    assert sum(trait.kind == "neutral" for trait in traits) == 6


def test_canonical_offices_epithets_and_statuses_are_localized(
    canonical_registry: ContentRegistry,
) -> None:
    localization = canonical_registry.localization
    for dynasty in canonical_registry.families.dynasties:
        for member in dynasty.members:
            assert f"character.{member.id}.name" in localization
            assert f"character.status.{member.status}" in localization
            if member.office is not None:
                assert f"office.{member.office}" in localization
            for office in member.former_offices:
                assert f"office.{office}" in localization
            for epithet in member.epithets:
                assert f"epithet.{epithet}.name" in localization
            for trait in member.traits:
                assert f"trait.{trait}.name" in localization
                assert f"trait.{trait}.description" in localization
        assert f"gens.{dynasty.id}.name" in localization
        assert f"gens.{dynasty.id}.description" in localization


def test_canonical_wave0_roster_rejects_a_mechanics_fixture(
    registry: ContentRegistry,
) -> None:
    with pytest.raises(ContentError):
        validate_wave0_roster(registry.families)


def test_canonical_information_pack_passes_wave0_validation(
    canonical_registry: ContentRegistry,
) -> None:
    validate_wave0_information(
        canonical_registry.messages,
        canonical_registry.actions,
        canonical_registry.letters,
        localization=canonical_registry.localization,
    )


def test_canonical_scenario_starts_with_a_living_desk(
    canonical_registry: ContentRegistry,
) -> None:
    validate_scenario(
        canonical_registry.scenario,
        canonical_registry.map,
        localization=canonical_registry.localization,
        calendar=canonical_registry.calendar_info.calendar,
        messages=canonical_registry.messages,
    )

    state = create_campaign(canonical_registry, campaign_seed=7)
    actor = state.dynasty.active_character_id
    messages = state.information.messages_for(actor)
    queued = [message for message in messages if message.status is MessageStatus.QUEUED]
    scheduled = [message for message in messages if message.status is MessageStatus.SCHEDULED]

    assert [message.kind for message in queued] == [
        "senate_summons",
        "battle_victory_report",
        "steward_report",
        "friend_debt_plea",
        "scandal_rumor",
    ]
    assert [(message.kind, message.deliver_tick) for message in scheduled] == [
        ("province_money_request", 2),
        ("political_threat", 3),
        ("slave_revolt", 4),
    ]
    assert state.information.unread_count(actor) == 5


def test_canonical_start_messages_are_deterministic(
    canonical_registry: ContentRegistry,
) -> None:
    first = create_campaign(canonical_registry, campaign_seed=42)
    second = create_campaign(canonical_registry, campaign_seed=42)

    assert first == second
    assert state_hash(first) == state_hash(second)


def test_canonical_messages_are_twenty_incoming_ten_replies_two_notices(
    canonical_registry: ContentRegistry,
) -> None:
    messages = canonical_registry.messages.messages
    ids = {message.id for message in messages}
    assert len(messages) == 32
    assert len(ids) == 32

    incoming = ids & set(CANONICAL_INCOMING_CATEGORIES)
    replies = ids & set(CANONICAL_REPLY_LETTERS)
    notices = ids & set(CANONICAL_SYSTEM_NOTICES)
    assert len(incoming) == 20
    assert len(replies) == 10
    assert len(notices) == 2
    assert incoming | replies | notices == ids

    by_id = {message.id: message for message in messages}
    for message_id, category in CANONICAL_INCOMING_CATEGORIES.items():
        assert by_id[message_id].category == category
        assert by_id[message_id].delivery in {"letter", "rumor", "personal", "public"}
    for message_id in CANONICAL_REPLY_LETTERS:
        assert by_id[message_id].replies == ()


def test_canonical_incoming_messages_have_sixty_reply_options(
    canonical_registry: ContentRegistry,
) -> None:
    by_id = {message.id: message for message in canonical_registry.messages.messages}
    replies = [
        reply for message_id in CANONICAL_INCOMING_CATEGORIES for reply in by_id[message_id].replies
    ]
    assert len(replies) == 60
    assert all(by_id[message_id].replies for message_id in CANONICAL_INCOMING_CATEGORIES)
    assert all(len(by_id[message_id].replies) == 3 for message_id in CANONICAL_INCOMING_CATEGORIES)


def test_canonical_reply_letters_sender_matches_topic_recipient(
    canonical_registry: ContentRegistry,
) -> None:
    by_id = {message.id: message for message in canonical_registry.messages.messages}
    topics = {topic.id: topic for topic in canonical_registry.letters.topics}
    assert set(topics) == set(CANONICAL_LETTER_TOPICS)
    for topic_id, (recipient, reply_id, delay) in CANONICAL_LETTER_TOPICS.items():
        topic = topics[topic_id]
        assert topic.recipient == recipient
        assert topic.reply_message == reply_id
        assert topic.reply_delay_ticks == delay
        assert topic.cost_ap == 1
        assert by_id[reply_id].sender == recipient


def test_canonical_system_notices_come_from_estate_steward(
    canonical_registry: ContentRegistry,
) -> None:
    by_id = {message.id: message for message in canonical_registry.messages.messages}
    for message_id, sender in CANONICAL_SYSTEM_NOTICES.items():
        message = by_id[message_id]
        assert message.sender == sender
        assert message.delivery == "letter"
    assert by_id["rivalry_notice"].claim.truth == "partial"
    assert by_id["kin_death_notice"].claim.truth == "true"


def test_canonical_actions_and_topics_are_five_and_ten(
    canonical_registry: ContentRegistry,
) -> None:
    actions = {action.id: action for action in canonical_registry.actions.actions}
    assert len(actions) == 5
    assert set(actions) == set(CANONICAL_ACTIONS)
    for action_id, (phase, fact_kind) in CANONICAL_ACTIONS.items():
        action = actions[action_id]
        assert action.phase == phase
        assert action.cost_ap == 1
        assert len(action.effects) == 1
        assert action.effects[0].type == "create_fact"
        assert action.effects[0].kind == fact_kind
    assert len(canonical_registry.letters.topics) == 10


def test_canonical_correspondents_are_localized(
    canonical_registry: ContentRegistry,
) -> None:
    localization = canonical_registry.localization
    assert len(CANONICAL_CORRESPONDENTS) == 16
    for correspondent in CANONICAL_CORRESPONDENTS:
        assert f"correspondent.{correspondent}.name" in localization


def test_canonical_information_validation_rejects_a_mechanics_fixture(
    registry: ContentRegistry,
) -> None:
    with pytest.raises(ContentError):
        validate_wave0_information(
            registry.messages,
            registry.actions,
            registry.letters,
            localization=registry.localization,
        )


def test_each_canonical_gens_can_start_a_campaign(
    canonical_registry: ContentRegistry,
) -> None:
    campaign_ids = set()
    for dynasty in canonical_registry.families.dynasties:
        state = create_campaign(
            canonical_registry,
            campaign_seed=7,
            dynasty_id=dynasty.id,
        )
        assert state.dynasty.active_gens.id == dynasty.id
        active = state.dynasty.active_character
        assert active.id == dynasty.start_character
        assert active.gens_id == dynasty.id
        assert state.turn.ap_total == 3
        assert state.turn.ap_remaining == 3
        assert not state.endgame.is_finished
        campaign_ids.add(state.meta.campaign_id)
    assert len(campaign_ids) == 7
