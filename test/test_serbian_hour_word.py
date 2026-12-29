"""The Serbian hour word "čas" beside "sat", in both scripts."""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan)

ANCHOR = datetime(2026, 6, 1, 14, 0)  # a Monday
CYRILLIC = str.maketrans("abvgdđežzijklmnoprstćufhcčšŽPSURDI",
                         "абвгдђежзијклмнопрстћуфхцчшЖПСУРДИ")


def _cyrillic(text):
    for latin, letter in (("lj", "љ"), ("nj", "њ"), ("dž", "џ")):
        text = text.replace(latin, letter)
    return text.translate(CYRILLIC)


SCRIPTS = pytest.mark.parametrize("script", [str, _cyrillic], ids=["latin", "cyrillic"])


def _at(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _start(text, anchor=ANCHOR):
    got = extract_timespan(text, "sr", anchor)
    return got and got.span.start.replace(tzinfo=None)


@SCRIPTS
@pytest.mark.parametrize("text,start", [
    ("u 8 časova uveče", _at(1, 20)),
    ("u tri časa popodne", _at(1, 15)),
    ("sutra u jedan čas popodne", _at(2, 13)),
    ("sastanak je sutra u 14 časova", _at(2, 14)),
    ("u petak u 22 časa", _at(5, 22)),
    ("sutra u 21 čas", _at(2, 21)),
    ("u 9 časova ujutru", _at(2, 9)),
    ("sutra 8 časova", _at(2, 8)),
    # a length
    ("za dva časa", _at(1, 16)),
    ("za 48 časova", _at(3, 14)),
    ("pre dva časa", _at(1, 12)),
    ("pre pet časova", _at(1, 9)),
    # a clock in another zone; the anchor is naive, so the hour stays as written
    ("sutra u 14 časova po njujorškom vremenu", _at(2, 14)),
])
def test_the_hour_word(text, start, script):
    assert _start(script(text)) == start


@pytest.mark.parametrize("anchor", [_at(1, h) for h in (7, 9, 14, 19)])
def test_an_evening_hour_at_each_hour_of_the_day(anchor):
    assert _start("u 8 časova uveče", anchor) == _at(1, 20)


@SCRIPTS
@pytest.mark.parametrize("text,start,end", [
    ("sutra od 8 do 16 časova", _at(2, 8), _at(2, 16, 1)),
    ("u utorak od 22,00 časa do 6,00 časova", _at(2, 22), _at(3, 6, 1)),
    ("od 8 do 10 časova uveče", _at(1, 20), _at(1, 22, 1)),
])
def test_a_range(text, start, end, script):
    got = extract_timespan(script(text), "sr", ANCHOR)
    assert (got.span.start, got.span.end) == (start, end)


@SCRIPTS
def test_the_zone_of_a_city(script):
    got = extract_timespan(script("sutra u 14 časova po njujorškom vremenu"), "sr", ANCHOR)
    assert got.span.start.replace(tzinfo=None) == _at(2, 14)
    assert got.span.start.utcoffset() == timedelta(hours=-4)


@SCRIPTS
def test_every_evening(script):
    got = extract_recurrence(script("svaki dan u 8 časova uveče"), "sr", ANCHOR)
    assert got[0].to_string() == "FREQ=DAILY;BYHOUR=20"


@SCRIPTS
def test_the_length_of_an_event(script):
    got = extract_event(script("sastanak sutra u 10 časova traje dva časa"), "sr", ANCHOR)
    assert (got.span.start.replace(tzinfo=None), got.duration) == (_at(2, 10), timedelta(hours=2))


@SCRIPTS
@pytest.mark.parametrize("text,start", [
    ("čas engleskog u 8", _at(1, 20)),
    ("u 8 je čas matematike", _at(1, 20)),
    ("drugi čas", None),
    ("poslednji čas", None),
    ("sledeći čas", None),
    ("u isti čas", None),
    ("ovog časa", None),
    ("raspored časova", None),
    ("posle časova", None),
    # "in a moment", and no hour
    ("za čas", None),
    ("vraćam se za čas", None),
])
def test_a_lesson_or_a_moment(text, start, script):
    assert _start(script(text)) == start


def _sat(text):
    return text.replace("časova", "sati").replace("časa", "sata")


COUNTS = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/2447")
HOUR_WORDS = pytest.mark.parametrize("word", [str, _sat], ids=["čas", "sat"])


@COUNTS
@HOUR_WORDS
@pytest.mark.parametrize("text,start,end", [
    ("imam dva časa danas", _at(1, 0), _at(2, 0)),
    ("imam tri časa u sredu", _at(3, 0), _at(4, 0)),
    ("imam 5 časova u petak", _at(5, 0), _at(6, 0)),
    ("dva časa klavira sutra", _at(2, 0), _at(3, 0)),
    ("film traje dva časa i počinje u 8", _at(1, 20), _at(1, 20, 1)),
    ("sastanak sutra u 10 časova traje dva časa", _at(2, 10), _at(2, 10, 1)),
])
def test_a_count_of_hours_is_no_clock(text, start, end, word):
    got = extract_timespan(word(text), "sr", ANCHOR)
    assert (got.span.start, got.span.end) == (start, end)


@COUNTS
@HOUR_WORDS
@pytest.mark.parametrize("text", ["dva časa", "traje dva časa"])
def test_a_count_of_hours_alone_is_no_date(text, word):
    assert _start(word(text)) is None
