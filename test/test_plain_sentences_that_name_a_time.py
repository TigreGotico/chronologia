"""Short sentences that do name a day, a season or a part of the day.

They are made on Tuesday 27 June 2017 at 13:04. The expected days are from the calendar.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang, text", [
    ("cs", "brzy ráno"), ("de", "am morgen früh"), ("de", "früh am morgen"),
    ("es", "por la mañana temprano"), ("et", "vara hommikul"), ("eu", "goizean goiz"),
    ("fy", "betiid yn de moarn"), ("gl", "pola mañá cedo"), ("hr", "rano ujutro"),
    ("hu", "kora reggel"), ("hu", "minden reggel almát eszem"), ("pl", "wcześnie rano"),
    ("sk", "skoro ráno"), ("sl", "zgodaj zjutraj"), ("uk", "рано вранці"),
])
def test_early_in_the_morning_is_the_next_morning(lang, text):
    """The morning of today is over at 13:04."""
    span = extract_timespan(text, lang, ANCHOR).span
    assert datetime(2017, 6, 28) <= span.start_datetime < span.end_datetime \
        <= datetime(2017, 6, 28, 12)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2743")
def test_early_in_the_bulgarian_morning():
    span = extract_timespan("рано сутрин", "bg", ANCHOR).span
    assert span.start_datetime == datetime(2017, 6, 28, 4)


@pytest.mark.parametrize("lang, text, start, end", [
    ("ar", "الصيف الحار", (2017, 6, 1), (2017, 9, 1)),
    ("ca", "diumenge canta òpera", (2017, 7, 2), (2017, 7, 3)),
    ("es", "la navidad llegó temprano", (2017, 12, 25), (2017, 12, 26)),
    ("fy", "om de middei hinne", (2017, 6, 28, 12), (2017, 6, 28, 12, 1)),
    ("gl", "luns pesado", (2017, 7, 3), (2017, 7, 4)),
    ("he", "הקיץ החם", (2017, 6, 1), (2017, 9, 1)),
    ("hr", "listopad zlatni", (2017, 10, 1), (2017, 11, 1)),
    ("hu", "korán jött a karácsony", (2017, 12, 25), (2017, 12, 26)),
    ("nl", "morgen komt hij", (2017, 6, 28), (2017, 6, 29)),
    # one week before Easter, which is 1 April 2018
    ("pt", "domingo de ramos festa", (2018, 3, 25), (2018, 3, 26)),
    ("uk", "листопад золотий", (2017, 11, 1), (2017, 12, 1)),
])
def test_a_named_day_month_or_season(lang, text, start, end):
    span = extract_timespan(text, lang, ANCHOR).span
    assert (span.start_datetime, span.end_datetime) == (datetime(*start), datetime(*end))


def test_in_seven_days_hungarian():
    assert extract_timespan("hét nap múlva", "hu", ANCHOR
                            ).span.start_datetime.date() == datetime(2017, 7, 4).date()
