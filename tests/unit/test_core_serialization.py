from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

import pytest

from senator_of_rome.core.serialization import (
    STATE_HASH_PREFIX,
    CanonicalJsonError,
    canonical_json,
    canonical_json_bytes,
    state_digest,
    state_hash,
    to_jsonable,
)


class Era(Enum):
    BC = "bc"
    AD = "ad"


@dataclass(frozen=True)
class SampleState:
    campaign_id: str
    year: int
    era: Era
    ticks: tuple[int, ...]
    labels: dict[str, str]


def test_canonical_json_is_compact_sorted_and_unicode_preserving() -> None:
    assert canonical_json({"b": 2, "a": 1}) == '{"a":1,"b":2}'
    assert canonical_json({"name": "Рим"}) == '{"name":"Рим"}'
    assert canonical_json([3, 1, 2]) == "[3,1,2]"
    assert canonical_json_bytes({"a": 1}) == b'{"a":1}'


def test_canonical_json_handles_dataclasses_enums_and_tuples() -> None:
    state = SampleState(
        campaign_id="cmp_0001",
        year=-300,
        era=Era.BC,
        ticks=(0, 1, 2),
        labels={"a": "первый"},
    )
    assert canonical_json(state) == (
        '{"campaign_id":"cmp_0001","era":"bc","labels":{"a":"первый"},"ticks":[0,1,2],"year":-300}'
    )
    assert to_jsonable(state) == {
        "campaign_id": "cmp_0001",
        "year": -300,
        "era": "bc",
        "ticks": [0, 1, 2],
        "labels": {"a": "первый"},
    }


def test_canonical_json_rejects_floats_and_decimals() -> None:
    with pytest.raises(CanonicalJsonError):
        canonical_json({"value": 1.0})
    with pytest.raises(CanonicalJsonError):
        canonical_json({"value": Decimal("1.5")})
    with pytest.raises(CanonicalJsonError):
        canonical_json({"nested": [1, {"value": 0.5}]})


def test_canonical_json_rejects_unordered_and_unsupported_values() -> None:
    with pytest.raises(CanonicalJsonError):
        canonical_json({"values": {1, 2}})
    with pytest.raises(CanonicalJsonError):
        canonical_json({1: "one"})
    with pytest.raises(CanonicalJsonError):
        canonical_json({"value": b"bytes"})


def test_state_hash_is_stable_and_order_independent() -> None:
    first = state_hash({"b": 2, "a": 1})
    second = state_hash({"a": 1, "b": 2})
    assert first == second
    assert (
        first
        == f"{STATE_HASH_PREFIX}43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777"
    )
    assert (
        state_digest({"a": 1}) == "015abd7f5cc57a2dd94b7590f04ad8084273905ee33ec5cebeae62276a97f862"
    )


def test_state_hash_changes_with_state() -> None:
    assert state_hash({"a": 1}) != state_hash({"a": 2})


def test_bool_and_none_are_allowed() -> None:
    assert canonical_json({"a": None, "b": True}) == '{"a":null,"b":true}'
