# -*- coding: utf-8 -*-
"""Danish, Bokmål and Swedish timer phrases from chronologia#1868.

Anchor: Wednesday 2026-12-09 10:00, the anchor of the issue.  Every expected
value is anchor arithmetic, or the morning band of the Unicode CLDR 47
day-period rules (locale ``no``: 06:00 to 10:00; ``da`` and ``sv``: 05:00 to
10:00).  The sources of the words are in the headers of the ``.voc`` files.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 12, 9, 10, 0)
MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)


def _start(text, lang):
    res = extract_timespan(text, lang, ANCHOR)
    assert res is not None, f"{text!r} did not parse"
    assert res.remainder == "", f"{text!r} left {res.remainder!r}"
    return res[0].start


def _band(text, lang):
    res = extract_timespan(text, lang, ANCHOR)
    assert res is not None, f"{text!r} did not parse"
    assert res.remainder == "", f"{text!r} left {res.remainder!r}"
    return res[0].start, res[0].end


@pytest.mark.parametrize("text,day", [
    ("i morgen tidlig", 10),
    ("imorgen tidlig", 10),
    ("i dag tidlig", 9),
    ("på lørdag morgen", 12),
    ("lørdag morgen", 12),
    ("neste lørdag morgen", 12),
    ("forrige lørdag morgen", 5),
])
def test_nb_morning_after_a_day(text, day):
    assert _band(text, "nb") == (AstroDate(2026, 12, day, 6, 0),
                                 AstroDate(2026, 12, day, 10, 0))


@pytest.mark.parametrize("text,hour", [
    ("lørdag morgen klokka 8", 8),
    ("på lørdag morgen klokka sju", 7),
])
def test_nb_weekday_morning_with_a_clock(text, hour):
    assert _start(text, "nb") == AstroDate(2026, 12, 12, hour, 0)


@pytest.mark.parametrize("text,lang,delta", [
    ("om en halvtime", "nb", 30 * MINUTE),
    ("om en halv time", "nb", 30 * MINUTE),
    ("for en halvtime siden", "nb", -30 * MINUTE),
    ("om en halv time", "da", 30 * MINUTE),
    ("for en halv time siden", "da", -30 * MINUTE),
    ("om ein halv time", "nn", 30 * MINUTE),
])
def test_half_an_hour_offset(text, lang, delta):
    assert _start(text, lang) == AstroDate.from_datetime(ANCHOR + delta)


@pytest.mark.parametrize("text,lang,delta", [
    ("om en och en halv timme", "sv", 90 * MINUTE),
    ("om två och en halv timme", "sv", 150 * MINUTE),
    ("om en og en halv time", "da", 90 * MINUTE),
    ("om to og en halv time", "da", 150 * MINUTE),
    ("om en og en halv time", "nb", 90 * MINUTE),
    ("om to og en halv time", "nb", 150 * MINUTE),
    ("om ein og ein halv time", "nn", 90 * MINUTE),
])
def test_count_and_a_half_offset(text, lang, delta):
    assert _start(text, lang) == AstroDate.from_datetime(ANCHOR + delta)


@pytest.mark.parametrize("text,lang,delta", [
    ("om et kvarter", "da", 15 * MINUTE),
    ("om et kvarter", "nb", 15 * MINUTE),
    ("om tre kvarter", "da", 45 * MINUTE),
    ("om tre kvarter", "nb", 45 * MINUTE),
    ("for et kvarter siden", "da", -15 * MINUTE),
    ("om en time og et kvarter", "da", 75 * MINUTE),
])
def test_quarter_of_an_hour_offset(text, lang, delta):
    assert _start(text, lang) == AstroDate.from_datetime(ANCHOR + delta)


@pytest.mark.parametrize("text,lang,delta", [
    ("om et døgn", "da", 24 * HOUR),
    ("om et døgn", "nb", 24 * HOUR),
    ("om ett dygn", "sv", 24 * HOUR),
    ("om to døgn", "da", 48 * HOUR),
    ("om to døgn", "nb", 48 * HOUR),
    ("om två dygn", "sv", 48 * HOUR),
])
def test_day_and_night_offset(text, lang, delta):
    assert _start(text, lang) == AstroDate.from_datetime(ANCHOR + delta)


@pytest.mark.parametrize("text,lang,length", [
    ("en halvtime", "nb", 30 * MINUTE),
    ("et kvarter", "da", 15 * MINUTE),
    ("et kvarter", "nb", 15 * MINUTE),
    ("tre kvarter", "da", 45 * MINUTE),
    ("et døgn", "da", 24 * HOUR),
    ("et døgn", "nb", 24 * HOUR),
    ("ett dygn", "sv", 24 * HOUR),
])
def test_length(text, lang, length):
    res = extract_duration(text, lang)
    assert res is not None, f"{text!r} has no length"
    assert (res.duration, res.remainder) == (length, "")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1961")
@pytest.mark.parametrize("text,day", [
    ("denne morgen", 9),
    ("neste morgen", 10),
])
def test_nb_morning_after_a_relative_marker(text, day):
    """NAOB "morgen": "mit sidste arvestykke blev denne morgen mig for gæld
    berøvet" (https://naob.no/ordbok/morgen); NAOB "neste": "neste morgen
    ligger det en brun konvolutt" (https://naob.no/ordbok/neste_2)."""
    assert _band(text, "nb") == (AstroDate(2026, 12, day, 6, 0),
                                 AstroDate(2026, 12, day, 10, 0))


