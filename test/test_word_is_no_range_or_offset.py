# -*- coding: utf-8 -*-
"""Words that were read as a date or a range, and forms that read nothing.

Every expected instant is worked out by hand from the anchor of its row.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.extract import extract_recurrence

# Tuesday 2017-06-27
A13 = datetime(2017, 6, 27, 13, 4)


def dt(*parts):
    return datetime(*parts)


ROWS = [
    # #1714: a number past 12 before "to" counts minutes
    ("en", "twenty to nine in the evening", A13, dt(2017, 6, 27, 20, 40),
     dt(2017, 6, 27, 20, 41), ""),
    # #1013: the infinitive "to" opens no range
    ("en", "remind me to call the bank tomorrow morning", A13,
     dt(2017, 6, 28, 6, 0), dt(2017, 6, 28, 12, 0),
     "remind me to call the bank"),
    # a "to" beside a bound still joins a range
    ("en", "5 to 9 am", A13, dt(2017, 6, 28, 5, 0), dt(2017, 6, 28, 9, 1), ""),
    ("en", "monday to friday", A13, dt(2017, 7, 3), dt(2017, 7, 8), ""),
    # #1789: Wednesday 2026-06-10, the next Friday is the 12th
    ("en", "since january until friday", dt(2026, 6, 10, 9, 0),
     dt(2026, 1, 1), dt(2026, 6, 13), ""),
    # #1743
    ("en", "meet me at 12 noon", dt(2026, 12, 4, 10, 0),
     dt(2026, 12, 4, 12, 0), dt(2026, 12, 4, 12, 1), "meet me"),
    ("en", "meet me at 12 noon", A13, dt(2017, 6, 28, 12, 0),
     dt(2017, 6, 28, 12, 1), "meet me"),
    ("en", "at 12 midnight", A13, dt(2017, 6, 28, 0, 0),
     dt(2017, 6, 28, 0, 1), ""),
    # #1396, es
    ("es", "cuarto para las tres de la tarde", dt(2026, 11, 25, 10, 0),
     dt(2026, 11, 25, 14, 45), dt(2026, 11, 25, 14, 46), ""),
    # #1911
    ("de", "vorvorgestern", dt(2026, 12, 22, 12, 0), dt(2026, 12, 19),
     dt(2026, 12, 20), ""),
]


@pytest.mark.parametrize("lang, text, anchor, start, end, rest", ROWS)
def test_reading(lang, text, anchor, start, end, rest):
    got = extract_timespan(text, lang, anchor)
    assert got is not None
    assert (got.span.start.datetime(), got.span.end.datetime()) == (start, end)
    assert got.remainder == rest


def test_the_preposition_to_opens_no_range():
    # #1715: the answer is inside the day after the anchor, never a range
    got = extract_timespan("tomorrow we go to the beach at 10", "en", A13)
    assert got.span.start.datetime() >= dt(2017, 6, 28)
    assert got.span.end.datetime() <= dt(2017, 6, 29)


@pytest.mark.parametrize("lang, text", [
    # #1778, #1679: "in" takes its count after it
    ("en", "i spent a third of the month in paris"),
])
def test_in_after_its_count_is_no_offset(lang, text):
    assert extract_timespan(text, lang, A13) is None


@pytest.mark.parametrize("lang, text", [("en", "a day in may")])
def test_a_day_in_a_month_is_no_day_offset(lang, text):
    got = extract_timespan(text, lang, A13)
    assert got.span.start.datetime() == dt(2018, 5, 1)


@pytest.mark.parametrize("lang, text", [
    ("de", "jeden Montag 10 mal"),
    ("es", "cada lunes 10 veces"),
    ("fr", "toutes les lundis 10 fois"),
    ("it", "ogni lunedì 10 volte"),
    ("nl", "elke maandag 10 keer"),
    ("pt", "toda segunda 10 vezes"),
    ("ca", "cada dilluns 10 vegades"),
    ("gl", "cada luns 10 veces"),
])
def test_repeat_count(lang, text):
    # #1322
    got = extract_recurrence(text, lang, dt(2026, 11, 22, 9, 0))
    assert str(got.recurrence) == "FREQ=WEEKLY;COUNT=10;BYDAY=MO"
    assert got.remainder == ""


def test_a_count_word_is_no_minute():
    got = extract_recurrence("jeden Montag um 9 Uhr 10 mal", "de",
                             dt(2026, 11, 22, 9, 0))
    assert str(got.recurrence) == "FREQ=WEEKLY;COUNT=10;BYDAY=MO;BYHOUR=9"
    assert got.remainder == ""
