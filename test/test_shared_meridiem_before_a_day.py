"""The "pm" behind the end of a clock range belongs to its start too, also when
a day or other words stand behind it: "from 7 to 9 pm on friday".

Expected values are counted by hand from Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(lang, text, hour=0):
    got = extract_timespan(text, lang, _june(1, hour))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("en", "from 7 to 9 pm on friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "from 7 to 9 pm friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "from 7 to 9 pm tomorrow", _june(2, 19), _june(2, 21, 1), ""),
    ("en", "from 7 to 9 pm on june 5", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "from 7 until 9 pm next friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "between 7 and 9 pm on friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "from seven to nine pm on friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "from 7 to 9:30 pm on friday", _june(5, 19), _june(5, 21, 31), ""),
    ("en", "from 7 to 9 o'clock pm on friday", _june(5, 19), _june(5, 21, 1), ""),
    ("en", "we meet from 7 to 9 pm on friday at the office",
     _june(5, 19), _june(5, 21, 1), "we meet at the office"),
    ("en", "tomorrow from 5 to 7 pm meeting with marie",
     _june(2, 17), _june(2, 19, 1), "meeting with marie"),
    ("es", "de 7 a 9 pm el viernes", _june(5, 19), _june(5, 21, 1), ""),
    ("es", "de 7 a 9 de la noche el viernes", _june(5, 19), _june(5, 21, 1), ""),
    ("es", "de 7 a 9 de la noche mañana", _june(2, 19), _june(2, 21, 1), ""),
])
def test_the_start_is_in_the_same_half_of_the_day(lang, text, start, end, rest, hour):
    assert _read(lang, text, hour) == (start, end, rest)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start,end", [
    # "tonight" names the day and the half
    ("en", "from 7 to 9 pm tonight", _june(1, 19), _june(1, 21, 1)),
    ("en", "between 7 and 9 pm tonight", _june(1, 19), _june(1, 21, 1)),
    # the start has its own day
    ("en", "open from 8 on friday to 10 pm on sunday", _june(5, 8), _june(7, 22, 1)),
    ("en", "from 7 on friday to 9 pm on saturday", _june(5, 7), _june(6, 21, 1)),
    ("en", "from 7 on friday to 9 pm saturday", _june(5, 7), _june(6, 21, 1)),
    ("es", "de las 8 del viernes a las 10 pm del domingo",
     _june(5, 8), _june(7, 22, 1)),
    ("en", "from 11 to 1 pm on friday", _june(5, 11), _june(5, 13, 1)),
    ("en", "from 9 to 5 pm on friday", _june(5, 9), _june(5, 17, 1)),
    ("en", "from 10 am to 2 pm on friday", _june(5, 10), _june(5, 14, 1)),
    ("en", "from 7 to 9 am on friday", _june(5, 7), _june(5, 9, 1)),
    ("en", "from 12 to 2 pm on friday", _june(5, 12), _june(5, 14, 1)),
    # "mañana" is the day here, not the morning
    ("es", "de 7 a 9 mañana por la tarde", _june(2, 19), _june(2, 21, 1)),
    ("es", "de 7 a 9 de la mañana del viernes", _june(5, 7), _june(5, 9, 1)),
])
def test_the_start_keeps_its_own_half(lang, text, start, end, hour):
    assert _read(lang, text, hour)[:2] == (start, end)


def _open(issue, *row):
    return pytest.param(*row, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason=f"https://github.com/TigreGotico/chronologia/issues/{issue}"))


@pytest.mark.parametrize("lang,text,start,end", [
    # "до 9 вечера" is no clock
    _open(2156, "ru", "с 7 до 9 вечера в пятницу", _june(5, 19), _june(5, 21, 1)),
    _open(2156, "uk", "з 6 до 8 вечора завтра", _june(2, 18), _june(2, 20, 1)),
    # behind "between", "p.m." is the two words "p" and "m"
    _open(2156, "en", "between 6 and 7 p.m. tomorrow", _june(2, 18), _june(2, 19, 1)),
    _open(2156, "en", "from 11 to 1 am on saturday", _june(6, 23), _june(7, 1, 1)),
])
def test_a_shared_half_that_is_not_read(lang, text, start, end):
    assert _read(lang, text)[:2] == (start, end)


def _after_nine(issue):
    """At 22:04 the range is over, and its start is read in the morning."""
    return pytest.param(22, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason=f"https://github.com/TigreGotico/chronologia/issues/{issue}"))


@pytest.mark.parametrize("hour", [9, 14, _after_nine(1942)])
def test_a_start_that_is_a_clock_by_itself(hour):
    assert _read("es", "de las 7 a las 9 de la noche el viernes", hour) == (
        _june(5, 19), _june(5, 21, 1), "")


@pytest.mark.parametrize("hour", [9, 14, _after_nine(2156)])
def test_at_night_before_a_day(hour):
    assert _read("en", "from 7 to 9 at night on friday", hour) == (
        _june(5, 19), _june(5, 21, 1), "")
