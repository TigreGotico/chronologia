"""An anchor with a time zone counts as its wall clock in every reader.

Issue 2054, and issue 2020 for a call with no anchor.  The anchor is
Wednesday 18 March 2026 at 10:30, so the next 5 March is in 2027 and the next
23 March is five days later.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from chronologia import (AstroDate, ImpossibleDateError, extract_candidates,
                         extract_duration, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)
from chronologia.extract import explain, load_lang_spec, nseries
from chronologia.extract.timespan import DateTimeEngine

ISSUE = "https://github.com/TigreGotico/chronologia/issues/"
NAIVE = datetime(2026, 3, 18, 10, 30)
ZONES = [timezone(timedelta(hours=2)), timezone.utc,
         ZoneInfo("America/New_York")]


class _StoppedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 3, 18, 10, 30)


def _stop_the_clock(monkeypatch):
    monkeypatch.setattr(nseries, "datetime", _StoppedClock)


@pytest.mark.parametrize("zone", [None, *ZONES], ids=str)
@pytest.mark.parametrize("lang,text,freq,interval,until", [
    ("en", "every day until 5 march", "DAILY", 1, AstroDate(2027, 3, 5)),
    ("en", "every 3 days until march 5", "DAILY", 3, AstroDate(2027, 3, 5)),
    ("en", "every day until 5 pm on 5 march", "DAILY", 1,
     AstroDate(2027, 3, 5, 17)),
    ("en", "every monday before march 23", "WEEKLY", 1,
     AstroDate(2026, 3, 23)),
    ("it", "ogni 3 giorni prima di 5 marzo", "DAILY", 3,
     AstroDate(2027, 3, 5)),
    ("de", "jeden Tag bis 5. März", "DAILY", 1, AstroDate(2027, 3, 5)),
])
def test_recurrence_until_a_day_with_no_year(lang, text, freq, interval,
                                             until, zone):
    rule = extract_recurrence(text, lang, NAIVE.replace(tzinfo=zone)).recurrence
    assert (rule.freq, rule.interval, rule.until) == (freq, interval, until)
    assert rule.until.tzinfo is None


@pytest.mark.parametrize("zone", ZONES, ids=str)
@pytest.mark.parametrize("read,text", [
    (extract_timespan, "from now until 5 march"),
    (extract_timespans, "5 march and tomorrow at 5 pm"),
    (extract_candidates, "5 march"),
    (extract_duration, "a month and 3 days"),
    (extract_recurrence, "every monday until christmas"),
    (extract_event, "dentist every day until 5 march"),
])
def test_zone_of_the_anchor_changes_no_reader(read, text, zone):
    plain = read(text, "en", anchor=NAIVE)
    assert plain
    assert read(text, "en", anchor=NAIVE.replace(tzinfo=zone)) == plain


@pytest.mark.parametrize("zone", ZONES, ids=str)
def test_zone_of_the_anchor_changes_no_trace(zone):
    spec = load_lang_spec("en")
    anchor = NAIVE.replace(tzinfo=zone)
    day = AstroDate(2027, 3, 5)
    assert DateTimeEngine(spec).resolve("5 march", anchor)[0].value.start == day
    won, = explain("5 march", spec, anchor).winners
    assert won.resolution.value.start == day


# the next Christmas after 29 December 9999 is in the year 10000
@pytest.mark.parametrize("text,anchor", [
    ("3 business days before christmas", datetime(9999, 12, 29, 10, 0)),
    ("3 business days after christmas", datetime(9999, 12, 29, 10, 0)),
    ("3 business days after the monday after christmas",
     datetime(9999, 12, 29, 10, 0)),
    ("3 business days after 1 january 44 bc", NAIVE),
])
def test_business_days_from_a_date_out_of_range(text, anchor):
    assert extract_timespan(text, "en", anchor) is None


@pytest.mark.xfail(strict=True, raises=(AttributeError, OverflowError),
                   reason=ISSUE + "2059")
@pytest.mark.parametrize("read,text", [
    (extract_timespan, "after the end of may"),
    (extract_recurrence, "every easter for 2 weeks"),
])
def test_readers_at_the_end_of_the_calendar(read, text):
    read(text, "en", anchor=datetime(9999, 12, 29, 10, 0))


def test_out_of_range_reference_names_the_reference():
    with pytest.raises(ImpossibleDateError, match="count from is outside"):
        extract_timespan("3 business days after 1 january 44 bc", "en", NAIVE,
                         impossible="raise")


# With no anchor the clock of the machine is read, here NAIVE.  The Friday
# after Wednesday 18 March 2026 is the 20th, and June starts on the 1st.
@pytest.mark.parametrize("text,freq,until", [
    ("every day until 5 march", "DAILY", AstroDate(2027, 3, 5)),
    ("every day until friday", "DAILY", AstroDate(2026, 3, 20)),
    ("every monday until christmas", "WEEKLY", AstroDate(2026, 12, 25)),
    ("every friday until june", "WEEKLY", AstroDate(2026, 6, 1)),
])
def test_recurrence_with_no_anchor_counts_from_now(monkeypatch, text, freq,
                                                   until):
    _stop_the_clock(monkeypatch)
    got = extract_recurrence(text, "en")
    assert (got.recurrence.freq, got.recurrence.until) == (freq, until)
    assert got.remainder == ""


def test_holiday_rule_with_no_anchor_counts_from_now(monkeypatch):
    _stop_the_clock(monkeypatch)
    until = extract_recurrence("every easter until 2030", "en").recurrence.until
    assert until == AstroDate(2030, 1, 1)
    # a year from 18 March 2026
    until = extract_recurrence("every easter for a year", "en").recurrence.until
    assert until == AstroDate(2027, 3, 18, 10, 30)


def test_calendar_length_with_no_anchor_counts_from_now(monkeypatch):
    _stop_the_clock(monkeypatch)
    # 18 March to 18 April is 31 days
    got = extract_recurrence("every day for a month", "en")
    assert (got.recurrence.count, got.remainder) == (31, "")


def _march(day, hour, minute=0):
    return datetime(2026, 3, day, hour, minute, tzinfo=timezone.utc)


def _instants(text):
    got = extract_timespan(text, "en", NAIVE)
    assert got.remainder == ""
    start, end = got.span.start.datetime(), got.span.end.datetime()
    assert start.tzinfo and end.tzinfo
    return start, end


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2051")
@pytest.mark.parametrize("text,start,end", [
    ("from 9:30 to 1 UTC in the afternoon", _march(19, 9, 30),
     _march(19, 13, 1)),
    ("from 10 to 2 UTC in the afternoon", _march(18, 10), _march(18, 14, 1)),
])
def test_zone_before_an_afternoon_keeps_the_half_of_the_day(text, start, end):
    assert _instants(text) == (start, end)


# 9:30 pm CET is 20:30 UTC, and 1 am CET is midnight UTC
@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2056")
@pytest.mark.parametrize("text,start,end", [
    ("tonight from 9:30 UTC to 1 CET", _march(18, 21, 30), _march(19, 0, 1)),
    ("tonight from 9:30 CET to 1 UTC", _march(18, 20, 30), _march(19, 1, 1)),
])
def test_each_bound_after_a_day_part_keeps_its_zone(text, start, end):
    assert _instants(text) == (start, end)
