"""Russian names the hour 1 with "час" and no numeral: "час дня" is 13:00.

Anchors are Monday 1 June 2026 at 09:00, 14:00 and 22:00.  Tuesday is the 2nd.
Issue: https://github.com/TigreGotico/chronologia/issues/2011
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, hour) for hour in (9, 14, 22)], ids="{:%H}".format)


def _bounds(span):
    return span.start.datetime(), span.end.datetime()


@HOURS
@pytest.mark.parametrize("text,day,hour,minute,rest", [
    ("обед завтра в час дня", 2, 13, 0, "обед"),
    ("обед в час дня во вторник", 2, 13, 0, "обед"),
    ("обед девятнадцатого июня в час дня", 19, 13, 0, "обед"),
    ("стрижка на час дня в субботу", 6, 13, 0, "стрижка"),
    ("такси завтра на час дня", 2, 13, 0, "такси"),
    ("поезд третьего июня в час ночи", 3, 1, 0, "поезд"),
    ("обед завтра без четверти час дня", 2, 12, 45, "обед"),
    ("обед завтра без пяти минут час дня", 2, 12, 55, "обед"),
    # an hour with its numeral keeps it
    ("обед завтра в три часа дня", 2, 15, 0, "обед"),
    ("обед завтра в два часа дня", 2, 14, 0, "обед"),
    ("поезд третьего июня в два часа ночи", 3, 2, 0, "поезд"),
])
def test_a_dated_clock(text, day, hour, minute, rest, anchor):
    start = datetime(2026, 6, day, hour, minute)
    span = start, start + timedelta(minutes=1)
    got = extract_timespan(text, "ru", anchor)
    assert (_bounds(got.span), got.remainder) == (span, rest)
    assert [_bounds(m.span) for m in extract_timespans(text, "ru", anchor)] == [span]
    assert _bounds(extract_candidates(text, "ru", anchor)[0].span) == span
    event = extract_event(text, "ru", anchor)
    assert (event.span.start.datetime(), event.summary) == (start, rest)


@pytest.mark.parametrize("hour,afternoon", [(9, 1), (14, 2), (22, 2)])
def test_a_clock_with_no_day_is_the_next_one(hour, afternoon):
    anchor = datetime(2026, 6, 1, hour)
    for text, start, rest in (
            ("напомни мне в час дня", datetime(2026, 6, afternoon, 13), "напомни мне"),
            ("поставь будильник на час дня", datetime(2026, 6, afternoon, 13),
             "поставь будильник"),
            ("час дня", datetime(2026, 6, afternoon, 13), ""),
            ("один час дня", datetime(2026, 6, afternoon, 13), ""),
            ("сейчас час ночи", datetime(2026, 6, 2, 1), "сейчас"),
            ("без четверти час ночи", datetime(2026, 6, 2, 0, 45), ""),
            ("без пяти минут час ночи", datetime(2026, 6, 2, 0, 55), "")):
        got = extract_timespan(text, "ru", anchor)
        assert (got.span.start.datetime(), got.remainder) == (start, rest)


@HOURS
@pytest.mark.parametrize("text,rule", [
    ("каждый день в час дня", "FREQ=DAILY;BYHOUR=13"),
    ("каждый вторник в час дня", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=13")])
def test_a_repeated_clock(text, rule, anchor):
    assert extract_recurrence(text, "ru", anchor).recurrence.to_string() == rule


@HOURS
@pytest.mark.parametrize("text", [
    "второй час ночи", "уже третий час дня", "двенадцатый час ночи", "последний час дня",
    "каждый час дня", "час дня рождения"])
def test_a_ranked_hour_is_not_one_o_clock(text, anchor):
    assert extract_timespan(text, "ru", anchor) is None


@pytest.mark.parametrize("text,start", [
    ("в первом часу дня", datetime(2026, 6, 1, 12)),
    ("в первом часу ночи", datetime(2026, 6, 2, 0)),
    ("во втором часу ночи", datetime(2026, 6, 2, 1))])
def test_the_running_hour_keeps_its_hour(text, start):
    got = extract_timespan(text, "ru", datetime(2026, 6, 1, 9))
    assert _bounds(got.span) == (start, start + timedelta(hours=1))
