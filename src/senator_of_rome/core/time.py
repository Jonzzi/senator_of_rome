"""Campaign time, dates and turn spans.

The campaign clock is a plain tick counter. One tick is half a month, twelve
months make a year and every year has exactly 24 ticks; leap days are absorbed
by the second half of February and never add extra ticks. Python's ``datetime``
is deliberately not used.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import NewType

from senator_of_rome.core._validation import require_int

Tick = NewType("Tick", int)

TICKS_PER_YEAR = 24
MONTHS_PER_YEAR = 12
TICKS_PER_MONTH = 2
HALVES_PER_MONTH = 2

# AUC (ab urbe condita) year corresponding to 1 AD.
_AUC_YEAR_ONE_AD = 754


def _require_non_negative(value: object, *, field: str) -> int:
    amount = require_int(value, field=field)
    if amount < 0:
        raise ValueError(f"{field} must be non-negative, got {amount}")
    return amount


@dataclass(frozen=True, slots=True)
class GameDate:
    """Computed calendar representation of an absolute tick.

    ``historical_year`` is negative for BC years and positive for AD years.
    The value zero never occurs.
    """

    campaign_year_index: int
    historical_year: int
    month: int
    half: int

    def __post_init__(self) -> None:
        _require_non_negative(self.campaign_year_index, field="campaign_year_index")
        year = require_int(self.historical_year, field="historical_year")
        month = require_int(self.month, field="month")
        half = require_int(self.half, field="half")
        if year == 0:
            raise ValueError("historical_year zero does not exist")
        if not 1 <= month <= MONTHS_PER_YEAR:
            raise ValueError(f"month must be in 1..{MONTHS_PER_YEAR}, got {month}")
        if not 0 <= half < HALVES_PER_MONTH:
            raise ValueError(f"half must be 0 or 1, got {half}")

    @classmethod
    def from_tick(cls, tick: Tick | int, calendar: CampaignCalendar) -> GameDate:
        """Build a date from an absolute tick for the given calendar."""
        return calendar.to_date(tick)

    @property
    def absolute_tick(self) -> Tick:
        """Absolute campaign tick represented by this date."""
        return Tick(
            self.campaign_year_index * TICKS_PER_YEAR
            + (self.month - 1) * TICKS_PER_MONTH
            + self.half
        )

    @property
    def is_bc(self) -> bool:
        """Return whether this date belongs to a BC year."""
        return self.historical_year < 0

    @property
    def is_ad(self) -> bool:
        """Return whether this date belongs to an AD year."""
        return self.historical_year > 0

    @property
    def display_year(self) -> int:
        """Year number without an era suffix (300 for either 300 BC or 300 AD)."""
        return abs(self.historical_year)

    @property
    def auc_year(self) -> int:
        """Year counted from the traditional founding of Rome (753 BC)."""
        if self.historical_year < 0:
            return _AUC_YEAR_ONE_AD + self.historical_year
        return _AUC_YEAR_ONE_AD - 1 + self.historical_year


@dataclass(frozen=True, slots=True)
class CampaignCalendar:
    """Campaign horizon and BC/AD conversion rules.

    The start year and horizon come from ``content/core/calendar.yaml``; core
    code never hardcodes the 400-year campaign.
    """

    start_year: int
    year_count: int

    def __post_init__(self) -> None:
        start = require_int(self.start_year, field="start_year")
        count = require_int(self.year_count, field="year_count")
        if start == 0:
            raise ValueError("start_year zero does not exist")
        if count <= 0:
            raise ValueError(f"year_count must be positive, got {count}")

    @property
    def total_ticks(self) -> int:
        """Number of ticks in the whole campaign."""
        return self.year_count * TICKS_PER_YEAR

    @property
    def last_tick(self) -> Tick:
        """Inclusive final tick of the campaign."""
        return Tick(self.total_ticks - 1)

    def contains(self, tick: Tick | int) -> bool:
        """Return whether ``tick`` belongs to this campaign."""
        return isinstance(tick, int) and not isinstance(tick, bool) and 0 <= tick < self.total_ticks

    def require_tick(self, tick: Tick | int) -> Tick:
        """Validate that ``tick`` belongs to this campaign."""
        value = require_int(tick, field="tick")
        if not 0 <= value < self.total_ticks:
            raise ValueError(f"tick must be in 0..{self.total_ticks - 1}, got {value}")
        return Tick(value)

    def historical_year_for(self, index: int) -> int:
        """Map a zero-based campaign year index to a BC/AD year."""
        value = require_int(index, field="campaign_year_index")
        if not 0 <= value < self.year_count:
            raise ValueError(
                f"campaign_year_index must be in 0..{self.year_count - 1}, got {value}"
            )
        if self.start_year < 0 and value < -self.start_year:
            return self.start_year + value
        if self.start_year < 0:
            return self.start_year + value + 1
        return self.start_year + value

    def year_index_for(self, historical_year: int) -> int:
        """Map a BC/AD year to its zero-based campaign index."""
        year = require_int(historical_year, field="historical_year")
        if year == 0:
            raise ValueError("historical_year zero does not exist")
        index = year - self.start_year
        if self.start_year < 0 and year > 0:
            index -= 1
        if not 0 <= index < self.year_count:
            raise ValueError(f"year {year} is outside the campaign")
        return index

    def to_date(self, tick: Tick | int) -> GameDate:
        """Convert an absolute tick to a date."""
        value = self.require_tick(tick)
        index, tick_in_year = divmod(value, TICKS_PER_YEAR)
        month = tick_in_year // TICKS_PER_MONTH + 1
        half = tick_in_year % TICKS_PER_MONTH
        return GameDate(
            campaign_year_index=index,
            historical_year=self.historical_year_for(index),
            month=month,
            half=half,
        )

    def from_historical(self, historical_year: int, month: int, half: int) -> GameDate:
        """Build a date from explicit BC/AD year, month and half."""
        index = self.year_index_for(historical_year)
        return GameDate(
            campaign_year_index=index,
            historical_year=historical_year,
            month=month,
            half=half,
        )


@dataclass(frozen=True, slots=True)
class TurnSpan:
    """Contiguous range of ticks consumed by one player turn.

    ``start_tick`` is inclusive and ``end_tick`` is exclusive.
    """

    start_tick: Tick
    tick_count: int

    def __post_init__(self) -> None:
        start = _require_non_negative(self.start_tick, field="start_tick")
        count = require_int(self.tick_count, field="tick_count")
        if count <= 0:
            raise ValueError(f"tick_count must be positive, got {count}")
        object.__setattr__(self, "start_tick", Tick(start))

    @property
    def end_tick(self) -> Tick:
        """Exclusive end of the span."""
        return Tick(self.start_tick + self.tick_count)

    def __len__(self) -> int:
        return self.tick_count

    def __contains__(self, tick: object) -> bool:
        return (
            isinstance(tick, int)
            and not isinstance(tick, bool)
            and self.start_tick <= tick < self.end_tick
        )

    def __iter__(self) -> Iterator[Tick]:
        for value in range(self.start_tick, self.end_tick):
            yield Tick(value)

    def ticks(self) -> range:
        """Return the span as a half-open ``range``."""
        return range(self.start_tick, self.end_tick)
