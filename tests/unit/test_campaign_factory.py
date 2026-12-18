from __future__ import annotations

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import derive_campaign_id
from senator_of_rome.domain.dynasty.character import CharacterStatus
from senator_of_rome.domain.dynasty.marriage import MarriageStatus
from senator_of_rome.domain.time.turn import Phase


def test_new_campaign_is_built_from_content(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)

    assert state.meta.campaign_id == derive_campaign_id(
        7,
        "start_300bc",
        "0.1.0",
        variant="test_gens_valeria:test_char_manius",
    )
    assert state.meta.campaign_seed == 7
    assert state.meta.scenario_id == "start_300bc"
    assert state.meta.content_version == "0.1.0"
    assert state.meta.schema_version == 6
    assert state.meta.created_tick == 0

    assert state.tick == 0
    assert state.turn.index == 0
    assert state.turn.phase is Phase.LETTERS
    assert state.turn.ap_total == 3
    assert state.turn.ap_remaining == 3
    assert state.turn.span_ticks == 1
    assert not state.turn.finished

    assert len(state.world.controllers) == 61
    assert len(state.world.contested) == 7
    assert state.world.controllers["latium"] == "rome"
    assert state.world.contested == tuple(sorted(state.world.contested))

    active = state.dynasty.active_character
    assert active.id == "test_char_manius"
    assert active.gens_id == "test_gens_valeria"
    assert active.age_at(-300) == 40
    assert state.dynasty.active_gens.succession_law == "agnatic_primogeniture"
    assert state.dynasty.wills == {}
    assert state.dynasty.rivalries == {}

    knowledge = state.information.for_actor(state.dynasty.active_character_id)
    assert len(knowledge.known_provinces) == 61
    assert knowledge.perceived_owners == state.world.controllers
    assert knowledge.contested == state.world.contested

    assert state.rng_streams == ()
    assert state.obligations.entries == ()
    assert state.chronicle.entries == ()
    assert not state.endgame.is_finished
    assert state.endgame.finished_tick is None


def test_campaign_id_depends_on_seed_scenario_and_content() -> None:
    first = derive_campaign_id(7, "start_300bc", "0.1.0")
    same = derive_campaign_id(7, "start_300bc", "0.1.0")
    other_seed = derive_campaign_id(8, "start_300bc", "0.1.0")
    other_scenario = derive_campaign_id(7, "other", "0.1.0")
    other_content = derive_campaign_id(7, "start_300bc", "0.2.0")

    assert first == same
    assert len({first, other_seed, other_scenario, other_content}) == 4
    assert first.startswith("campaign_")


def test_campaign_seed_must_be_non_negative(registry: ContentRegistry) -> None:
    with pytest.raises(ValueError):
        create_campaign(registry, campaign_seed=-1)


def test_campaign_can_start_with_a_chosen_dynasty_and_character(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(
        registry,
        campaign_seed=7,
        dynasty_id="test_gens_cornelia",
        character_id="test_char_gnaeus",
    )

    assert state.dynasty.active_character_id == "test_char_gnaeus"
    assert state.dynasty.active_gens.id == "test_gens_cornelia"
    assert state.meta.campaign_id == derive_campaign_id(
        7,
        "start_300bc",
        "0.1.0",
        variant="test_gens_cornelia:test_char_gnaeus",
    )
    assert state.information.for_actor("test_char_gnaeus").known_provinces
    assert state.turn.ap_total == 3

    with pytest.raises(ValueError):
        create_campaign(
            registry,
            campaign_seed=7,
            dynasty_id="test_gens_cornelia",
            character_id="test_char_manius",
        )


def test_fixture_campaign_instantiates_every_gens_without_starting_marriages(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)

    assert list(state.dynasty.gens) == ["test_gens_valeria", "test_gens_cornelia"]
    assert len(state.dynasty.characters) == 14
    assert state.dynasty.marriages == {}
    assert state.dynasty.sequences == {}
    assert all(
        sum(1 for member in state.dynasty.members_of(gens_id) if member.head_of_gens) == 1
        for gens_id in state.dynasty.gens
    )


def test_canonical_campaign_builds_all_seven_gentes_and_starting_marriages(
    canonical_registry: ContentRegistry,
) -> None:
    state = create_campaign(canonical_registry, campaign_seed=7)

    assert len(state.dynasty.gens) == 7
    assert len(state.dynasty.characters) == 35
    assert state.meta.created_tick == 0
    assert state.tick == 0
    assert sorted(state.dynasty.marriages) == [f"marriage_{index}" for index in range(1, 8)]
    assert state.dynasty.sequences == {"marriage": 7}

    for gens_id in state.dynasty.gens:
        heads = [member.id for member in state.dynasty.members_of(gens_id) if member.head_of_gens]
        assert len(heads) == 1

    for marriage in state.dynasty.marriages.values():
        husband = state.dynasty.character(marriage.husband_id)
        wife = state.dynasty.character(marriage.wife_id)
        assert marriage.status is MarriageStatus.ACTIVE
        assert marriage.start_tick == 0
        assert husband.sex.value == "male"
        assert wife.sex.value == "female"
        assert husband.gens_id == wife.gens_id
        assert husband.spouse_id == wife.id
        assert wife.spouse_id == husband.id
        assert wife.status is CharacterStatus.WIFE
        assert wife.natal_gens_id is not None
        assert wife.natal_gens_id != wife.gens_id
        assert state.dynasty.active_marriage_of(husband.id) is marriage
        assert state.dynasty.active_marriage_of(wife.id) is marriage


def test_canonical_dynasty_selection_keeps_all_gentes_in_state(
    canonical_registry: ContentRegistry,
) -> None:
    default_state = create_campaign(canonical_registry, campaign_seed=7)
    selected = create_campaign(
        canonical_registry,
        campaign_seed=7,
        dynasty_id="gens_cornelia",
        character_id="char_lucius_cornelius_scipio_barbatus",
    )

    assert selected.dynasty.active_character_id == "char_lucius_cornelius_scipio_barbatus"
    assert selected.dynasty.active_gens.id == "gens_cornelia"
    assert list(selected.dynasty.gens) == list(default_state.dynasty.gens)
    assert len(selected.dynasty.gens) == 7
    assert set(selected.dynasty.characters) == set(default_state.dynasty.characters)
    assert selected.dynasty.marriages == default_state.dynasty.marriages
    assert selected.dynasty.sequences == {"marriage": 7}
