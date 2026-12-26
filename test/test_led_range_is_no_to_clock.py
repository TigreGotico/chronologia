"""Behind a range word "9 to 11" is a range, and no nine minutes to eleven.

Expected values are counted by hand from Monday 1 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("text,start,end,remainder", [
    ("from 9 to 11 on june 5", _june(5), _june(6), "from 9 to 11"),
    ("from 9 to 11 on june 5 and june 6", _june(5), _june(6),
     "from 9 to 11 and june 6"),
    ("from 9 to 5 on the 14th", _june(14), _june(15), "from 9 to 5"),
    ("from monday to friday from 9 to 18", _june(1), _june(6), "from 9 to 18"),
    ("from monday to friday from 9 to 5", _june(1), _june(6), "from 9 to 5"),
    ("friday from 9 to 18 and saturday from 10 to 13", _june(5), _june(6),
     "from 9 to 18 and saturday from 10 to 13"),
])
def test_a_range_beside_its_day_is_no_clock(text, start, end, remainder):
    # the hours on that day are #1962
    assert _read(text, "en") == (start, end, remainder)


@pytest.mark.parametrize("lang,text", [
    ("en", "open from ten to nine every day"),
    ("ga", "ó 9 go dtí 5"),
])
def test_a_range_with_no_reading_is_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,day", [
    ("cs", "od 9 do 11 5. června", _june(5)),
    ("hr", "od 9 do 11 5. lipnja", _june(5)),
])
@pytest.mark.xfail(strict=True, reason="#2157")
def test_a_range_before_its_date_starts_at_its_first_hour(lang, text, day):
    assert _read(text, lang)[0] in (day, day + timedelta(hours=9))


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "friday from 9 to 5", _june(5, 9), _june(5, 17, 1)),
    ("en", "from 9 to 5 on friday", _june(5, 9), _june(5, 17, 1)),
    ("en", "open from 9 to 18", _june(1, 9), _june(1, 18, 1)),
    ("en", "from 1 to 5 december", datetime(2026, 12, 1), datetime(2026, 12, 6)),
    ("cs", "od 9 do 5", _june(1, 9), _june(1, 17, 1)),
    ("hr", "u petak od 9 do 5", _june(5, 9), _june(5, 17, 1)),
    ("sr", "отворено од 9 до 18", _june(1, 9), _june(1, 18, 1)),
])
def test_a_range_of_hours_stays(lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("en", "ten to nine", _june(1, 8, 50)),
    ("en", "it is 10 to 9", _june(1, 8, 50)),
    ("en", "the train from london at 5 to 9", _june(1, 8, 55)),
    ("en", "quarter to 5", _june(1, 4, 45)),
    ("en", "meeting from quarter to 9", _june(1, 8, 45)),
    ("ga", "deich go dtí a naoi", _june(1, 8, 50)),
    ("hr", "deset do devet", _june(1, 8, 50)),
])
def test_a_clock_with_no_range_word_before_its_minutes_stays(lang, text, start):
    assert _read(text, lang)[:2] == (start, start + timedelta(minutes=1))
