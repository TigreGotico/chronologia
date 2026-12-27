"""Czech "pro" is "for", and December only right after the day.

The preposition also stands before a week, a year and a number: "pro příští
týden" (for next week), "stůl pro 4 osoby" (a table for 4 people), and alone in
"kdo je pro?" (who is for it?).  The day is counted from Monday 2026-06-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def spans(text, hour):
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, "cs", anchor)
    return ([(one.span.start.datetime(), one.span.end.datetime())] if one else [],
            [(m.span.start.datetime(), m.span.end.datetime())
             for m in extract_timespans(text, "cs", anchor)])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "čítárna pro děti",
    "kdo je pro?",
    "důvody pro a proti",
    "pro začátek to stačí",
    "stůl pro 4 osoby",
    "kniha pro 2 děti",
    "knihovna pro 300 dětí",
    "dárek pro 1 z vás",
    "dárek pro 5. třídu",
    "5 pro a 3 proti",
])
def test_for_is_no_date(text, hour):
    assert spans(text, hour) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,start,end", [
    ("rezervace pro příští týden", (2026, 6, 8), (2026, 6, 15)),
    ("plán pro rok 2027", (2027, 1, 1), (2028, 1, 1)),
    ("stůl pro 4 osoby na 5. června", (2026, 6, 5), (2026, 6, 6)),
    ("pro mě a pro tebe v pátek", (2026, 6, 5), (2026, 6, 6)),
    ("dárek pro babičku v prosinci", (2026, 12, 1), (2027, 1, 1)),
])
def test_the_date_beside_it_is_the_only_one(text, start, end, hour):
    span = datetime(*start), datetime(*end)
    assert spans(text, hour) == ([span], [span])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "5. pro", "5. pro 2026", "5. pro. 2026", "pátého pro"])
def test_the_month_after_its_day(text, hour):
    span = datetime(2026, 12, 5), datetime(2026, 12, 6)
    assert spans(text, hour) == ([span], [span])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "24 pro 2026", "24-pro-2026", "24/pro/2026", "24-pro", "24/pro",
    "čtvrtek 24 pro 2026"])
def test_a_day_without_its_period(text, hour):
    span = datetime(2026, 12, 24), datetime(2026, 12, 25)
    assert spans(text, hour) == ([span], [span])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "stůl v 5 pro 2 osoby", "vstupenky za 24 pro 200 lidí",
    "v 5 - pro 2 osoby"])
def test_a_plain_number_before_for_is_no_day(text, hour):
    one, all_of_them = spans(text, hour)
    assert all(start.month != 12 for start, _ in one + all_of_them)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2291")
@pytest.mark.parametrize("text,days", [
    ("schůzka 5. pro Petra", [(6, 5)]),
    ("budík na 7. pro děti", [(6, 7)]),
    ("5. 6. pro Petra", [(6, 5)]),
    ("plán pro 5. a 6. pro", [(12, 5), (12, 6)]),
])
def test_for_behind_an_ordinal(text, days):
    _, all_of_them = spans(text, 9)
    assert [(start.month, start.day) for start, _ in all_of_them] == days
