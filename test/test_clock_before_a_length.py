"""Dutch "voor" and West Frisian "foar" are "before" and "for".

Behind a clock with "at" they give the length of the event: "om 9 uur voor een uur"
is at 9 for an hour.  Between two hours without "at" they are "before".
WNT, s.v. VOOR (II), 11: "Ter aanduiding van den tijdsduur van iets".

Anchor Monday 1 June 2026; 5 June is the Friday.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_event, extract_timespan


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


HOURS = pytest.mark.parametrize("hour", [9, 14, 22])

FRIDAY = [
    ("nl", "yoga vrijdag om 9 uur voor een uur", 60, "yoga"),
    ("nl", "yoga vrijdag om negen uur voor twee uur", 120, "yoga"),
    ("nl", "yoga vrijdag om 9 uur voor 1,5 uur", 90, "yoga"),
    ("nl", "yoga vrijdag om 9 uur voor 30 minuten", 30, "yoga"),
    ("nl", "yoga vrijdag om 9 uur gedurende een uur", 60, "yoga"),
    ("fy", "gearkomste freed om 9 oere foar ien oere", 60, "gearkomste"),
    ("fy", "gearkomste freed om 9 oere foar twa oeren", 120, "gearkomste"),
]


@HOURS
@pytest.mark.parametrize("lang,text,minutes,name", FRIDAY)
def test_a_length_behind_its_clock(lang, text, minutes, name, hour):
    got = extract_timespan(text, lang, _june(1, hour, 30))
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        _june(5, 9), _june(5, 9) + timedelta(minutes=minutes), name)


@HOURS
@pytest.mark.parametrize("lang,text,minutes,name", FRIDAY)
def test_the_event_has_that_length(lang, text, minutes, name, hour):
    event = extract_event(text, lang, _june(1, hour, 30))
    assert (event.span.start_datetime, event.duration, event.summary) == (
        _june(5, 9), timedelta(minutes=minutes), name)


@pytest.mark.parametrize("lang,text,start", [
    ("nl", "vijf voor twaalf", _june(1, 23, 55)),
    ("nl", "om vijf voor twaalf", _june(1, 23, 55)),
    ("nl", "om kwart voor negen", _june(1, 20, 45)),
    ("nl", "de trein vertrekt om 10 minuten voor 9 uur", _june(1, 20, 50)),
    ("nl", "twee uur voor middernacht", _june(1, 22)),
    ("nl", "2 uur voor 9 uur", _june(1, 19)),
    ("nl", "training 2 uur voor 9 uur", _june(1, 19)),
    ("nl", "yoga vrijdag om 9 uur voor de lunch", _june(5, 9)),
    ("nl", "twee dagen voor kerst", datetime(2026, 12, 23)),
    ("fy", "twa oeren foar 9 oere", _june(1, 19)),
])
def test_before_stays_before(lang, text, start):
    got = extract_timespan(text, lang, _june(1, 14, 30))
    assert got.span.start_datetime == start


@pytest.mark.parametrize("text", [
    "tien minuten voor negen", "een uur voor de vergadering"])
def test_a_length_before_a_word_is_no_event_length(text):
    event = extract_event(text, "nl", _june(1, 14, 30))
    assert event is None or event.duration is None


@pytest.mark.parametrize("lang,text,start,end", [
    ("nl", "zet een wekker voor 7 uur", _june(1, 19), _june(1, 19, 1)),
    ("nl", "voor 9 uur", _june(1, 14, 30), _june(1, 21, 1)),
    ("fy", "set in wekker foar 7 oere", _june(1, 19), _june(1, 19, 1)),
    ("fy", "foar 9 oere", _june(1, 14, 30), _june(1, 21, 1)),
])
def test_an_event_before_a_clock_has_no_length(lang, text, start, end):
    event = extract_event(text, lang, _june(1, 14, 30))
    assert (event.span.start_datetime, event.span.end_datetime,
            event.duration) == (start, end, None)


@pytest.mark.parametrize("text,rule", [
    ("elke maandag voor 3 weken", "FREQ=WEEKLY;COUNT=3;BYDAY=MO"),
    ("elke dag voor twee weken", "FREQ=DAILY;COUNT=14"),
])
def test_a_rule_ends_after_that_length(text, rule):
    event = extract_event(text, "nl", _june(1, 14, 30))
    assert str(event.recurrence) == rule


@pytest.mark.xfail(
    strict=True, raises=(AssertionError, AttributeError),
    reason="https://github.com/TigreGotico/chronologia/issues/2303")
@pytest.mark.parametrize("text", [
    "tien minuten voor negen", "om tien minuten voor negen"])
def test_minutes_before_an_hour_without_its_word(text):
    got = extract_timespan(text, "nl", _june(1, 14, 30))
    assert (got.span.start_datetime, got.remainder) == (_june(1, 20, 50), "")
