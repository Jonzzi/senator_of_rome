from __future__ import annotations

import copy
import json

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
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
