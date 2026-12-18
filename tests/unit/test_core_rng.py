from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from senator_of_rome.core.rng import RngService, RngStreamState, derive_stream_seed
from senator_of_rome.core.serialization import canonical_json


def test_stream_seed_is_stable_golden_value() -> None:
    assert derive_stream_seed(42, "combat") == 11062081074116843334


def test_stream_seed_depends_on_name_and_context() -> None:
    base = derive_stream_seed(42, "combat")
    assert derive_stream_seed(43, "combat") != base
    assert derive_stream_seed(42, "elections") != base
    assert derive_stream_seed(42, "combat", "battle_1") != base
    assert derive_stream_seed(42, "combat", "battle_1") != derive_stream_seed(
        42, "combat", "battle_2"
    )


def test_stream_sequence_is_reproducible() -> None:
    first = RngService(42).stream("combat", "battle_1")
    second = RngService(42).stream("combat", "battle_1")
    assert [first.randint(1, 100) for _ in range(20)] == [second.randint(1, 100) for _ in range(20)]


def test_same_stream_is_returned_until_restored() -> None:
    service = RngService(42)
    stream = service.stream("combat")
    assert service.stream("combat") is stream
    assert service.stream("combat", "other") is not stream


def test_streams_are_independent() -> None:
    service = RngService(42)
    combat = [service.stream("combat").randint(1, 1000) for _ in range(5)]

    other = RngService(42)
    for _ in range(5):
        other.stream("elections").randint(1, 1000)
    assert [other.stream("combat").randint(1, 1000) for _ in range(5)] == combat


def test_snapshot_restore_continues_sequence() -> None:
    service = RngService(42)
    stream = service.stream("combat", "battle_1")
    for _ in range(10):
        stream.randint(1, 100)
    snapshot = service.snapshot()
    expected = [stream.randint(1, 100) for _ in range(10)]

    service.restore(snapshot)
    restored = service.stream("combat", "battle_1")
    assert [restored.randint(1, 100) for _ in range(10)] == expected


def test_snapshot_round_trips_through_json_and_keeps_gauss_state() -> None:
    service = RngService(7)
    stream = service.stream("seeds", "seed_1")
    _ = stream.gauss(0.0, 1.0)
    snapshot = service.snapshot()
    expected = stream.gauss(0.0, 1.0)

    encoded = canonical_json(snapshot)
    decoded = json.loads(encoded)
    service.restore(decoded)

    restored = service.stream("seeds", "seed_1")
    assert restored.gauss(0.0, 1.0) == expected


def test_snapshot_is_sorted_and_json_ready() -> None:
    service = RngService(42)
    service.stream("elections")
    service.stream("combat", "battle_2")
    service.stream("combat", "battle_1")
    names = [(record["name"], record["context"]) for record in service.snapshot()]
    assert names == [("combat", "battle_1"), ("combat", "battle_2"), ("elections", "")]
    assert all(isinstance(record["state"], list) for record in service.snapshot())
    assert "float" not in canonical_json(service.snapshot())


def test_empty_snapshot() -> None:
    assert RngService(1).snapshot() == []


def test_restore_replaces_existing_streams() -> None:
    service = RngService(42)
    service.stream("combat").randint(1, 10)
    snapshot = service.snapshot()
    service.stream("elections").randint(1, 10)
    service.restore(snapshot)
    assert [(record["name"], record["context"]) for record in service.snapshot()] == [
        ("combat", "")
    ]


def test_restore_rejects_duplicate_streams() -> None:
    service = RngService(42)
    service.stream("combat")
    records = service.snapshot()
    duplicated: list[RngStreamState] = [records[0], records[0]]
    with pytest.raises(ValueError):
        service.restore(duplicated)


@pytest.mark.parametrize(
    "mutator",
    [
        lambda record: record.update(version=2),
        lambda record: record.update(state=[]),
        lambda record: record.update(state=["not-an-int"]),
        lambda record: record.update(gauss_next=1.0),
        lambda record: record.update(gauss_next="not-a-float"),
        lambda record: record.update(name=""),
        lambda record: record.update(name="bad name"),
    ],
)
def test_restore_rejects_malformed_state(
    mutator: Callable[[dict[str, object]], None],
) -> None:
    service = RngService(42)
    service.stream("combat")
    record: dict[str, object] = dict(service.snapshot()[0])
    mutator(record)
    with pytest.raises((TypeError, ValueError)):
        service.restore([record])


@pytest.mark.parametrize("seed", [-1, True, 1.5])
def test_rng_service_rejects_invalid_seed(seed: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        RngService(seed)  # type: ignore[arg-type]


def test_stream_name_validation() -> None:
    service = RngService(42)
    with pytest.raises(ValueError):
        service.stream("")
    with pytest.raises(ValueError):
        service.stream("bad name")


def test_derived_stream_is_reproducible() -> None:
    first = RngService(42).derived("demography", "birth:marriage_1:-299")
    second = RngService(42).derived("demography", "birth:marriage_1:-299")

    assert [first.randrange(10_000) for _ in range(20)] == [
        second.randrange(10_000) for _ in range(20)
    ]


def test_derived_stream_is_fresh_on_every_call() -> None:
    service = RngService(42)
    first = service.derived("demography", "birth:marriage_1:-299")
    expected = [first.randrange(10_000) for _ in range(10)]

    second = service.derived("demography", "birth:marriage_1:-299")
    assert second is not first
    assert [second.randrange(10_000) for _ in range(10)] == expected


def test_derived_stream_depends_on_seed_name_and_context() -> None:
    def draw(seed: int, name: str, context: str) -> tuple[int, ...]:
        stream = RngService(seed).derived(name, context)
        return tuple(stream.randrange(10_000) for _ in range(5))

    base = draw(42, "demography", "marriage:char_1:1")
    assert draw(43, "demography", "marriage:char_1:1") != base
    assert draw(42, "other", "marriage:char_1:1") != base
    assert draw(42, "demography", "marriage:char_2:1") != base


def test_derived_stream_is_not_recorded_and_keeps_snapshot_stable() -> None:
    service = RngService(42)
    named = service.stream("lifecycle")
    named.randint(1, 100)
    before_snapshot = service.snapshot()
    before_state = named.getstate()

    service.derived("demography", "birth:marriage_1:-299").randrange(10_000)

    assert service.snapshot() == before_snapshot
    assert service.stream("lifecycle").getstate() == before_state
    assert [(record["name"], record["context"]) for record in service.snapshot()] == [
        ("lifecycle", "")
    ]


def test_derived_stream_does_not_create_snapshot_entries() -> None:
    service = RngService(1)
    service.derived("demography", "marriage:char_1:1").randrange(10_000)
    assert service.snapshot() == []


def test_derived_stream_validates_name_and_context() -> None:
    service = RngService(42)
    with pytest.raises(ValueError):
        service.derived("")
    with pytest.raises(ValueError):
        service.derived("bad name")
    with pytest.raises(TypeError):
        service.derived("demography", 1)  # type: ignore[arg-type]
