"""Money, basis points and centralized rounding.

All persisted game values are integers. Money is stored as whole denarii and
probabilities/percentages as basis points (0..10000). Floating point is not
accepted by these value objects.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from senator_of_rome.core._validation import require_int

BASIS_POINTS_MAX = 10_000
BASIS_POINTS_PER_PERCENT = 100


class RoundingPolicy(StrEnum):
    """Centralized rounding rules for integer ratios and money."""

    HALF_UP = "half_up"
    FLOOR = "floor"
    CEILING = "ceiling"
    BANKERS = "bankers"


def round_ratio(
    numerator: int,
    denominator: int,
    policy: RoundingPolicy = RoundingPolicy.HALF_UP,
) -> int:
    """Round ``numerator / denominator`` to an integer.

    ``HALF_UP`` rounds ties away from zero, matching the project's default for
    positive values. ``BANKERS`` rounds ties to the nearest even integer.
    """
    value = require_int(numerator, field="numerator")
    divisor = require_int(denominator, field="denominator")
    if divisor <= 0:
        raise ValueError("denominator must be positive")
    if not isinstance(policy, RoundingPolicy):
        raise TypeError(f"policy must be a RoundingPolicy, got {type(policy).__name__}")

    if policy is RoundingPolicy.FLOOR:
        return value // divisor
    if policy is RoundingPolicy.CEILING:
        return -((-value) // divisor)

    if policy is RoundingPolicy.HALF_UP:
        quotient, remainder = divmod(abs(value), divisor)
        if remainder * 2 >= divisor:
            quotient += 1
        return quotient if value >= 0 else -quotient

    quotient, remainder = divmod(value, divisor)
    doubled = remainder * 2
    if doubled > divisor or (doubled == divisor and quotient % 2 != 0):
        quotient += 1
    return quotient


@dataclass(frozen=True, slots=True, order=True)
class BasisPoints:
    """Integer value in the inclusive range ``0..10000``."""

    value: int

    def __post_init__(self) -> None:
        amount = require_int(self.value, field="value")
        if not 0 <= amount <= BASIS_POINTS_MAX:
            raise ValueError(f"basis points must be in 0..{BASIS_POINTS_MAX}, got {amount}")

    @classmethod
    def from_percent(cls, percent: int | str | Decimal) -> BasisPoints:
        """Convert a percentage to basis points without using binary floats."""
        if isinstance(percent, bool):
            raise TypeError("percent must not be bool")
        if isinstance(percent, (int, str)):
            try:
                value = Decimal(percent)
            except InvalidOperation as error:
                raise ValueError(f"percent is not a valid number: {percent!r}") from error
        elif isinstance(percent, Decimal):
            value = percent
        else:
            raise TypeError(f"percent must be int, str or Decimal, got {type(percent).__name__}")
        if not value.is_finite():
            raise ValueError("percent must be finite")
        scaled = value * BASIS_POINTS_PER_PERCENT
        if scaled != scaled.to_integral_value():
            raise ValueError(f"percent {percent!r} cannot be represented exactly in basis points")
        return cls(int(scaled))

    @property
    def is_zero(self) -> bool:
        """Return whether this is a zero value."""
        return self.value == 0

    def apply_to(self, amount: int, policy: RoundingPolicy = RoundingPolicy.HALF_UP) -> int:
        """Apply this rate to an integer amount using the requested rounding."""
        value = require_int(amount, field="amount")
        return round_ratio(value * self.value, BASIS_POINTS_MAX, policy)


@dataclass(frozen=True, slots=True, order=True)
class Money:
    """Amount in whole denarii. Negative values represent debt."""

    denarii: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "denarii", require_int(self.denarii, field="denarii"))

    @classmethod
    def zero(cls) -> Money:
        """Return a zero amount."""
        return cls(0)

    @property
    def is_zero(self) -> bool:
        """Return whether this amount is zero."""
        return self.denarii == 0

    def __add__(self, other: Money) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        return Money(self.denarii + other.denarii)

    def __sub__(self, other: Money) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        return Money(self.denarii - other.denarii)

    def __neg__(self) -> Money:
        return Money(-self.denarii)

    def __abs__(self) -> Money:
        return Money(abs(self.denarii))

    def __mul__(self, factor: int) -> Money:
        return Money(self.denarii * require_int(factor, field="factor"))

    def __rmul__(self, factor: int) -> Money:
        return self.__mul__(factor)

    def __floordiv__(self, divisor: int) -> Money:
        value = require_int(divisor, field="divisor")
        if value == 0:
            raise ZeroDivisionError("divisor must not be zero")
        return Money(self.denarii // value)

    def apply_bp(
        self,
        rate: BasisPoints,
        policy: RoundingPolicy = RoundingPolicy.HALF_UP,
    ) -> Money:
        """Apply a basis-point rate to this amount."""
        return Money(rate.apply_to(self.denarii, policy))
