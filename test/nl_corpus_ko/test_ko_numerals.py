"""The two numeral series, and the counter that chooses between them.

Korean writes every number twice over.  The native series counts the hours of
the clock; the Sino-Korean series counts the minutes beside them and every
calendar field.  A numeral therefore has no value of its own here -- it has a
value only in the company of a counter, and the wrong series in a slot names
nothing at all rather than the number it would name elsewhere.
"""
import pytest

from chronologia import extract_duration, extract_timespan

from ._corpus import minute_at, nomatch, start_end
from ._corpus import ANCHOR
from ruling17 import moved


def seconds(text):
    """The length that ``text`` names, all of it read."""
    length, rest = extract_duration(text, "ko")
    assert rest == ""
    return length.total_seconds()


@pytest.mark.parametrize("text,value", [
    ("한", 1), ("두", 2), ("세", 3), ("네", 4), ("다섯", 5), ("여섯", 6),
    ("일곱", 7), ("여덟", 8), ("아홉", 9), ("열", 10), ("열한", 11),
    ("열두", 12), ("스무", 20), ("스물한", 21), ("스물네", 24),
    ("서른", 30), ("마흔", 40), ("쉰", 50), ("예순", 60), ("일흔", 70),
    ("여든", 80), ("아흔", 90), ("아흔아홉", 99),
])
def test_the_native_series_counts_hours(text, value):
    """Wikipedia, "Korean numerals": the native series counts hours;
    표준국어대사전 has "두 시간"."""
    assert seconds(f"{text} 시간") == value * 3600
    assert seconds(f"{text}시간") == value * 3600


@pytest.mark.parametrize("text,value", [
    ("일", 1), ("이", 2), ("삼", 3), ("사", 4), ("오", 5), ("육", 6),
    ("칠", 7), ("팔", 8), ("구", 9), ("십", 10), ("십오", 15),
    ("이십", 20), ("이십오", 25), ("삼십", 30), ("사십오", 45),
    ("오십구", 59), ("백", 100), ("천", 1000),
    # 만 is 10^4, 억 10^8 and 조 10^12: the groups run by ten thousands
    ("이만", 20000), ("이천이십사", 2024), ("삼천오백만", 35000000),
    ("일억", 100000000), ("천억", 100000000000), ("일조", 1000000000000),
])
def test_the_sino_series_counts_seconds(text, value):
    assert seconds(f"{text} 초") == value
    assert seconds(f"{text}초") == value


@pytest.mark.parametrize("text", ["하나", "세", "열둘", "스무"])
def test_the_native_series_counts_no_seconds(text):
    assert extract_duration(f"{text} 초", "ko") is None


@pytest.mark.parametrize("text", ["삼", "십오", "이십"])
def test_the_sino_series_counts_no_hours(text):
    assert extract_duration(f"{text} 시간", "ko") is None


@pytest.mark.parametrize("text,start,rest", [
    ("세 시간 후에 깨워 줘", (2027, 5, 12, 16, 4), "에 깨워 줘"),
    ("두시간 전", (2027, 5, 12, 11, 4), ""),
    ("두 달 전에 이사했어", (2027, 3, 12, 13, 4), "에 이사했어"),
    ("2천 년 전", (27, 5, 12, 13, 4), ""),
])
def test_a_counted_offset_in_words(text, start, rest):
    read = extract_timespan(text, "ko", ANCHOR)
    s = read.span.start
    assert (s.year, s.month, s.day, s.hour, s.minute) == start
    assert read.remainder == rest


@pytest.mark.parametrize("text,hour", [
    ("한 시", 1), ("두 시", 2), ("세 시", 3), ("네 시", 4), ("다섯 시", 5),
    ("여섯 시", 6), ("일곱 시", 7), ("여덟 시", 8), ("아홉 시", 9),
    ("열 시", 10), ("열한 시", 11), ("열두 시", 12),
])
def test_the_hour_takes_the_native_series(text, hour):
    """Every spelled hour of the twelve, in the attributive shapes."""
    y, m, d = (2027, 5, 12) if hour > 13 else (2027, 5, 13)
    assert start_end(text) == moved(minute_at(y, m, d, hour, 0), ANCHOR)


@pytest.mark.parametrize("text", [
    "삼 시", "일 시", "십 시", "십이 시", "오 시",
])
def test_a_sino_numeral_names_no_hour(text):
    """The Sino series counts everything except the hour, so 삼 시 is not
    three o'clock -- it is nothing, and the phrase refuses rather than
    guessing at the number a different counter would have given it."""
    nomatch(text)


@pytest.mark.parametrize("text", [
    "세 분", "한 분", "열두 분", "스무 분", "다섯 분",
])
def test_a_native_numeral_names_no_minute(text):
    """The mirror refusal, on the other side of the same rule."""
    nomatch(text)


@pytest.mark.parametrize("text", ["세 초", "두 초", "네 년", "세 일"])
def test_a_native_numeral_counts_no_second_or_calendar_field(text):
    nomatch(text)


@pytest.mark.parametrize("text,year,month", [
    ("이 천 이 십 육 년 삼 월", 2026, 3),
    ("이 천 이십 육 년 삼 월", 2026, 3),
    ("이천 이 십 육 년 삼월", 2026, 3),
    ("천 구백 구 십 오 년 삼월", 1995, 3),
    ("일 천 구 백 구 십 오 년 삼월", 1995, 3),
    ("일 천 구백 구십 오 년 삼월", 1995, 3),
    ("천 구백 팔십 팔 년 구월", 1988, 9),
])
def test_a_year_in_any_number_of_written_words(text, year, month):
    """All the numeral words before 년 are one number."""
    (span, rest) = extract_timespan(text, "ko", ANCHOR)
    assert (span.start.year, span.start.month, rest) == (year, month, "")
