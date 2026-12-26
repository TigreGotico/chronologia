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
])
def test_ban_takes_a_suffix_a_particle_or_the_copula(ending):
    """The half counts, and the ending stays in the remainder."""
    r = dur(f"한 시간 반{ending} 돼")
    assert r[0].total_seconds() == 5400
    assert r[1].replace(" ", "") == f"{ending}돼"


@pytest.mark.parametrize("text,seconds,rest", [
    ("한 시간 반 친구 만나", 3600, "반 친구 만나"),
    ("두 시간 반 아이들", 7200, "반 아이들"),
    ("한 시간 반장 회의", 3600, "반장 회의"),
    ("한 시간 반바지", 3600, "반바지"),
    *((f"한 시간 {w}", 3600, w) for w in ("반복", "반대", "반대로", "반납", "반찬", "반장", "반장이 말했어", "반팔")),
])
def test_ban_of_another_word_adds_nothing(text, seconds, rest):
    """반(班) is a school class, and 반장, 반복 and 반찬 are other words."""
    r = dur(text)
    assert (r[0].total_seconds(), r[1]) == (seconds, rest)
