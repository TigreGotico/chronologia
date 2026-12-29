"""Direct calls of ``chronologia.extract.ranges`` keep their results."""
from datetime import date, datetime

from chronologia.extract.ranges import (
    Hemisphere, Season, current_season_date, get_date_ordinal,
    next_season_date, season_to_date)
from chronologia.resolution import DateTimeResolution


def _next_december_first(today: date) -> date:
    this_year = date(today.year, 12, 1)
    return this_year if this_year > today else date(today.year + 1, 12, 1)


def test_datetime_argument_gives_a_date():
    result = get_date_ordinal(2, datetime(2026, 11, 22, 9, 0),
                              DateTimeResolution.DAY_OF_MONTH)
    assert result == date(2026, 11, 2)
    assert type(result) is date


def test_current_season_accepts_a_datetime():
    assert current_season_date(Season.WINTER, datetime(2026, 1, 5, 3),
                               Hemisphere.NORTH) == date(2025, 12, 1)


def test_season_to_date_reads_an_int_season_and_a_date_year():
    assert season_to_date(1, 2020) == date(2020, 6, 1)
    assert season_to_date(Season.WINTER, date(2020, 5, 5)) == date(2020, 12, 1)


def test_season_functions_default_to_today():
    today = date.today()
    assert season_to_date(Season.WINTER) == date(today.year, 12, 1)
    assert next_season_date(Season.WINTER) == _next_december_first(today)
