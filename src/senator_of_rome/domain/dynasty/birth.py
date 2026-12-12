"""Birth dates and age arithmetic for characters.

The campaign calendar stores BC years as negative and AD years as positive,
without a year zero. ``BirthDate`` keeps the same convention so an age can be
computed without the calendar, including across the BC/AD boundary.
"""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.time import HALVES_PER_MONTH, MONTHS_PER_YEAR


@dataclass(frozen=True, slots=True)
class BirthDate:
    """A character's birth year, month and half-month."""

    year: int
    month: int = 1
    half: int = 0

    def __post_init__(self) -> None:
        year = require_int(self.year, field="birth.year")
        month = require_int(self.month, field="birth.month")
        half = require_int(self.half, field="birth.half")
        if year == 0:
            raise ValueError("birth.year zero does not exist")
        if not 1 <= month <= MONTHS_PER_YEAR:
            raise ValueError(f"birth.month must be in 1..{MONTHS_PER_YEAR}, got {month}")
        if not 0 <= half < HALVES_PER_MONTH:
            raise ValueError(f"birth.half must be 0 or 1, got {half}")
        object.__setattr__(self, "year", year)
        object.__setattr__(self, "month", month)
        object.__setattr__(self, "half", half)

    @property
    def is_bc(self) -> bool:
        """Return whether the character was born in a BC year."""
        return self.year < 0

    @property
    def display_year(self) -> int:
        """Year number without the era suffix."""
        return abs(self.year)

    def age_at(self, historical_year: int) -> int:
        """Return completed years at ``historical_year``.

        Month precision is deliberately ignored: ages drive coarse life stages
        and annual mortality. The BC/AD boundary has no year zero, so a birth in
        1 BC and the year 1 AD are one year apart.
        """
        current = require_int(historical_year, field="historical_year")
        if current == 0:
            raise ValueError("historical_year zero does not exist")
        if current < self.year:
            raise ValueError(f"cannot compute age at {current} for a birth in {self.year}")
        if self.year < 0 < current:
            return current - self.year - 1
        return current - self.year

    @classmethod
    def from_age(cls, historical_year: int, age: int) -> BirthDate:
        """Return a birth date that makes a character exactly ``age`` old."""
        current = require_int(historical_year, field="historical_year")
        years = require_int(age, field="age")
        if current == 0:
            raise ValueError("historical_year zero does not exist")
        if years < 0:
            raise ValueError(f"age must be non-negative, got {years}")
        candidate = current - years
        if current > 0 and candidate <= 0:
            candidate -= 1
        return cls(year=candidate)

    def chronological_key(self) -> tuple[int, int, int]:
        """Sort key where older births come first."""
        return (self.year, self.month, self.half)
