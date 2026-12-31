"""French "a. m." and "p. m." name the half of the day: "cinq p. m." is 17:00.

Issue #2594.  Anchors are Monday 1 June 2026 at 09:00, 14:00 and 22:00.  Tuesday is the 2nd.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, hour) for hour in (9, 14, 22)], ids="{:%H}".format)

DATED = [
    ("alarme cinq p. m. mardi", 2, 17, 0, "alarme"),
    ("alarme cinq p.m. mardi", 2, 17, 0, "alarme"),
    ("réveil mardi à 6 pm", 2, 18, 0, "réveil"),
    ("réunion demain à sept p. m.", 2, 19, 0, "réunion"),
    ("réunion demain à deux heures pm", 2, 14, 0, "réunion"),
    ("réunion mardi à neuf heures trente p. m.", 2, 21, 30, "réunion"),
    ("réveil demain à cinq a. m.", 2, 5, 0, "réveil"),
    ("réveil demain à 6:15 am", 2, 6, 15, "réveil"),
    ("déjeuner demain à 12 p.m.", 2, 12, 0, "déjeuner"),
    ("réveil demain à 12 a.m.", 2, 0, 0, "réveil"),
]


def _bounds(span):
    return span.start.datetime(), span.end.datetime()


@HOURS
@pytest.mark.parametrize("text,day,hour,minute,rest", DATED)
def test_a_dated_clock(text, day, hour, minute, rest, anchor):
    start = datetime(2026, 6, day, hour, minute)
    span = start, start + timedelta(minutes=1)
    got = extract_timespan(text, "fr", anchor)
    assert (_bounds(got.span), got.remainder) == (span, rest)
    assert [_bounds(m.span) for m in extract_timespans(text, "fr", anchor)] == [span]
    assert _bounds(extract_candidates(text, "fr", anchor)[0].span) == span
    event = extract_event(text, "fr", anchor)
    assert (event.span.start.datetime(), event.summary) == (start, rest)


@pytest.mark.parametrize("hour,day", [(9, 1), (14, 1), (22, 2)])
@pytest.mark.parametrize("text,rest", [
    ("dis-moi quand il est cinq p. m.", "dis-moi quand il est"),
    ("cinq pm", None),
    ("supprimer mon alarme de cinq p.m.", "supprimer mon alarme de")])
def test_a_clock_with_no_day_is_the_next_one(text, rest, hour, day):
    got = extract_timespan(text, "fr", datetime(2026, 6, 1, hour))
    assert (got.span.start.datetime(), got.remainder or None) == (
        datetime(2026, 6, day, 17), rest)


@HOURS
def test_the_mark_holds_for_both_ends_of_a_range(anchor):
    got = extract_timespan("réunion mardi entre six et sept p. m.", "fr", anchor)
    assert _bounds(got.span) == (datetime(2026, 6, 2, 18), datetime(2026, 6, 2, 19, 1))


@HOURS
@pytest.mark.parametrize("text,rule", [
    ("tous les jours à cinq p. m.", "FREQ=DAILY;BYHOUR=17"),
    ("tous les mardis à 6 am", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=6")])
def test_a_repeated_clock(text, rule, anchor):
    assert extract_recurrence(text, "fr", anchor).recurrence.to_string() == rule


@HOURS
@pytest.mark.parametrize("text", [
    "le pm a parlé", "cinq pages", "il a 12 amis", "3 pms", "je suis pm"])
def test_no_clock(text, anchor):
    assert extract_timespan(text, "fr", anchor) is None


@HOURS
@pytest.mark.parametrize("text", ["demain à sept trente p. m.", "demain à sept et demie p. m."])
@pytest.mark.xfail(strict=True, reason="chronologia issue 2597")
def test_spelled_minutes_with_no_hour_word(text, anchor):
    assert extract_timespan(text, "fr", anchor).span.start.datetime() == datetime(2026, 6, 2, 19, 30)
