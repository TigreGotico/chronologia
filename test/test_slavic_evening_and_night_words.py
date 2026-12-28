"""Slavic words for "tonight", "every evening" and "every night" (#2343).

Bands: Unicode CLDR 47 day periods.  Anchor Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

HOURS = pytest.mark.parametrize("hour", [9, 14])


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("hr", "večeras", _june(1, 18), _june(1, 21)),
    ("sr", "večeras", _june(1, 18), _june(1, 21)),
    ("sr", "вечерас", _june(1, 18), _june(1, 21)),
    ("bg", "довечера", _june(1, 18), _june(1, 22)),
    ("ru", "каждый вечер", _june(1, 18), _june(2, 0)),
    ("uk", "щовечора", _june(1, 18), _june(2, 0)),
    ("uk", "кожного вечора", _june(1, 18), _june(2, 0)),
    ("hr", "svaku večer", _june(1, 18), _june(1, 21)),
    ("sr", "свако вече", _june(1, 18), _june(1, 21)),
    ("cs", "každou noc", _june(1, 22), _june(2, 4)),
    ("sk", "každú noc", _june(1, 22), _june(2, 4)),
    ("bg", "всяка нощ", _june(1, 22), _june(2, 4)),
    ("hr", "svake noći", _june(1, 21), _june(2, 4)),
    ("hr", "vidimo se večeras u 8", _june(1, 20), _june(1, 20, 1)),
    ("sr", "вечерас од 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("bg", "довечера от 8 до 10", _june(1, 20), _june(1, 22, 1)),
])
def test_the_band_of_the_word(lang, text, start, end, hour):
    rest = "vidimo se" if text.startswith("vidimo") else ""
    assert _read(lang, text, _june(1, hour)) == (start, end, rest)


@pytest.mark.parametrize("lang,text,day,hour", [
    ("ru", "каждый вечер в 8", 2, 20),
    ("uk", "щовечора о 8", 2, 20),
    ("cs", "každou noc v 11", 1, 23),
    ("cs", "každou noc ve 2", 2, 2),
    ("sk", "každú noc o 11", 1, 23),
    ("bg", "всяка нощ в 11", 1, 23),
    ("bg", "всяка нощ в 2", 2, 2),
    ("hr", "svake večeri u 8", 2, 20),
    ("hr", "svaku noć u 11", 1, 23),
    ("sr", "сваке ноћи у 2", 2, 2),
])
def test_an_hour_beside_the_word_at_22_30(lang, text, day, hour):
    assert _read(lang, text, _june(1, 22, 30)) == (
        _june(day, hour), _june(day, hour, 1), "")


@pytest.mark.parametrize("lang,text,rest", [
    ("hr", "večer poezije 5. lipnja", "večer poezije"),
    ("sr", "вече поезије 5. јуна", "вече поезије"),
])
def test_the_noun_for_evening_leaves_the_date(lang, text, rest):
    assert _read(lang, text, _june(1, 9)) == (_june(5, 0), _june(6, 0), rest)


@pytest.mark.xfail(strict=True, reason="#2352: the hours stay unread")
@pytest.mark.parametrize("lang,text,start,end", [
    ("ru", "каждый вечер с 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("ru", "сегодня вечером с 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("uk", "щовечора з 8 до 10", _june(1, 20), _june(1, 22, 1)),
])
def test_bare_hours_behind_the_word(lang, text, start, end):
    assert _read(lang, text, _june(1, 9)) == (start, end, "")


@pytest.mark.xfail(strict=True, reason="#2359: the zone phrase hides the clock")
@pytest.mark.parametrize("lang,text,rest", [
    ("sr", "večeras imamo sastanak u deset sati uveče po londonskom vremenu",
     "imamo sastanak po londonskom vremenu"),
    ("sr", "uveče imamo sastanak u deset sati uveče po londonskom vremenu",
     "imamo sastanak po londonskom vremenu"),
])
def test_a_zone_phrase_behind_the_clock(lang, text, rest):
    assert _read(lang, text, _june(1, 9)) == (
        _june(1, 22), _june(1, 22, 1), rest)
