# -*- coding: utf-8 -*-
"""The long form "an dem Morgen" reads as "am Morgen", the part of the day.

DWDS, "am", 1.: "durch »an dem« ... ersetzbar".  "morgen" alone is the day
after.  Expected values are worked out by hand: 4 March 2026 is a Wednesday,
and the morning band of German is 05:00 to 10:00 (CLDR).
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_timespan,
                         extract_timespans)

HOURS = (9, 14, 22)


def _readings(text, hour):
    """What the four span readers give for ``text``."""
    anchor = datetime(2026, 3, 4, hour)
    spans = (extract_timespan(text, "de", anchor).span,
             extract_timespans(text, "de", anchor)[0].span,
             extract_event(text, "de", anchor).span,
             extract_candidates(text, "de", anchor)[0].span)
    return [(s.start_datetime, s.end_datetime) for s in spans]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end,remainder", [
    ("heute an dem Morgen", (4, 5), (4, 10), ""),
    ("morgen an dem Morgen", (5, 5), (5, 10), ""),
    ("an dem Freitag an dem Morgen", (6, 5), (6, 10), ""),
    ("den Wecker an dem Freitag an dem Morgen", (6, 5), (6, 10), "den Wecker"),
    ("den wecker an dem freitag an dem morgen", (6, 5), (6, 10), "den wecker"),
])
def test_morning_of_a_day(text, start, end, remainder, hour):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    assert _readings(text, hour) == [expected] * 4
    result = extract_timespan(text, "de", datetime(2026, 3, 4, hour))
    assert result.remainder == remainder


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("short,long", [
    ("den am Morgen", "den an dem Morgen"),
    ("den Wecker am Morgen", "den Wecker an dem Morgen"),
    ("lösche den 6:30 Wecker am Morgen", "lösche den 6:30 Wecker an dem Morgen"),
    ("am Morgen um 7", "an dem Morgen um 7"),
    ("um halb sieben am Morgen", "um halb sieben an dem Morgen"),
    ("am Morgen des 5. Mai", "an dem Morgen des 5. Mai"),
    ("ruf mich am Morgen an", "ruf mich an dem Morgen an"),
])
def test_long_form_reads_as_the_short_form(short, long, hour):
    assert _readings(long, hour) == _readings(short, hour)


def test_alarm_in_the_morning():
    assert _readings("den an dem morgen", 9) == [
        (datetime(2026, 3, 4, 5), datetime(2026, 3, 4, 10))] * 4
    assert _readings("lösche den 6:30 wecker an dem morgen", 9)[0][0] == \
        datetime(2026, 3, 5, 6, 30)


_RELATIVE = [
    ("der Tisch, an dem morgen gegessen wird", (5, 0), (6, 0)),
    ("das Haus, an dem morgen um 9 Uhr gebaut wird", (5, 9), (5, 9, 1)),
    ("der Tisch, an dem morgen früh gegessen wird", (5, 5), (5, 10)),
    ("der Tisch, an dem morgen Abend gegessen wird", (5, 18), (6, 0)),
    ("der Tisch an dem morgen Abend gegessen wird", (5, 18), (6, 0)),
]
_NO_COMMA = ("der Tisch an dem morgen gegessen wird", (5, 0), (6, 0))


@pytest.mark.xfail(strict=True, reason="#2487: the words of the part of the "
                                       "day also open a relative clause")
@pytest.mark.parametrize("text,start,end", _RELATIVE)
def test_tomorrow_in_a_relative_clause(text, start, end, hour=9):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    assert _readings(text, hour)[0] == expected


@pytest.mark.xfail(strict=True, reason="#2487: without a comma, the words are "
                                       "those of the part of the day")
def test_tomorrow_in_a_relative_clause_without_a_comma():
    text, start, end = _NO_COMMA
    assert _readings(text, 9)[0] == (datetime(2026, 3, *start),
                                     datetime(2026, 3, *end))
