"""Dutch "in de middag" is the afternoon, 12:00 to 18:00, and puts a clock in it.

"middag" alone is noon.  Algemeen Nederlands Woordenboek, "middag", sense 1:
"tijdstip om 12.00 uur", sense 2: "van 12.00 tot 18.00 uur".  The requests are from
the Dutch part of MASSIVE 1.1.  Issues #1060 and #2434.  The anchor is Monday
1 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("hour", (9, 14, 22))
MINUTE = timedelta(minutes=1)


def _read(text, hour):
    got = extract_timespan(text, "nl", datetime(2026, 6, 1, hour))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@HOURS
@pytest.mark.parametrize("text,day,rest", [
    ("morgen in de middag", 2, ""),
    ("vrijdag in de middag", 5, ""),
    ("vandaag in de middag", 1, ""),
    ("deze middag", 1, ""),
    ("morgen in de namiddag", 2, ""),
    ("moet ik vandaag in de middag een jas aan", 1, "moet ik een jas aan"),
])
def test_the_phrase_is_the_afternoon(text, day, rest, hour):
    assert _read(text, hour) == (
        datetime(2026, 6, day, 12), datetime(2026, 6, day, 18), rest)


@HOURS
@pytest.mark.parametrize("text,clock,rest", [
    ("morgen om vijf uur in de middag", datetime(2026, 6, 2, 17), ""),
    ("om twee uur in de middag morgen", datetime(2026, 6, 2, 14), ""),
    ("vrijdag om half vier in de middag", datetime(2026, 6, 5, 15, 30), ""),
    ("om half één in de middag morgen", datetime(2026, 6, 2, 12, 30), ""),
    ("om twaalf uur in de middag morgen", datetime(2026, 6, 2, 12), ""),
    ("morgen om drie dertig in de middag", datetime(2026, 6, 2, 15, 30), ""),
    ("morgen om drie uur dertig in de middag", datetime(2026, 6, 2, 15, 30), ""),
    ("morgen om acht uur in de avond", datetime(2026, 6, 2, 20), ""),
    ("deze middag om drie uur", datetime(2026, 6, 1, 15), ""),
    ("om drie uur deze middag", datetime(2026, 6, 1, 15), ""),
    ("vrijdag namiddag om 3 uur", datetime(2026, 6, 5, 15), ""),
])
def test_a_clock_in_the_phrase(text, clock, rest, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert _read(text, hour) == (clock, clock + MINUTE, rest)
    [mention] = extract_timespans(text, "nl", anchor)
    assert mention.span.start_datetime == clock
    assert extract_event(text, "nl", anchor).span.start_datetime == clock
    assert extract_candidates(text, "nl", anchor)[0].span.start_datetime == clock


@pytest.mark.parametrize("text", [
    "middag", "om middag", "rond de middag", "tegen de middag", "op de middag",
    "twaalf uur 's middags",
])
def test_middag_alone_is_noon(text):
    assert _read(text, 9)[:2] == (datetime(2026, 6, 1, 12), datetime(2026, 6, 1, 12, 1))


@pytest.mark.parametrize("text,rule", [
    ("elke middag", "FREQ=DAILY;BYHOUR=12"),
    ("elke dag om vijf uur in de middag", "FREQ=DAILY;BYHOUR=17"),
    ("elke dinsdag om vier uur in de middag", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=16"),
])
def test_the_rule(text, rule):
    got = extract_recurrence(text, "nl", datetime(2026, 6, 1, 9))
    assert (got[0].to_string(), got[1]) == (rule, "")


@HOURS
def test_an_alarm_for_an_hour(hour):
    assert _read("zet een wekker voor vier uur in de middag op dinsdag", hour) == (
        datetime(2026, 6, 2, 16), datetime(2026, 6, 2, 16, 1), "zet een wekker voor")


def test_an_afternoon_with_no_clock_and_a_count():
    """The phrase alone takes no number that counts something else."""
    start, end, rest = _read("koop in de middag vier broden", 9)
    assert (start, end) == (datetime(2026, 6, 1, 12), datetime(2026, 6, 1, 18))
    assert rest == "koop vier broden"
