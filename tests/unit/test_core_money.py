from __future__ import annotations

from decimal import Decimal

import pytest

from senator_of_rome.core.money import (
    BASIS_POINTS_MAX,
    BasisPoints,
    Money,
    RoundingPolicy,
    round_ratio,
)


def test_money_arithmetic_returns_new_values() -> None:
    assert Money(10) + Money(5) == Money(15)
    assert Money(10) - Money(15) == Money(-5)
    assert -Money(10) == Money(-10)
    assert abs(Money(-10)) == Money(10)
    assert Money(10) * 3 == Money(30)
    assert 3 * Money(10) == Money(30)
    assert Money(10) // 3 == Money(3)
    assert Money.zero().is_zero


@pytest.mark.parametrize("value", [True, False, 1.0, "10", None])
def test_money_rejects_non_integer_amounts(value: object) -> None:
    with pytest.raises(TypeError):
        Money(value)  # type: ignore[arg-type]


def test_money_multiplier_rejects_bool() -> None:
    with pytest.raises(TypeError):
        _ = Money(10) * True


def test_money_division_by_zero_is_rejected() -> None:
    with pytest.raises(ZeroDivisionError):
        _ = Money(10) // 0


def test_basis_points_range() -> None:
    assert BasisPoints(0).is_zero
    assert BasisPoints(BASIS_POINTS_MAX).value == BASIS_POINTS_MAX
    with pytest.raises(ValueError):
        BasisPoints(-1)
    with pytest.raises(ValueError):
        BasisPoints(BASIS_POINTS_MAX + 1)
    with pytest.raises(TypeError):
        BasisPoints(True)  # type: ignore[arg-type]


def test_basis_points_from_percent_is_exact() -> None:
    assert BasisPoints.from_percent(2) == BasisPoints(200)
    assert BasisPoints.from_percent("2.5") == BasisPoints(250)
    assert BasisPoints.from_percent(Decimal("0.01")) == BasisPoints(1)
    with pytest.raises(ValueError):
        BasisPoints.from_percent("0.001")
    with pytest.raises(ValueError):
        BasisPoints.from_percent("north")


@pytest.mark.parametrize(
    ("numerator", "denominator", "policy", "expected"),
    [
        (5, 2, RoundingPolicy.HALF_UP, 3),
        (-5, 2, RoundingPolicy.HALF_UP, -3),
        (5, 2, RoundingPolicy.FLOOR, 2),
        (-5, 2, RoundingPolicy.FLOOR, -3),
        (5, 2, RoundingPolicy.CEILING, 3),
        (-5, 2, RoundingPolicy.CEILING, -2),
        (5, 2, RoundingPolicy.BANKERS, 2),
        (-5, 2, RoundingPolicy.BANKERS, -2),
        (7, 2, RoundingPolicy.BANKERS, 4),
        (-7, 2, RoundingPolicy.BANKERS, -4),
    ],
)
def test_round_ratio_policies(
    numerator: int,
    denominator: int,
    policy: RoundingPolicy,
    expected: int,
) -> None:
    assert round_ratio(numerator, denominator, policy) == expected


def test_round_ratio_requires_positive_denominator() -> None:
    with pytest.raises(ValueError):
        round_ratio(1, 0)
    with pytest.raises(ValueError):
        round_ratio(1, -2)
    with pytest.raises(TypeError):
        round_ratio(1.0, 2)  # type: ignore[arg-type]


def test_basis_points_apply_to_uses_rounding_policy() -> None:
    rate = BasisPoints.from_percent("2.5")
    assert rate.apply_to(100) == 3
    assert rate.apply_to(100, RoundingPolicy.FLOOR) == 2
    assert rate.apply_to(100, RoundingPolicy.BANKERS) == 2
    assert rate.apply_to(-100) == -3
    assert Money(100).apply_bp(rate) == Money(3)
