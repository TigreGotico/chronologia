"""A readable text gives a reading or ``None``, never an exception.

Issue 2037.  The anchor is Wednesday 18 March 2026 at 10:30.  A range that
ends at a clock includes that minute, so "until 6:30" ends at 06:31.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import (extract_candidates, extract_recurrence,
                         extract_timespan)

ISSUE = "https://github.com/TigreGotico/chronologia/issues/"
ANCHOR = datetime(2026, 3, 18, 10, 30)
ANCHORS = [ANCHOR.replace(hour=h, minute=m)
           for h, m in ((10, 30), (12, 0), (0, 20), (23, 50))]


def _bounds(text, lang, anchor=ANCHOR):
    got = extract_timespan(text, lang, anchor)
    assert got is not None, text
    return got.span.start.datetime(), got.span.end.datetime()


def _march(day, hour, minute=0, zone=None):
    return datetime(2026, 3, day, hour, minute, tzinfo=zone)


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "at night until 6:30", _march(18, 21), _march(19, 6, 31)),
    ("en", "in the evening until 8:15", _march(18, 18), _march(19, 8, 16)),
    ("en", "in the morning until 10:30", _march(18, 6), _march(18, 10, 31)),
    ("de", "in der Nacht bis 6:30", _march(18, 0), _march(19, 6, 31)),
    ("fr", "la nuit jusqu'à 6:30", _march(18, 0), _march(19, 6, 31)),
])
def test_day_part_until_a_clock_with_minutes(lang, text, start, end):
    assert _bounds(text, lang) == (start, end)
    assert extract_candidates(text, lang, ANCHOR)


def test_morning_until_a_clock_that_has_passed():
    noon = ANCHOR.replace(hour=12, minute=0)
    assert _bounds("in the morning until 10:30", "en", noon) == (
        _march(18, 6), _march(19, 10, 31))


@pytest.mark.parametrize("lang,text", [
    ("de", "von 10 bis 2:30"),
    ("de", "nachts von 10 bis 2:30"),
    ("de", "in der Nacht von 10 bis 2:30"),
    ("de", "heute Abend 10 bis 2:30"),
    ("de", "von 10 bis 2:30 in der Nacht"),
    ("nl", "van 10 tot 2:30"),
    ("nl", "vannacht van 10 tot 2:30"),
    ("nl", "vanavond 10 tot 2:30"),
    ("nl", "van 10 tot 2:30 's nachts"),
    ("en", "6:30 to 6.30 at night"),
])
@pytest.mark.parametrize("anchor", ANCHORS)
def test_range_to_a_clock_with_minutes_ends_there(lang, text, anchor):
    """The bounds have their own issue (2050), so only a reading is asserted."""
    assert extract_timespan(text, lang, anchor) is not None
    assert extract_candidates(text, lang, anchor)


CET = timezone(timedelta(hours=1))
UTC = timezone.utc


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "tonight from 9:30 to 1 CET",
     _march(18, 21, 30, CET), _march(19, 1, 1, CET)),
    ("en", "tonight from 9:30 CET to 1",
     _march(18, 21, 30, CET), _march(19, 1, 1, CET)),
    ("en", "from 9:30 to 1 CET tonight",
     _march(18, 21, 30, CET), _march(19, 1, 1, CET)),
    ("en", "this afternoon from 2 to 4 UTC",
     _march(18, 14, 0, UTC), _march(18, 16, 1, UTC)),
    ("en", "this afternoon from 2 UTC to 4",
     _march(18, 14, 0, UTC), _march(18, 16, 1, UTC)),
    ("de", "heute Abend von 9 bis 11 MEZ",
     _march(18, 21, 0, CET), _march(18, 23, 1, CET)),
])
def test_day_part_range_with_a_zone_on_one_bound(lang, text, start, end):
    got = extract_timespan(text, lang, ANCHOR)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (start, end)
    assert got.span.start.tzinfo is not None
    assert got.remainder == ""


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2050")
@pytest.mark.parametrize("lang,text", [
    ("en", "tonight from 10 to 2:30"),
    ("de", "heute Abend von 10 bis 2:30"),
    ("nl", "vanavond van 10 tot 2:30"),
])
def test_day_part_sets_the_half_of_a_bare_start_hour(lang, text):
    assert _bounds(text, lang) == (_march(18, 22), _march(19, 2, 31))


def test_zone_before_a_night_word_keeps_the_half_of_the_day():
    assert _bounds("dalle 10 alle 10:30 UTC di notte", "it") == (
        _march(18, 22, 0, UTC), _march(18, 22, 31, UTC))


# a timedelta holds 999 999 999 days, a datetime ends with the year 9999
PAST_REACH = [
    ("en", "999999999 weeks before christmas"),
    ("en", "999999999 weeks after christmas"),
    ("de", "999999999 Wochen vor Weihnachten"),
    ("en", "99999999999 days before christmas"),
    ("en", "999999999999999999 hours after tomorrow"),
    ("en", "nine hundred ninety nine trillion minutes before monday"),
    ("de", "neunhundert Billionen Stunden vor Weihnachten"),
    ("en", "999999999 weeks ago"),
    ("en", "in 3 days and 999999999 weeks"),
    ("en", "the next 3 weeks and 99999999999 days"),
    ("en", "999999 fridays from now"),
    ("en", "999999 mondays ago"),
    ("en", "999999 weekends ago"),
    ("en", "the 999999 monday after the 5th"),
]


@pytest.mark.parametrize("lang,text", PAST_REACH)
def test_count_past_reach_has_no_reading(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None
    extract_candidates(text, lang, ANCHOR)


@pytest.mark.parametrize("text,day", [
    # 18 March + 3 days + 14 days
    ("in 3 days and 2 weeks", datetime(2026, 4, 4, 10, 30)),
    # Fridays 20 March, 27 March, 3 April
    ("3 fridays from now", datetime(2026, 4, 3)),
    # 25 December 2026 - 14 days
    ("2 weeks before christmas", datetime(2026, 12, 11)),
    # the weekend of 14 March is one ago, 7 March is two ago
    ("2 weekends ago", datetime(2026, 3, 7)),
])
def test_count_within_reach_reads(text, day):
    assert _bounds(text, "en")[0] == day


def test_next_span_with_a_second_count():
    # 21 + 2 days after 18 March
    assert _bounds("the next 3 weeks and 2 days", "en") == (
        datetime(2026, 3, 18), datetime(2026, 4, 10))


@pytest.mark.xfail(strict=True, raises=ValueError, reason=ISSUE + "2046")
@pytest.mark.parametrize("text", ["every 2 weeks for 9999999 times",
                                  "every monday for 9999999 weeks"])
def test_recurrence_count_past_the_ceiling(text):
    extract_recurrence(text, "en", ANCHOR)


def test_deep_time_number_past_the_reach_of_a_float():
    """Deep time counts back from 1950, and a float ends near 1.8e308.

    The start may be one unit too early (issue 2667).
    """
    count = 10 ** 400 - 1
    start = extract_timespan(f"{count} million years ago", "en",
                             ANCHOR).span.start.year
    assert 0 <= 1950 - count * 10 ** 6 - start <= 10 ** 6
