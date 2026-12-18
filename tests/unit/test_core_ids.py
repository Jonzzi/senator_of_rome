from __future__ import annotations

import pytest

from senator_of_rome.core.ids import (
    EntityKind,
    EntityRef,
    is_valid_id,
    is_valid_loc_key,
    require_loc_key,
)
from senator_of_rome.core.ids import require_id as validate_id


@pytest.mark.parametrize(
    "value",
    ["ostia", "test_province_a", "character_0001", "a1"],
)
def test_valid_identifiers(value: str) -> None:
    assert is_valid_id(value)
    assert validate_id(value) == value


@pytest.mark.parametrize(
    "value",
    ["", "Ostia", "1ostia", "ostia-latina", "ostia roma", "_ostia"],
)
def test_invalid_identifiers(value: str) -> None:
    assert not is_valid_id(value)
    with pytest.raises(ValueError):
        validate_id(value)


def test_identifier_requires_string() -> None:
    with pytest.raises(TypeError):
        validate_id(1)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value",
    [
        "name.gens_claudia.male.appius",
        "character.status.widow",
        "a.b",
    ],
)
def test_valid_localization_keys(value: str) -> None:
    assert is_valid_loc_key(value)
    assert require_loc_key(value) == value


@pytest.mark.parametrize(
    "value",
    ["", "single", "Name.upper", "name.bad-key", "name..key", ".name.key", "name.key."],
)
def test_invalid_localization_keys(value: str) -> None:
    assert not is_valid_loc_key(value)
    with pytest.raises(ValueError):
        require_loc_key(value)


def test_localization_key_requires_string() -> None:
    with pytest.raises(TypeError):
        require_loc_key(1)  # type: ignore[arg-type]


def test_entity_ref_round_trip() -> None:
    ref = EntityRef(EntityKind.PROVINCE, "test_province_a")
    assert ref.to_dict() == {"kind": "province", "id": "test_province_a"}
    assert EntityRef.from_dict(ref.to_dict()) == ref


def test_entity_ref_rejects_bad_values() -> None:
    with pytest.raises(ValueError):
        EntityRef(EntityKind.PROVINCE, "Ostia")
    with pytest.raises(TypeError):
        EntityRef("province", "ostia")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        EntityRef.from_dict({"kind": "unknown", "id": "ostia"})
    with pytest.raises(TypeError):
        EntityRef.from_dict({"kind": "province", "id": 1})
