# -*- coding: utf-8 -*-
"""A weekday with a part of the day, at the end of a range or inside a month.

Anchor: Wednesday 2026-12-09 10:00.  The next Monday is 2026-12-14 and the
Friday after it 2026-12-18.  The bands are those of the Unicode CLDR 47
day-period rules that chronologia/dayparts.py holds.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 12, 9, 10, 0)


@pytest.mark.parametrize("text,lang,start,end", [
    ("fra mandag morgen til fredag morgen", "nb", (14, 6), (18, 10)),
    ("fra mandag kveld til fredag kveld", "nb", (14, 18), (19, 0)),
    ("frå måndag kveld til fredag kveld", "nn", (14, 18), (19, 0)),
    ("fra mandag morgen til fredag morgen", "da", (14, 5), (18, 10)),
    ("från måndag morgon till fredag morgon", "sv", (14, 5), (18, 10)),
    ("from monday morning to friday morning", "en", (14, 6), (18, 12)),
    ("von montag abend bis freitag abend", "de", (14, 18), (19, 0)),
])
def test_weekday_range_ends_on_its_last_day(text, lang, start, end):
    res = extract_timespan(text, lang, ANCHOR)
    assert (res[0].start, res[0].end) == (AstroDate(2026, 12, *start, 0),
                                          AstroDate(2026, 12, *end, 0))


@pytest.mark.parametrize("text,lang", [
    ("from monday 9am to friday 10am", "en"),
    ("from monday at 9 to friday at 10", "en"),
    ("fra mandag klokka 9 til fredag klokka 10", "nb"),
    ("von montag 9 uhr bis freitag 10 uhr", "de"),
])
def test_weekday_range_with_clocks_ends_on_its_last_day(text, lang):
    res = extract_timespan(text, lang, ANCHOR)
    assert res[0].start == AstroDate(2026, 12, 14, 9, 0)
    assert res[0].end == AstroDate(2026, 12, 18, 10, 1)


@pytest.mark.parametrize("text,start,end", [
    ("from friday evening to monday morning", (11, 18), (14, 12)),
    ("from monday 9am to 5pm", (14, 9), (14, 17)),
    ("from monday 9am to monday 5pm", (14, 9), (14, 17)),
    ("from friday at 6 to monday at 8", (11, 6), (14, 8)),
    ("from friday 9am to friday 8am", (11, 9), (12, 8)),
    ("from 9pm to friday 8am", (11, 21), (12, 8)),
    ("from monday 10pm to 6am, thursday off", (14, 22), (15, 6)),
    ("from december 14 10pm to 2am, monday off", (14, 22), (15, 2)),
    ("from monday at 9 to 5, friday off", (14, 9), (14, 17)),
    ("open from monday 9am to 5pm. on friday it is closed", (14, 9), (14, 17)),
    ("work monday 9am to 5pm and friday 9am to 1pm", (14, 9), (14, 17)),
    ("party from friday 9pm till the sun rises at 6am", (11, 21), (12, 6)),
    ("from monday 10pm to 6am", (14, 22), (15, 6)),
    ("from 9am to 5pm on monday", (14, 9), (14, 17)),
])
def test_range_with_one_or_ordered_weekdays(text, start, end):
    res = extract_timespan(text, "en", ANCHOR)
    assert res[0].start == AstroDate(2026, 12, *start, 0)
    assert (res[0].end.day, res[0].end.hour) == end


@pytest.mark.parametrize("text", [
    "from monday at 9am to friday at 5pm",
    "from december 14 at 9am to friday at 5pm",
])
def test_range_to_a_weekday_afternoon(text):
    end = extract_timespan(text, "en", ANCHOR)[0].end
    assert (end.day, end.hour) == (18, 17)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1960")
@pytest.mark.parametrize("text,lang", [
    ("lørdag morgen i januar", "nb"),
    ("lørdag kveld i januar", "nb"),
    ("laurdag kveld i januar", "nn"),
    ("lørdag morgen i januar", "da"),
    ("lördag morgon i januari", "sv"),
    ("saturday morning in january", "en"),
])
def test_saturday_in_a_month_is_a_saturday(text, lang):
    """2027-01-01 is a Friday."""
    start = extract_timespan(text, lang, ANCHOR)[0].start
    assert date(start.year, start.month, start.day).weekday() == 5
