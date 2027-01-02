"""Durations, and the words that are counters rather than calendar labels."""
from datetime import datetime

import pytest

from chronologia import extract_duration

#: No leap day falls in the year after it.
ANCHOR = datetime(2026, 11, 22, 9)


def dur(text, anchor=None):
    return extract_duration(text, "ko", anchor=anchor)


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


@pytest.mark.parametrize("text,seconds,rest", [
    ("한 시간 반", 5400, ""), ("한시간 반", 5400, ""), ("세시간반", 12600, ""),
    ("1시간 반", 5400, ""), ("2시간 반 타이머", 9000, "타이머"),
    ("한 시간 반 알람 맞춰 줘", 5400, "알람 맞춰 줘"),
    ("한 시간 반짜리 알람", 5400, "짜리 알람"),
    ("두 시간 반 동안", 9000, "동안"),
    ("이 주 반", 17.5 * 86400, ""),
    ("한 시간", 3600, ""), ("한 시간 삼십 분", 5400, ""),
])
def test_ban_adds_half_of_the_unit_before_it(text, seconds, rest):
    r = dur(text)
    assert (r[0].total_seconds(), r[1]) == (seconds, rest)


@pytest.mark.parametrize("ending", [
    "짜리", "쯤", "정도", "가량", "동안", "만", "만에", "간", "씩", "째", "을", "은", "의", "도", "으로", "에", "까지",
    "부터", "밖에", "이", "이나", "이야", "이면", "이라서", "이었어", "이에요", "인데", "입니다", "였어",
    "쯤이면", "쯤은", "쯤이에요", "정도면", "짜리를", "짜리로", "동안은", "인데요", "인", "인가요", "보다", "요", "까지는", "에서",
])
def test_ban_takes_a_suffix_a_particle_or_the_copula(ending):
    """The half counts, and the ending stays in the remainder."""
    r = dur(f"한 시간 반{ending} 돼")
    assert r[0].total_seconds() == 5400
    assert r[1].replace(" ", "") == f"{ending}돼"


@pytest.mark.parametrize("word", [
    "반 친구 만나", "반 아이들", "반장 회의", "반바지", "반복", "반복해", "반대", "반대로", "반납",
    "반찬", "반장", "반장이 말했어", "반팔"])
def test_a_spelled_length_before_another_word_with_ban_is_not_read(word):
    """반(班) is a school class, and 반장, 반복 and 반찬 are other words.  No
    length is safer than an hour for an ending of the half that is not known."""
    assert dur(f"한 시간 {word}") is None
    assert dur(f"두 달 {word}", ANCHOR) is None


def test_half_with_an_ending_before_a_person():
    """Only bare 반 can be the school class of the person after it."""
    assert dur("한 시간 반쯤 친구 만났어")[0].total_seconds() == 5400


def test_other_lengths_before_another_word_with_ban():
    """The digit forms and 년 keep their length."""
    assert dur("1시간 반복")[0].total_seconds() == 3600
    assert dur("일 년 반복", ANCHOR)[0].days == 365