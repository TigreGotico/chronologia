"""Dutch "middag" behind a day is the afternoon, 12:00 to 18:00; alone it is noon.

Algemeen Nederlands Woordenboek, "vrijdagmiddag": "middag van de vrijdag"; "middag",
sense 1: "tijdstip om 12.00 uur", sense 2: "van 12.00 tot 18.00 uur".  Unicode CLDR
day periods, nl: 12:00 to 18:00.  The anchor is Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

HOURS = pytest.mark.parametrize("hour", (9, 14, 22))


def _read(text, hour):
    got = extract_timespan(text, "nl", datetime(2026, 6, 1, hour))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


def _afternoon(day, month=6):
    return datetime(2026, month, day, 12), datetime(2026, month, day, 18)


@HOURS
@pytest.mark.parametrize("text,span,rest", [
    ("vrijdagmiddag", _afternoon(5), ""),
    ("vrijdag middag", _afternoon(5), ""),
    ("op vrijdagmiddag", _afternoon(5), ""),
    ("morgenmiddag", _afternoon(2), ""),
    ("morgen middag", _afternoon(2), ""),
    ("morgen in de middag", _afternoon(2), ""),
    ("overmorgenmiddag", _afternoon(3), ""),
    ("gistermiddag", _afternoon(31, 5), ""),
    ("gisterenmiddag", _afternoon(31, 5), ""),
    ("volgende week vrijdagmiddag", _afternoon(12), ""),
    ("vorige vrijdagmiddag", _afternoon(29, 5), ""),
    ("deze middag", _afternoon(1), ""),
    ("vrijdagnamiddag", _afternoon(5), ""),
    ("wat is het weer morgenmiddag", _afternoon(2), "wat is het weer"),
    ("herinner me zaterdagmiddag aan de was", _afternoon(6), "herinner me aan de was"),
])
def test_middag_behind_a_day_is_the_afternoon(text, span, rest, hour):
    assert _read(text, hour) == (*span, rest)


@HOURS
@pytest.mark.parametrize("text,clock", [
    ("vrijdagmiddag om 3 uur", datetime(2026, 6, 5, 15)),
    ("vrijdagmiddag 3 uur", datetime(2026, 6, 5, 15)),
    ("om 3 uur vrijdagmiddag", datetime(2026, 6, 5, 15)),
    ("vrijdagmiddag om half vier", datetime(2026, 6, 5, 15, 30)),
    ("vrijdagmiddag om 15.00 uur", datetime(2026, 6, 5, 15)),
    ("vrijdagmiddag om 12 uur", datetime(2026, 6, 5, 12)),
    ("vrijdagnamiddag om 3 uur", datetime(2026, 6, 5, 15)),
    ("morgenmiddag vier uur", datetime(2026, 6, 2, 16)),
    ("gistermiddag om vijf uur", datetime(2026, 5, 31, 17)),
])
def test_a_clock_with_middag(text, clock, hour):
    start, end, rest = _read(text, hour)
    assert (start, end, rest) == (clock, clock.replace(minute=clock.minute + 1), "")
    [mention] = extract_timespans(text, "nl", datetime(2026, 6, 1, hour))
    assert mention.span.start_datetime == clock


@pytest.mark.parametrize("text", [
    "middag", "om middag", "rond de middag", "tegen de middag", "op de middag",
    "twaalf uur 's middags",
])
def test_middag_alone_is_noon(text):
    assert _read(text, 9)[:2] == (datetime(2026, 6, 1, 12), datetime(2026, 6, 1, 12, 1))


def test_the_rule_with_a_clock():
    got = extract_recurrence("elke vrijdagmiddag om 3 uur", "nl", datetime(2026, 6, 1, 9))
    assert (got[0].to_string(), got[1]) == ("FREQ=WEEKLY;BYDAY=FR;BYHOUR=15", "")


@pytest.mark.xfail(strict=True, reason="#2450: a rule loses its part of the day")
@pytest.mark.parametrize("text,start,end", [
    ("elke vrijdagmiddag", datetime(2026, 6, 5, 12), datetime(2026, 6, 5, 18)),
    ("elke vrijdagavond", datetime(2026, 6, 5, 18), datetime(2026, 6, 6)),
])
def test_the_event_of_a_rule_with_a_part_of_the_day(text, start, end):
    event = extract_event(text, "nl", datetime(2026, 6, 1, 9))
    assert (event.span.start_datetime, event.span.end_datetime) == (start, end)
