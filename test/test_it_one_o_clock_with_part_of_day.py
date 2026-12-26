"""Italian "una" after "alle", "all'" or "l'" is the hour 1, with a part of the day after it.

"alle una di notte" is 01:00 at night.  The word "una" is also the indefinite
article, so the number reader keeps it as a word unless a clock preposition
stands before it.  After the article "l'" it can also be the pronoun ("l'una di
loro"), so there it is the hour only when the rest of a time ends the text.  Every expected instant is worked out by hand from the
anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2017, 6, 27, 13, 4)

CLOCKS = [
    ("alle una di notte", datetime(2017, 6, 28, 1, 0)),
    ("all'una di notte", datetime(2017, 6, 28, 1, 0)),
    ("alle una di mattina", datetime(2017, 6, 28, 1, 0)),
    ("alle una", datetime(2017, 6, 28, 1, 0)),
    ("alle due di notte", datetime(2017, 6, 28, 2, 0)),
    ("è l'una di notte", datetime(2017, 6, 28, 1, 0)),
    ("è l'una della notte", datetime(2017, 6, 28, 1, 0)),
    ("l'una e venti del pomeriggio", datetime(2017, 6, 27, 13, 20)),
    ("è l'una e venti", datetime(2017, 6, 27, 13, 20)),
    ("l'una meno un quarto di notte", datetime(2017, 6, 28, 0, 45)),
]


@pytest.mark.parametrize("text,expected", CLOCKS)
def test_una_after_a_clock_preposition_is_the_hour_one(text, expected):
    assert extract_timespan(text, "it", ANCHOR).span.start.datetime() == expected


@pytest.mark.parametrize("text", ["una riunione di lavoro",
                                  "una ciotola di zuppa",
                                  "l'una e l'altra settimana",
                                  "l'una e trenta persone", "è l'una",
                                  "scegli l'una e una"])
def test_the_article_una_is_no_hour(text):
    assert extract_timespan(text, "it", ANCHOR) is None


def test_the_article_before_a_unit_keeps_its_reading():
    found = extract_timespan("una settimana prima del 5 aprile", "it", ANCHOR)
    assert found.span.start.datetime() == datetime(2018, 3, 29)


@pytest.mark.parametrize("text,expected,left", [
    ("l'una di loro arriva domani", datetime(2017, 6, 28),
     "l'una di loro arriva"),
    ("l'una di domenica", datetime(2017, 7, 2), "l'una di"),
    ("l'una del 5 maggio", datetime(2018, 5, 5), "l'una del"),
])
def test_the_pronoun_una_before_a_date_is_no_hour(text, expected, left):
    found = extract_timespan(text, "it", ANCHOR)
    assert found.span.start.datetime() == expected
    assert found.remainder == left


@pytest.mark.parametrize("text", [
    "prendo due pastiglie, l'una di mattina e l'altra di sera",
    "prendo due pastiglie, l'una di notte e l'altra di sera",
    "due riunioni, l'una del pomeriggio e l'altra della sera",
    "due lezioni, l'una della mattina e l'altra della sera",
    "due lezioni, l'una di mattina e una di pomeriggio",
])
def test_the_pronoun_una_before_a_part_of_the_day_is_no_hour(text):
    spans = [found.span for found in extract_timespans(text, "it", ANCHOR)]
    spans.append(extract_timespan(text, "it", ANCHOR).span)
    minute = timedelta(minutes=1)
    assert all(s.end_datetime - s.start_datetime > minute for s in spans)
