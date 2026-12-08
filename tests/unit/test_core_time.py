from __future__ import annotations

import pytest

from senator_of_rome.core.time import (
    TICKS_PER_YEAR,
    CampaignCalendar,
    GameDate,
    Tick,
    TurnSpan,
)


def _calendar() -> CampaignCalendar:
    return CampaignCalendar(start_year=-300, year_count=400)


def test_campaign_horizon() -> None:
    calendar = _calendar()
    assert calendar.total_ticks == 9600
    assert calendar.last_tick == 9599
    assert calendar.contains(0)
    assert calendar.contains(9599)
    assert not calendar.contains(-1)
    assert not calendar.contains(9600)
    assert not calendar.contains(True)


def test_first_and_last_dates() -> None:
    calendar = _calendar()
    first = calendar.to_date(0)
    assert first == GameDate(
        campaign_year_index=0,
        historical_year=-300,
        month=1,
        half=0,
    )
    assert first.is_bc
    assert first.display_year == 300
    assert first.auc_year == 454
    assert first.absolute_tick == 0

    last = calendar.to_date(9599)
    assert last == GameDate(
        campaign_year_index=399,
        historical_year=100,
        month=12,
        half=1,
    )
    assert last.is_ad
    assert last.display_year == 100
    assert last.auc_year == 853
    assert last.absolute_tick == 9599


def test_year_boundary_has_no_zero_year() -> None:
    calendar = _calendar()
    last_bc = calendar.to_date(299 * TICKS_PER_YEAR + 23)
    first_ad = calendar.to_date(300 * TICKS_PER_YEAR)
    assert last_bc.historical_year == -1
    assert last_bc.auc_year == 753
    assert first_ad.historical_year == 1
    assert first_ad.auc_year == 754
    assert last_bc.absolute_tick + 1 == first_ad.absolute_tick


def test_every_tick_round_trips() -> None:
    calendar = _calendar()
    for tick in range(calendar.total_ticks):
        date = calendar.to_date(tick)
        assert date.absolute_tick == tick
        assert date.historical_year != 0
        assert 1 <= date.month <= 12
        assert date.half in {0, 1}


def test_from_historical_round_trip() -> None:
    calendar = _calendar()
    assert calendar.from_historical(-300, 1, 0).absolute_tick == 0
    assert calendar.from_historical(-1, 12, 1).absolute_tick == 7199
    assert calendar.from_historical(1, 1, 0).absolute_tick == 7200
    assert calendar.from_historical(100, 12, 1).absolute_tick == 9599
    with pytest.raises(ValueError):
        calendar.from_historical(0, 1, 0)
    with pytest.raises(ValueError):
        calendar.from_historical(101, 1, 0)
    with pytest.raises(ValueError):
        calendar.from_historical(-301, 1, 0)


def test_calendar_may_start_in_ad() -> None:
    calendar = CampaignCalendar(start_year=1, year_count=2)
    assert calendar.to_date(0).historical_year == 1
    assert calendar.to_date(TICKS_PER_YEAR).historical_year == 2
    with pytest.raises(ValueError):
        calendar.year_index_for(-1)


def test_calendar_validation() -> None:
    with pytest.raises(ValueError):
        CampaignCalendar(start_year=0, year_count=400)
    with pytest.raises(ValueError):
        CampaignCalendar(start_year=-300, year_count=0)
    with pytest.raises(TypeError):
        CampaignCalendar(start_year=-300.0, year_count=400)  # type: ignore[arg-type]


def test_calendar_rejects_out_of_range_ticks() -> None:
    calendar = _calendar()
    with pytest.raises(ValueError):
        calendar.to_date(-1)
    with pytest.raises(ValueError):
        calendar.to_date(9600)
    with pytest.raises(TypeError):
        calendar.to_date(1.0)  # type: ignore[arg-type]


def test_game_date_validation() -> None:
    with pytest.raises(ValueError):
        GameDate(0, 0, 1, 0)
    with pytest.raises(ValueError):
        GameDate(0, -300, 0, 0)
    with pytest.raises(ValueError):
        GameDate(0, -300, 13, 0)
    with pytest.raises(ValueError):
        GameDate(0, -300, 1, 2)
    with pytest.raises(ValueError):
        GameDate(-1, -300, 1, 0)


def test_turn_span_is_half_open() -> None:
    span = TurnSpan(Tick(10), 3)
    assert span.start_tick == 10
    assert span.end_tick == 13
    assert len(span) == 3
    assert 10 in span
    assert 12 in span
    assert 13 not in span
    assert list(span) == [10, 11, 12]
    assert span.ticks() == range(10, 13)
    assert True not in span


def test_turn_span_validation() -> None:
    with pytest.raises(ValueError):
        TurnSpan(Tick(-1), 1)
    with pytest.raises(ValueError):
        TurnSpan(Tick(0), 0)
    with pytest.raises(TypeError):
        TurnSpan(Tick(0), True)  # type: ignore[arg-type]
