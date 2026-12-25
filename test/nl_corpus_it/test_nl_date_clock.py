"""An Italian date with its day and then a whole hour: "il 5 giugno alle 9".

"alle" holds the article "le", and a number after a month and an article is a
day of the month in other sentences.  The values are worked out by hand: the
anchor is Monday 1 June 2026, so 5 June is the Friday of that week.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


@pytest.mark.parametrize("text,month,day,hour", [
    ("il cinque giugno alle nove", 6, 5, 9),
    ("il 5 giugno alle 9", 6, 5, 9),
    ("il 5 di giugno alle 9", 6, 5, 9),
    ("il 5 giugno alle nove di mattina", 6, 5, 9),
    ("il 5 giugno alle 9 di sera", 6, 5, 21),
    ("il cinque giugno alle ventuno", 6, 5, 21),
    ("il primo giugno alle due di notte", 6, 1, 2),
    ("venerdì cinque giugno alle nove di mattina", 6, 5, 9),
    ("venerdì 5 giugno, alle 9", 6, 5, 9),
    ("l'otto settembre alle sei di sera", 9, 8, 18),
    ("la sera del 5 giugno alle 9", 6, 5, 21),
])
def test_a_date_and_an_hour(text, month, day, hour):
    found = extract_timespan(text, "it", ANCHOR)
    assert found is not None
    assert found.span.start_datetime == datetime(2026, month, day, hour)
    assert found.remainder == ""


def test_the_words_around_stay():
    found = extract_timespan("riunione il 5 giugno alle 9 con Anna", "it", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, 5, 9)
    assert found.remainder == "riunione con Anna"


def test_a_length_after_the_hour():
    found = extract_timespan("il 5 giugno alle 9 per due ore", "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11))


@pytest.mark.parametrize("text,first,last", [
    # a month with no day keeps its whole span
    ("a giugno alle 9", datetime(2026, 6, 1), datetime(2026, 7, 1)),
    ("la seconda settimana di giugno alle 9",
     datetime(2026, 6, 8), datetime(2026, 6, 15)),
    # an ordinal, a count of people and a number above 24 are no hour
    ("il 5 giugno alle prime ore", datetime(2026, 6, 5), datetime(2026, 6, 6)),
    ("il 5 giugno alle 3 ragazze", datetime(2026, 6, 5), datetime(2026, 6, 6)),
    ("il 5 giugno alle 40", datetime(2026, 6, 5), datetime(2026, 6, 6)),
])
def test_no_hour(text, first, last):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (first, last)
