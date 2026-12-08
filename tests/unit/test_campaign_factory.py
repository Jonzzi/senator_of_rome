from __future__ import annotations

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import derive_campaign_id
from senator_of_rome.domain.time.turn import Phase


def test_new_campaign_is_built_from_content(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)

    assert state.meta.campaign_id == derive_campaign_id(7, "start_300bc", "0.1.0")
    assert state.meta.campaign_seed == 7
    assert state.meta.scenario_id == "start_300bc"
    assert state.meta.content_version == "0.1.0"
    assert state.meta.schema_version == 2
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

    player = state.dynasty.player
    assert player.actor_id == "player"
    assert player.gens_id is None
    assert player.character_id is None

    knowledge = state.information.for_actor(player.actor_id)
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
