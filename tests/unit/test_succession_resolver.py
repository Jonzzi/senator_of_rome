from __future__ import annotations

from dataclasses import replace

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.application.resolvers.succession import (
    BYPASSED_REASON_KEY,
    apply_death,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import BeliefId, ClaimId
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.character import Personality
from senator_of_rome.domain.dynasty.will import Will
from senator_of_rome.domain.endgame.state import EndgameReason
from senator_of_rome.domain.information import Confidence
from senator_of_rome.domain.information.archive import ArchiveKind
from senator_of_rome.domain.information.beliefs import Belief


def _deliver_report(state, registry: ContentRegistry) -> str:  # type: ignore[no-untyped-def]
    actor = state.dynasty.active_character_id
    message = schedule_message(
        state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=0,
    )
    deliver_due(
        state,
        actor_id=actor,
        tick=state.tick,
        rules=registry.information_rules,
    )
    return message.id


def test_active_death_transfers_the_campaign_and_the_map_only(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    predecessor = state.dynasty.active_character_id
    predecessor_map = state.information.for_actor(predecessor)
    message_id = _deliver_report(state, registry)
    message = state.information.message(message_id)
    state.information.add_belief(
        Belief(
            id=BeliefId("belief_000001"),
            actor_id=predecessor,
            claim_id=ClaimId(message.claim_ids[0]),
            confidence=Confidence.HIGH,
            learned_tick=state.tick,
        )
    )
    assert state.information.beliefs_for(predecessor)

    outcome = apply_death(
        state,
        predecessor,
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    assert outcome.was_active
    assert outcome.active_changed
    assert outcome.heir_id == "test_char_marcus"
    assert not outcome.gens_extinct
    assert state.dynasty.active_character_id == "test_char_marcus"
    assert not state.dynasty.character(predecessor).alive
    assert state.dynasty.character(predecessor).death_tick == state.tick
    heir_map = state.information.for_actor("test_char_marcus")
    assert heir_map.known_provinces == predecessor_map.known_provinces
    assert heir_map.perceived_owners == predecessor_map.perceived_owners
    assert state.information.beliefs_for("test_char_marcus") == ()
    assert state.information.beliefs_for(predecessor)
    records = [
        entry
        for entry in state.information.archives_for(state.dynasty.active_gens.id)
        if entry.kind is ArchiveKind.RECORD
    ]
    assert len(records) == 1
    event_types = [entry.event_type for entry in state.chronicle.entries]
    assert "character_died" in event_types
    assert "succession" in event_types
    assert any(fact.kind == "succession" for fact in state.information.facts.values())


def test_non_active_death_is_reported_by_letter(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    active_before = state.dynasty.active_character_id

    outcome = apply_death(
        state,
        "test_char_servius",
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    assert not outcome.was_active
    assert not outcome.active_changed
    assert outcome.heir_id is None
    assert state.dynasty.active_character_id == active_before
    assert not state.dynasty.character("test_char_servius").alive
    notices = [
        message for message in state.information.messages if message.kind == "kin_death_notice"
    ]
    assert len(notices) == 1
    assert notices[0].recipient == active_before
    assert state.information.beliefs_for(active_before) == ()


def test_death_of_the_last_living_member_ends_the_gens(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    active = state.dynasty.active_character_id
    for character in list(state.dynasty.characters.values()):
        if character.alive and character.id != active:
            state.dynasty.mark_dead(character.id, state.tick)

    outcome = apply_death(
        state,
        active,
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    assert outcome.was_active
    assert outcome.gens_extinct
    assert outcome.heir_id is None
    assert not outcome.active_changed
    assert state.endgame.is_finished
    assert state.endgame.is_extinct
    assert state.endgame.reason is EndgameReason.GENS_EXTINCT
    assert state.endgame.finished_tick == state.tick
    assert state.dynasty.active_character_id == active
    assert [entry.event_type for entry in state.chronicle.entries][-1] == "gens_extinct"


def test_will_bypassing_the_law_heir_creates_a_rivalry(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    active = state.dynasty.active_character_id
    marcus = state.dynasty.character("test_char_marcus")
    state.dynasty.replace_character(
        replace(
            marcus,
            personality=Personality(ambition=100, loyalty=0, bond=0),
        )
    )
    state.dynasty.set_will(
        Will(
            id="will_test_char_manius",
            testator_id=active,
            heir_id="test_char_gaius",
            written_tick=state.tick,
        )
    )

    outcome = apply_death(
        state,
        active,
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    assert outcome.active_changed
    assert state.dynasty.active_character_id == "test_char_gaius"
    rivalries = state.dynasty.rivalries_of("test_char_marcus")
    assert len(rivalries) == 1
    rivalry = rivalries[0]
    assert rivalry.against_id == "test_char_gaius"
    assert rivalry.reason_key == BYPASSED_REASON_KEY
    assert rivalry.resentment >= registry.dynasty_rules.succession.rivalry_threshold
    notices = [
        message for message in state.information.messages if message.kind == "rivalry_notice"
    ]
    assert len(notices) == 1
    assert notices[0].recipient == "test_char_gaius"
    succession = next(
        entry for entry in state.chronicle.entries if entry.event_type == "succession"
    )
    assert succession.data["via_will"] is True


def test_repeated_death_notice_is_a_no_op(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    active = state.dynasty.active_character_id
    apply_death(
        state,
        active,
        tick=Tick(0),
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )
    before = state.information.archives_for(state.dynasty.active_gens.id)

    outcome = apply_death(
        state,
        active,
        tick=Tick(1),
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    assert not outcome.active_changed
    assert not outcome.heir_id
    assert not outcome.gens_extinct
    assert state.information.archives_for(state.dynasty.active_gens.id) == before
