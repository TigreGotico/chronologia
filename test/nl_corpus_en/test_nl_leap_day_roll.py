"""The leap day, and the dates that are not dates.

A bare day-and-month with no year names the next time that day comes round.
At the corpus anchor (2017-06-27) February is already past and 2018 is not a
leap year, so "29 february" is 2020-02-29 -- the next February with a 29th.

A named year is the speaker's own: "29 february 2019" is wrong and stays
declined, and so does a day number no year holds.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

from ._corpus import ad, nomatch, parse


def test_bare_leap_day_rolls_to_the_next_leap_year():
    r = parse("29 february")
    assert r is not None
    assert r.span.start == ad(datetime(2020, 2, 29))
    assert r.span.end - r.span.start == timedelta(days=1)
    assert r.remainder == ""


def test_bare_feb_28_keeps_the_ordinary_roll():
    r = parse("28 february")
    assert r is not None
    assert r.span.start == ad(datetime(2018, 2, 28))
    assert r.remainder == ""


def test_named_leap_year_resolves_in_that_year():
    r = parse("29 february 2020")
    assert r is not None
    assert r.span.start == ad(datetime(2020, 2, 29))
    assert r.remainder == ""


def test_named_year_without_a_leap_day_is_declined():
    # The speaker named 2019 and 2019 has no 29 February.  The forward roll
    # guesses a year only when none was said; correcting the year someone
    # gave would hand back a date they did not ask for.
    nomatch("29 february 2019")


def test_a_year_the_construction_cannot_bind_still_declines():
    # "this year" is the speaker naming 2017, which has no 29 February.  The
    # English day-of-month order does not bind it as a YEAR token, so without
    # the stranded-year veto the roll would answer 2020 and leave the words
    # that said otherwise sitting in the remainder.
    nomatch("the 29th of February this year")


def test_day_no_year_holds_is_declined():
    nomatch("30 february")


def test_yearless_range_ending_on_leap_day_uses_one_leap_year():
    for anchor, year in [(datetime(2026, 11, 22, 9), 2028),
                         (datetime(2096, 3, 1, 9), 2104)]:
        for phrase, month, day in [("1 february", 2, 1), ("1", 2, 1),
                                   ("28 january", 1, 28)]:
            r = parse(f"from {phrase} to 29 february", anchor)
            assert r.span.start == ad(datetime(year, month, day))
            assert r.span.end == ad(datetime(year, 3, 1))
            assert r.remainder == ""


def test_explicit_range_can_start_before_the_leap_year():
    r = parse("from 28 january 2027 to 29 february 2028")
    assert r.span.start == ad(datetime(2027, 1, 28))
    assert r.span.end == ad(datetime(2028, 3, 1))


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 1 february '27 to 29 february '28", (2027, 2, 1), (2028, 3, 1)),
    ("en", "from 1 february '25 to 29 february '28", (2025, 2, 1), (2028, 3, 1)),
    ("en", "from 1 feb '95 to 29 feb '96", (1995, 2, 1), (1996, 3, 1)),
    ("en", "from 1 february 44 bc to 29 february 41 bc", (-43, 2, 1), (-40, 3, 1)),
    ("en", "from 1 february 65 ad to 29 february 68 ad", (65, 2, 1), (68, 3, 1)),
    ("en", "from 1 february two thousand twenty seven to 29 february two thousand twenty eight",
     (2027, 2, 1), (2028, 3, 1)),
    ("pt", "de 1 de fevereiro de dois mil e vinte e sete a 29 de fevereiro de dois mil e vinte e oito",
     (2027, 2, 1), (2028, 3, 1)),
    ("es", "del 1 de febrero de dos mil veintisiete al 29 de febrero de dos mil veintiocho",
     (2027, 2, 1), (2028, 3, 1)),
    ("fr", "du 1er février deux mille vingt-sept au 29 février deux mille vingt-huit",
     (2027, 2, 1), (2028, 3, 1)),
    ("de", "vom 1. februar neunzehnhundertneunzig bis 29. februar", (1990, 2, 1), (1992, 3, 1)),
    ("it", "dal 1 febbraio duemilaventisette al 29 febbraio duemilaventotto",
     (2027, 2, 1), (2028, 3, 1)),
    ("nl", "van 1 februari '27 tot 29 februari '28", (2027, 2, 1), (2028, 3, 1)),
])
def test_a_stated_year_stays_on_the_left_end(lang, text, start, end):
    span = extract_timespan(text, lang, datetime(2026, 11, 22, 9)).span
    assert (span.start.year, span.start.month, span.start.day) == start
    assert (span.end.year, span.end.month, span.end.day) == end
