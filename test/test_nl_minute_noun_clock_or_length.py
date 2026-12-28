"""Dutch "tien minuten voor negen" is a clock, and "tien minuten voor negen personen" is a
length.  The minutes with their noun are a clock behind "om", before a half hour, and
where the hour ends the clause or only a part of the day or a day follows it.

Anchor Monday 1 June 2026, 14:30.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_duration, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHOR = datetime(2026, 6, 1, 14, 30)


def at(day, hour, minute):
    return datetime(2026, 6, day, hour, minute)


CLOCKS = [
    ("tien minuten voor negen", at(1, 20, 50), ""),
    ("om tien minuten voor negen", at(1, 20, 50), ""),
    ("het is tien minuten voor elf.", at(1, 22, 50), "het is"),
    ("tien minuten voor een", at(2, 0, 50), ""),
    ("vijf minuten voor een uur", at(2, 0, 55), ""),
    ("een minuut voor negen", at(1, 20, 59), ""),
    ("tien minuutjes voor negen", at(1, 20, 50), ""),
    ("tien minuten over negen", at(1, 21, 10), ""),
    ("vijf minuten voor half vier", at(1, 15, 25), ""),
    ("vijf minuten over half drie", at(1, 14, 35), ""),
    ("tien minuten over half vier", at(1, 15, 40), ""),
    ("vijfentwintig minuten voor half vier", at(1, 15, 5), ""),
    ("tien minuten voor negen 's avonds", at(1, 20, 50), ""),
    ("tien minuten voor negen in de ochtend", at(2, 8, 50), ""),
    ("tien minuten voor negen vrijdag", at(5, 8, 50), ""),
    ("tien minuten voor negen op vrijdag", at(5, 8, 50), ""),
    ("tien minuten voor negen op 5 juni", at(5, 8, 50), ""),
    ("alarm om 10 minuten voor 9 morgen", at(2, 8, 50), "alarm"),
    ("vrijdag om tien minuten voor negen", at(5, 8, 50), ""),
    ("tien minuten voor negen, dan gaan we", at(1, 20, 50), "dan gaan we"),
    ("om tien minuten voor negen vertrekt de trein", at(1, 20, 50), "vertrekt de trein"),
    # a half hour that is 30 minutes away or more is an offset
    ("dertig minuten voor half tien", at(1, 21, 0), ""),
    ("35 minuten voor half tien", at(1, 20, 55), ""),
    ("45 minuten voor half tien", at(1, 20, 45), ""),
    ("om 45 minuten voor half tien", at(1, 20, 45), ""),
    ("50 minuten voor half 4", at(1, 14, 40), ""),
]


@pytest.mark.parametrize("text, start, remainder", CLOCKS)
def test_a_clock(text, start, remainder):
    got = extract_timespan(text, "nl", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        start, start + timedelta(minutes=1), remainder)


@pytest.mark.parametrize("text, start, _remainder", CLOCKS)
def test_the_clock_of_an_event(text, start, _remainder):
    assert extract_event(text, "nl", ANCHOR).span.start_datetime == start


LENGTHS = [
    "heb je vijf minuten voor een gesprek",
    "heb je tien minuten voor een vraag",
    "tien minuten voor een wandeling",
    "ik heb tien minuten voor een kop koffie",
    "vijf minuten voor een pauze",
    "10 minuten voor één persoon",
    "bak het tien minuten voor drie personen",
    "kook 10 minuten voor 4 personen",
    "je hebt 30 minuten voor 10 vragen",
    "parkeren 30 minuten voor 2 euro",
    "10 minuten voor 5 dagen",
]


@pytest.mark.parametrize("text", LENGTHS)
def test_a_length_is_no_time(text):
    assert extract_timespan(text, "nl", ANCHOR) is None
    assert extract_timespans(text, "nl", ANCHOR) == []
    event = extract_event(text, "nl", ANCHOR)
    assert event is None or event.span is None


@pytest.mark.parametrize("text, minutes", [
    ("kook 10 minuten voor 4 personen", 10),
    ("heb je vijf minuten voor een gesprek", 5),
])
def test_a_length_is_a_duration(text, minutes):
    assert extract_duration(text, "nl")[0] == timedelta(minutes=minutes)


def test_a_length_keeps_the_day_of_the_text():
    text = "reserveer 10 minuten voor een gesprek vrijdag"
    assert extract_timespan(text, "nl", ANCHOR).span.start_datetime == at(5, 0, 0)
    assert [got.span.start_datetime for got in extract_timespans(text, "nl", ANCHOR)] == [
        at(5, 0, 0)]


@pytest.mark.parametrize("text, day", [
    ("10 minuten voor 5 juni", at(4, 0, 0)),
    ("10 minuten voor 1 mei", datetime(2027, 4, 30)),
])
def test_a_date_is_no_hour(text, day):
    assert extract_timespan(text, "nl", ANCHOR).span.start_datetime == day


def test_over_with_a_subject_is_no_hour():
    got = extract_timespan("praat tien minuten over negen onderwerpen", "nl", ANCHOR)
    assert got.span.start_datetime == at(1, 14, 40)


WORKDAYS = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"


@pytest.mark.parametrize("text, expected, remainder", [
    ("elke dag om 5 minuten voor 8", "FREQ=DAILY;BYHOUR=7;BYMINUTE=55", ""),
    ("5 minuten voor 8 elke dag", "FREQ=DAILY;BYHOUR=7;BYMINUTE=55", ""),
    ("elke dag tien minuten voor negen", "FREQ=DAILY;BYHOUR=8;BYMINUTE=50", ""),
    ("tien minuten voor negen iedere werkdag",
     WORKDAYS + ";BYHOUR=8;BYMINUTE=50", ""),
    # a length has no hour
    ("elke dag 10 minuten voor een wandeling", "FREQ=DAILY",
     "10 minuten voor een wandeling"),
    ("dagelijks tien minuten voor een meditatie", "FREQ=DAILY",
     "tien minuten voor een meditatie"),
    ("elke dag vijf minuten voor een pauze", "FREQ=DAILY", "vijf minuten voor een pauze"),
    ("elke vrijdag tien minuten voor een gesprek", "FREQ=WEEKLY;BYDAY=FR",
     "tien minuten voor een gesprek"),
    ("elke maandag 15 minuten voor een overleg", "FREQ=WEEKLY;BYDAY=MO",
     "15 minuten voor een overleg"),
    ("elke dag 10 minuten voor 3 oefeningen", "FREQ=DAILY", "10 minuten voor 3 oefeningen"),
    ("elke dag tien minuten over een onderwerp praten", "FREQ=DAILY",
     "tien minuten over een onderwerp praten"),
    ("elke dag om 9 uur tien minuten voor een wandeling", "FREQ=DAILY;BYHOUR=9",
     "tien minuten voor een wandeling"),
])
def test_a_rule(text, expected, remainder):
    rule, rest = extract_recurrence(text, "nl", ANCHOR)
    assert (rule.to_string(), rest) == (expected, remainder)


@pytest.mark.parametrize("text, hour", [
    ("elke dag 10 minuten voor een wandeling", None),
    ("elke dag om 9 uur tien minuten voor een wandeling", 9),
])
def test_a_length_in_an_event_that_recurs(text, hour):
    event = extract_event(text, "nl", ANCHOR)
    assert (event.recurrence.byhour or (None,))[0] == hour


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2330")
@pytest.mark.parametrize("text, day", [
    ("vrijdag tien minuten voor negen", 5),
    ("morgen tien minuten voor negen", 2),
])
def test_a_day_before_the_minutes(text, day):
    assert extract_timespan(text, "nl", ANCHOR).span.start_datetime == at(day, 8, 50)
