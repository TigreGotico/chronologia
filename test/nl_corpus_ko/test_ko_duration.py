"""Durations, and the words that are counters rather than calendar labels."""
import pytest

from chronologia import extract_duration


def dur(text):
    return extract_duration(text, "ko")


@pytest.mark.parametrize("text,seconds", [
    ("3일", 3 * 86400),
    ("2주", 2 * 7 * 86400),
    ("45분", 45 * 60),
    ("30초", 30),
    ("5시간", 5 * 3600),
    ("일주일", 7 * 86400),
])
def test_a_counted_duration(text, seconds):
    r = dur(text)
    assert r is not None, text
    assert r[0].total_seconds() == seconds


@pytest.mark.parametrize("text", ["3월", "12월"])
def test_the_month_label_makes_no_duration(text):
    """월 numbers the months of the year; it never counts them.  Reading it
    as a count is the single most damaging confusion available here, because
    both words are grammatical in the same slot."""
    assert dur(text) is None


@pytest.mark.parametrize("text,seconds", [
    ("세 시간", 3 * 3600), ("다섯 시간", 5 * 3600),
    ("세 시간 삼십 분", 3 * 3600 + 30 * 60),
])
def test_a_spelled_hour_count_takes_the_native_series(text, seconds):
    """Wikipedia, "Korean numerals": the native series counts hours."""
    r = dur(text)
    assert (r[0].total_seconds(), r[1]) == (seconds, "")


def test_a_sino_hour_count_is_not_read():
    assert dur("삼 시간") is None
