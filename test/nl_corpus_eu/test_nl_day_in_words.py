"""A Basque date with its day in words: "irailaren zortzian", on the 8th of
September.

The day takes the article ("bosta") or the inessive ("bostean"), as the digits
do in Euskaltzaindia, araua 37: "martxoaren 7a", "otsailaren 14an".  The anchor
is 1 June 2026, so each month from June on is a month of 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


@pytest.mark.parametrize("text,year,month,day", [
    ("irailaren zortzian", 2026, 9, 8),
    ("irailaren zortzia", 2026, 9, 8),
    ("ekainaren bosta", 2026, 6, 5),
    ("ekainaren bostean", 2026, 6, 5),
    ("ekainaren hiruan", 2026, 6, 3),
    ("uztailaren hamarrean", 2026, 7, 10),
    ("urriaren hamaikan", 2026, 10, 11),
    ("abenduaren hogeia", 2026, 12, 20),
    ("uztailaren hogeita batean", 2026, 7, 21),
    ("ekainaren hogeita hamarrean", 2026, 6, 30),
    ("abenduaren hogeita hamaikan", 2026, 12, 31),
    ("2027ko otsailaren hamalauan", 2027, 2, 14),
])
def test_the_day_in_words(text, year, month, day):
    found = extract_timespan(text, "eu", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime,
            found.remainder) == (
        datetime(year, month, day),
        datetime.fromordinal(datetime(year, month, day).toordinal() + 1), "")


@pytest.mark.parametrize("text,hour", [
    ("irailaren zortzian goizeko bederatzietan", 9),
    ("irailaren zortzian arratsaldeko seietan", 18),
])
def test_a_time_after_the_day(text, hour):
    found = extract_timespan(text, "eu", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 9, 8, hour)
    assert found.remainder == ""


def test_no_such_day():
    assert extract_timespan("ekainaren hogeita hamaikan", "eu", ANCHOR) is None


def test_the_words_with_no_month_are_no_day():
    # "bian" is "in two", and the plural "bostetan" is the hour
    assert extract_timespan("bian banatu dugu", "eu", ANCHOR) is None
    found = extract_timespan("bostetan", "eu", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, 1, 5)


@pytest.mark.parametrize("text,day,hour", [
    ("ekainaren bostean, ostiralean", 5, 0),
    ("ekainaren hiruan asteazkenean", 3, 0),
    ("ekainaren bostean, ostiralean goizeko bederatzietan", 5, 9),
])
def test_the_weekday_after_the_day(text, day, hour):
    # 1 June 2026 is a Monday, so the 5th is a Friday and the 3rd a Wednesday
    found = extract_timespan(text, "eu", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, day, hour)
    assert found.remainder == ""
