from __future__ import annotations

import json

from senator_of_rome.core.rng import RngService
from senator_of_rome.core.serialization import canonical_json, state_hash


def _advance(state: dict[str, object], rng: RngService, turns: int) -> None:
    raw_tick = state["tick"]
    if not isinstance(raw_tick, int):
        raise TypeError("tick must be an int")
    tick = raw_tick
    for _ in range(turns):
        tick += 24
        rng.stream("events", f"tick:{tick}").randint(1, 6)
    state["tick"] = tick
    state["rng"] = rng.snapshot()


def _run(seed: int, turns: int) -> tuple[dict[str, object], str]:
    rng = RngService(seed)
    state: dict[str, object] = {"campaign_seed": seed, "tick": 0, "rng": rng.snapshot()}
    _advance(state, rng, turns)
    return state, state_hash(state)


def test_same_seed_and_commands_produce_same_hash() -> None:
    first_state, first_hash = _run(42, 25)
    second_state, second_hash = _run(42, 25)
    assert first_state == second_state
    assert first_hash == second_hash
    assert first_hash.startswith("sha256:")


def test_different_seed_produces_different_hash() -> None:
    _, first_hash = _run(42, 10)
    _, second_hash = _run(43, 10)
    assert first_hash != second_hash


def test_save_load_continues_with_same_hash() -> None:
    rng = RngService(2026)
    state: dict[str, object] = {"campaign_seed": 2026, "tick": 0}
    _advance(state, rng, 12)
    saved_state = json.loads(canonical_json(state))

    _advance(state, rng, 12)
    uninterrupted_hash = state_hash(state)

    loaded_rng = RngService(2026)
    loaded_rng.restore(saved_state["rng"])
    loaded_state: dict[str, object] = {
        "campaign_seed": saved_state["campaign_seed"],
        "tick": saved_state["tick"],
        "rng": loaded_rng.snapshot(),
    }
    assert loaded_state == saved_state
    _advance(loaded_state, loaded_rng, 12)

    assert loaded_state == state
    assert state_hash(loaded_state) == uninterrupted_hash
