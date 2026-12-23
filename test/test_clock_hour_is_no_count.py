# -*- coding: utf-8 -*-
"""The hour of a clock is not part of the length that follows it.

Danish says "møde halv tre en halv time", a meeting at half past two that lasts
half an hour; Bokmål, Nynorsk, Swedish, Dutch, Finnish and Estonian say it with
an "and".  Anchor: Wednesday 2026-12-09 10:00.  Every expected value is the
clock that the words name and the length that the words name.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event, extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 12, 9, 10, 0)
MINUTE = timedelta(minutes=1)


def _xfail(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError,
                             reason=f"chronologia#{issue}")


def _event(text, lang):
    event = extract_event(text, lang, ANCHOR)
    assert event is not None, f"{text!r} gives no event"
    return event.span.start, event.span.end


def _length(text, lang):
    res = extract_duration(text, lang)
    assert res is not None, f"{text!r} has no length"
    return res.duration


def _span(text, lang):
    res = extract_timespan(text, lang, ANCHOR)
    assert res is not None, f"{text!r} did not parse"
    return res[0].start, res[0].end


@_xfail(1955)
@pytest.mark.parametrize("text,lang,hour,minute", [
    ("møde klokken halv tre en halv time", "da", 14, 30),
    ("møde halv tre en halv time", "da", 14, 30),
    ("møde halv fem en halv time", "da", 16, 30),
    ("møde klokken kvart over fem en halv time", "da", 17, 15),
    ("møde klokken ti over fem en halv time", "da", 17, 10),
    ("møde ti i fem en halv time", "da", 16, 50),
    ("møde halv tre og en halv time", "da", 14, 30),
    ("møde klokken fem og en halv time", "da", 17, 0),
    ("møte klokka halv tre og en halv time pause", "nb", 14, 30),
    ("møte kvart på fem og en halv time", "nb", 16, 45),
    ("møte klokka fem og en halv time", "nb", 17, 0),
    ("møte halv tre og ein halv time", "nn", 14, 30),
    ("möte klockan halv tre och en halv timme fika", "sv", 14, 30),
    ("möte tio över fem och en halv timme", "sv", 17, 10),
    ("vergadering half drie en een half uur pauze", "nl", 14, 30),
    ("vergadering kwart over twee en een half uur pauze", "nl", 14, 15),
    ("puoli kolme ja puoli tuntia", "fi", 14, 30),
    ("pool kolm ja pool tundi", "et", 14, 30),
])
def test_half_an_hour_after_a_clock(text, lang, hour, minute):
    start = AstroDate(2026, 12, 9, hour, minute)
    assert _event(text, lang) == (start, start + 30 * MINUTE)
    assert _length(text, lang) == 30 * MINUTE


@_xfail(1955)
@pytest.mark.parametrize("text,lang", [
    ("klokken er fem en halv time", "da"),
    ("klokken er præcis fem en halv time", "da"),
    ("klokka er nøyaktig fem og en halv time", "nb"),
    ("klokka er nøyaktig fem og ein halv time", "nn"),
    ("klockan är fem och en halv timme", "sv"),
    ("ti over fem en halv time", "da"),
    ("møde uge 51 en halv time", "da"),
])
def test_length_after_a_number_that_stands_alone(text, lang):
    assert _length(text, lang) == 30 * MINUTE


@_xfail(1955)
def test_length_after_a_year():
    text = "møde i 2027 en halv time"
    assert _length(text, "da") == 30 * MINUTE
    assert _span(text, "da") == (AstroDate(2027, 1, 1), AstroDate(2028, 1, 1))


@_xfail(1955)
def test_weekly_rule_keeps_the_clock_before_the_length():
    event = extract_event("hver mandag klokken halv fem en halv time", "da",
                          ANCHOR)
    assert (event.recurrence is not None
            and str(event.recurrence)
            == "FREQ=WEEKLY;BYDAY=MO;BYHOUR=4;BYMINUTE=30")


@_xfail(1957)
@pytest.mark.parametrize("text", [
    "לפני שתיים וחצי היום",
    "בעוד שתיים וחצי היום",
])
def test_he_today_is_no_unit_of_a_count(text):
    """"היום" is "today" and "the day".  A count of two and a half takes the
    plural "ימים", so the words before "היום" are the clock 2:30."""
    start, end = _span(text, "he")
    assert AstroDate(2026, 12, 9) <= start and end <= AstroDate(2026, 12, 10)


@_xfail(1957)
@pytest.mark.parametrize("text", [
    "לפני שתיים וחצי יום שני",
    "לפני שתיים וחצי, יום שני",
])
def test_he_monday_is_no_unit_of_a_count(text):
    """"יום שני" is Monday, and the Monday after the anchor is 2026-12-14."""
    start, end = _span(text, "he")
    assert AstroDate(2026, 12, 14) <= start and end <= AstroDate(2026, 12, 15)


@_xfail(1957)
def test_kab_today_is_no_unit_of_a_count():
    """"tlata d wezgen" is half past three and "ass-a" is today."""
    assert _span("tlata d wezgen ass-a", "kab")[0] == AstroDate(
        2026, 12, 9, 15, 30)
    start = _span("seg tlata d wezgen ass-a", "kab")[0]
    assert (start.day, start.hour % 12, start.minute) == (9, 3, 30)


@_xfail(1958)
@pytest.mark.parametrize("text,start,length", [
    ("møte klokka 17 et kvarter", (9, 17), 15 * MINUTE),
    ("møte klokka to i et kvarter", (9, 14), 15 * MINUTE),
    ("møte i morgen klokka 14 i et kvarter", (10, 14), 15 * MINUTE),
    ("møte klokka to i et minutt", (9, 14), MINUTE),
    ("møte klokka 17 et døgn", (9, 17), 24 * 60 * MINUTE),
])
def test_nb_article_starts_a_count_of_its_own(text, start, length):
    start = AstroDate(2026, 12, *start, 0)
    assert _length(text, "nb") == length
    assert _event(text, "nb") == (start, start + length)


# -- What stays as it is ---------------------------------------------------

@pytest.mark.parametrize("text,lang", [
    ("om to en halv time", "da"),
    ("om 2 en halv time", "da"),
    ("om 2 og en halv time", "da"),
    ("om to og en halv time", "nb"),
    ("om två och en halv timme", "sv"),
    ("over twee en een half uur", "nl"),
    ("בעוד שתיים וחצי שעות", "he"),
    ("in two and a half hours", "en"),
])
def test_an_offset_counts_the_half(text, lang):
    assert _span(text, lang)[0] == AstroDate(2026, 12, 9, 12, 30)


@pytest.mark.parametrize("text,length", [
    ("two to two and a half hours", 150 * MINUTE),
    ("between two and two and a half hours", 150 * MINUTE),
    ("estimated at two and a half hours", 150 * MINUTE),
    ("he reached mile 20 after two and a half hours", 150 * MINUTE),
    ("in the fourth quarter after two and a half hours", 150 * MINUTE),
    ("three quarters of an hour", 45 * MINUTE),
    ("half of an hour", 30 * MINUTE),
    ("1.5 of an hour", 90 * MINUTE),
])
def test_en_lengths_keep_the_whole_count(text, length):
    assert _length(text, "en") == length


def test_he_after_a_clock_today_stays_on_today():
    start, end = _span("אחרי שתיים וחצי היום", "he")
    assert AstroDate(2026, 12, 9) <= start and end <= AstroDate(2026, 12, 10)


def test_abbreviated_clock_marker_keeps_the_hour():
    assert _span("møde kl. 14 og en halv time", "da")[0] == AstroDate(
        2026, 12, 9, 14, 0)