# -- What stays as it is ---------------------------------------------------

@pytest.mark.parametrize("text,rest", [
    ("morgen", ""),
    ("i morgen", ""),
    ("altfor tidlig i morgen", "altfor tidlig"),
])
def test_nb_morgen_is_tomorrow(text, rest):
    res = extract_timespan(text, "nb", ANCHOR)
    assert (res[0].start, res[0].end) == (AstroDate(2026, 12, 10),
                                          AstroDate(2026, 12, 11))
    assert res.remainder == rest


@pytest.mark.parametrize("text,day,rest", [
    ("i dag morgen", 9, "morgen"),
    ("i går morgen", 8, "morgen"),
    ("lørdag tidlig", 12, "tidlig"),
])
def test_nb_part_that_needs_another_day_word_is_left_over(text, day, rest):
    """No dictionary lists "morgen" after a day word or "tidlig" after a
    weekday: the day reads, and the unread word stays in the remainder."""
    res = extract_timespan(text, "nb", ANCHOR)
    assert (res[0].start, res[0].end) == (AstroDate(2026, 12, day),
                                          AstroDate(2026, 12, day + 1))
    assert res.remainder == rest


def test_nb_tidlig_before_the_day_is_left_over():
    """Bokmålsordboka and NAOB list "i morgen tidlig" and not "tidlig i
    morgen", and "tidlig" is also "in good time": the day reads, and the
    unread word stays in the remainder."""
    res = extract_timespan("tidlig i morgen", "nb", ANCHOR)
    assert (res[0].start, res[0].end) == (AstroDate(2026, 12, 10),
                                          AstroDate(2026, 12, 11))
    assert res.remainder == "tidlig"


def test_nb_morgen_after_a_comma_is_not_the_weekday_morning():
    res = extract_timespan("på lørdag, morgen", "nb", ANCHOR)
    assert (res[0].start, res[0].end) == (AstroDate(2026, 12, 12),
                                          AstroDate(2026, 12, 13))


@pytest.mark.parametrize("text", ["for tidlig", "han kom altfor tidlig"])
def test_nb_bare_tidlig_is_no_date(text):
    assert extract_timespan(text, "nb", ANCHOR) is None


@pytest.mark.parametrize("text,start,end", [
    ("i morgen tidlig", (10, 5), (10, 10)),
    ("på lørdag morgen", (12, 5), (12, 10)),
    # said at 10:00, when the morning of the 9th has ended
    ("morgen", (10, 5), (10, 10)),
])
def test_da_morning_is_unchanged(text, start, end):
    assert _band(text, "da") == (AstroDate(2026, 12, *start, 0),
                                 AstroDate(2026, 12, *end, 0))


def test_da_i_morgen_is_tomorrow():
    assert _band("i morgen", "da") == (AstroDate(2026, 12, 10),
                                       AstroDate(2026, 12, 11))


@pytest.mark.parametrize("text,lang", [
    ("halv fem", "da"), ("halv fem", "nb"), ("halv fem", "nn"),
    ("halv fem", "sv")])
def test_halv_before_an_hour_is_still_the_clock(text, lang):
    assert _start(text, lang) == AstroDate(2026, 12, 9, 16, 30)


@pytest.mark.parametrize("text", ["kvart time", "kvart år"])
def test_nn_kvart_before_a_unit_is_no_quarter(text):
    """Nynorsk "kvart" is "every": it counts no quarter of the unit."""
    assert extract_timespan(text, "nn", ANCHOR) is None
    assert extract_duration(text, "nn") is None


@pytest.mark.parametrize("text,lang,rest", [
    ("møde klokken fem en halv time", "da", "møde en halv time"),
    ("klokken fem en halv time", "da", "en halv time"),
])
def test_count_after_a_clock_marker_keeps_the_hour(text, lang, rest):
    res = extract_timespan(text, lang, ANCHOR)
    assert (res[0].start, res.remainder) == (AstroDate(2026, 12, 9, 17, 0),
                                             rest)


def test_he_half_past_two_before_a_weekday():
    """Hebrew "at half past two, Monday": "יום" after the half is no unit of
    a count.  The Monday after the anchor is 2026-12-14."""
    assert _start("בשעה שתיים וחצי יום שני", "he") == AstroDate(2026, 12, 14,
                                                               2, 30)
