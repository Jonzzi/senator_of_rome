from __future__ import annotations

import copy
import json
from dataclasses import replace

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.character import CharacterStatus
from senator_of_rome.domain.dynasty.marriage import MarriageStatus
from senator_of_rome.infrastructure.persistence.state_codec import (
    StateDecodeError,
    decode_state,
    encode_state,
)


def test_state_codec_roundtrip_preserves_everything(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    encoded = encode_state(state)

    json.dumps(encoded, allow_nan=False)
    decoded = decode_state(copy.deepcopy(encoded))

    assert decoded == state
    assert state_hash(decoded) == state_hash(state)


def test_state_codec_roundtrips_a_finished_campaign(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    last_tick = registry.calendar_info.calendar.last_tick
    state.tick = last_tick
    state.turn.finished = True
    state.endgame.finish(last_tick)

    decoded = decode_state(encode_state(state))

    assert decoded == state
    assert decoded.endgame.is_finished
    assert decoded.endgame.finished_tick == last_tick
    assert state_hash(decoded) == state_hash(state)


def test_state_codec_rejects_inconsistent_endgame(registry: ContentRegistry) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    encoded["endgame"] = {"status": "running", "finished_tick": 5, "reason": None}

    with pytest.raises(StateDecodeError, match=r"endgame\.finished_tick"):
        decode_state(encoded)


def test_state_codec_rejects_finished_endgame_without_finished_turn(
    registry: ContentRegistry,
) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    encoded["endgame"] = {
        "status": "finished",
        "finished_tick": 5,
        "reason": "campaign_end",
    }

    with pytest.raises(StateDecodeError, match="must agree"):
        decode_state(encoded)


def test_state_codec_rejects_missing_sections(registry: ContentRegistry) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    del encoded["meta"]

    with pytest.raises(StateDecodeError, match=r"state\.meta"):
        decode_state(encoded)


def test_state_codec_rejects_unknown_phase(registry: ContentRegistry) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    turn = encoded["turn"]
    assert isinstance(turn, dict)
    turn["phase"] = "bogus"

    with pytest.raises(StateDecodeError):
        decode_state(encoded)


def test_state_codec_rejects_wrong_collection_shape(registry: ContentRegistry) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    world = encoded["world"]
    assert isinstance(world, dict)
    world["controllers"] = []

    with pytest.raises(StateDecodeError, match=r"state\.world\.controllers"):
        decode_state(encoded)


def test_state_codec_rejects_floats_in_rng_state(registry: ContentRegistry) -> None:
    encoded = encode_state(create_campaign(registry, campaign_seed=7))
    encoded["rng_streams"] = [
        {
            "name": "events",
            "context": "",
            "version": 3,
            "state": [1.5],
            "gauss_next": None,
        }
    ]

    with pytest.raises(StateDecodeError, match=r"rng_streams\[0\]\.state\[0\]"):
        decode_state(encoded)


def test_state_codec_roundtrips_canonical_marriages_name_keys_and_widows(
    canonical_registry: ContentRegistry,
) -> None:
    state = create_campaign(canonical_registry, campaign_seed=7)
    appius = state.dynasty.character("char_appius_claudius_caecus")
    state.dynasty.replace_character(replace(appius, name_key="name.gens_claudia.male.appius"))
    ended = state.dynasty.end_marriage("marriage_2", Tick(10))
    assert ended.status is MarriageStatus.WIDOWED
    assert ended.end_tick == 10

    encoded = encode_state(state)
    json.dumps(encoded, allow_nan=False)
    decoded = decode_state(copy.deepcopy(encoded))

    assert decoded == state
    assert state_hash(decoded) == state_hash(state)
    assert decoded.dynasty.marriage("marriage_2") == ended
    assert decoded.dynasty.character("char_fabia_claudia").status is CharacterStatus.WIDOW
    assert decoded.dynasty.character("char_fabia_claudia").spouse_id is None
    assert decoded.dynasty.character("char_appius_claudius_caecus").spouse_id is None
    assert decoded.dynasty.character("char_appius_claudius_caecus").name_key == (
        "name.gens_claudia.male.appius"
    )
    assert decoded.dynasty.sequences == {"marriage": 7}


def test_state_codec_requires_marriages_and_sequences(
    canonical_registry: ContentRegistry,
) -> None:
    original = encode_state(create_campaign(canonical_registry, campaign_seed=7))

    encoded = copy.deepcopy(original)
    dynasty = encoded["dynasty"]
    assert isinstance(dynasty, dict)
    del dynasty["marriages"]
    with pytest.raises(StateDecodeError, match=r"state\.dynasty\.marriages: missing"):
        decode_state(encoded)

    encoded = copy.deepcopy(original)
    dynasty = encoded["dynasty"]
    assert isinstance(dynasty, dict)
    del dynasty["sequences"]
    with pytest.raises(StateDecodeError, match=r"state\.dynasty\.sequences: missing"):
        decode_state(encoded)


def test_state_codec_requires_character_name_key(
    canonical_registry: ContentRegistry,
) -> None:
    encoded = encode_state(create_campaign(canonical_registry, campaign_seed=7))
    dynasty = encoded["dynasty"]
    assert isinstance(dynasty, dict)
    characters = dynasty["characters"]
    assert isinstance(characters, dict)
    character = characters["char_appius_claudius_caecus"]
    assert isinstance(character, dict)
    del character["name_key"]

    with pytest.raises(
        StateDecodeError,
        match=r"state\.dynasty\.characters\[char_appius_claudius_caecus\]\.name_key: missing",
    ):
        decode_state(encoded)


def test_state_codec_rejects_unknown_marriage_status(
    canonical_registry: ContentRegistry,
) -> None:
    encoded = encode_state(create_campaign(canonical_registry, campaign_seed=7))
    dynasty = encoded["dynasty"]
    assert isinstance(dynasty, dict)
    marriages = dynasty["marriages"]
    assert isinstance(marriages, dict)
    marriage = marriages["marriage_1"]
    assert isinstance(marriage, dict)
    marriage["status"] = "divorced"

    with pytest.raises(StateDecodeError):
        decode_state(encoded)
