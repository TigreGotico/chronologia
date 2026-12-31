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


@pytest.mark.parametrize("hour,day,clock", [(9, 1, 19), (14, 1, 19), (22, 2, 7)])
@pytest.mark.parametrize("greeting", ["goede namiddag", "goede middag"])
def test_a_greeting_is_no_part_of_the_day(greeting, hour, day, clock):
    start = datetime(2026, 6, day, clock)
    assert _read(f"{greeting}, zet een wekker voor 7 uur", hour) == (
        start, start + MINUTE, f"{greeting}, zet een wekker voor")


@pytest.mark.parametrize("text", ["goede namiddag", "goede middag allemaal"])
def test_a_greeting_alone_is_no_date(text):
    assert extract_timespan(text, "nl", datetime(2026, 6, 1, 9)) is None


@pytest.mark.parametrize("text", [
    "kamer 3 15 's middags schoonmaken", "zet de tv op kanaal 5 20 's avonds",
])
def test_two_numbers_with_no_om_are_no_clock(text):
    assert extract_timespan(text, "nl", datetime(2026, 6, 1, 9)) is None


@pytest.mark.parametrize("text,rest", [("bel 3 15 vanavond", "bel 3 15"),
                                       ("bel 3 15 in de avond", "bel 3 15")])
def test_two_numbers_with_no_om_leave_the_part_of_the_day(text, rest):
    assert _read(text, 9) == (datetime(2026, 6, 1, 18), datetime(2026, 6, 2), rest)


def _open(number, *values):
    return pytest.param(*values, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason=f"https://github.com/TigreGotico/chronologia/issues/{number}"))


@pytest.mark.parametrize("text,start,end", [
    _open(2611, "bel mij over twee uur in de middag",
          datetime(2026, 6, 1, 11), datetime(2026, 6, 1, 12)),
    _open(2611, "over drie uur in de avond",
          datetime(2026, 6, 1, 12), datetime(2026, 6, 1, 13)),
    _open(2610, "morgen in de middag of in de avond",
          datetime(2026, 6, 2, 12), datetime(2026, 6, 2, 18)),
    _open(2610, "morgen in de middag en avond",
          datetime(2026, 6, 2, 12), datetime(2026, 6, 2, 18)),
    _open(2612, "om 11 uur in de middag",
          datetime(2026, 6, 1, 11), datetime(2026, 6, 1, 11, 1)),
    _open(1445, "aankomende zaterdag van twee tot vier uur in de middag",
          datetime(2026, 6, 6, 14), datetime(2026, 6, 6, 16, 1)),
    _open(1445, "wat is er gisteren gebeurd van drie tot vier uur in de middag",
          datetime(2026, 5, 31, 15), datetime(2026, 5, 31, 16, 1)),
    _open(1960, "elke woensdag in maart om twaalf uur in de middag",
          datetime(2027, 3, 3, 12), datetime(2027, 3, 3, 12, 1)),
    _open(2511, "wat is er op de veertiende in de middag",
          datetime(2026, 6, 14, 12), datetime(2026, 6, 14, 18)),
])
def test_readings_with_an_open_issue(text, start, end):
    assert _read(text, 9)[:2] == (start, end)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2613")
def test_a_length_before_an_event_keeps_the_day():
    start, _, _ = _read("herinner me morgen dertig minuten voor mijn meeting "
                        "om drie uur in de middag", 9)
    assert start.date() == datetime(2026, 6, 2).date()
