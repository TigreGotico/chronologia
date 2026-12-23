"""zh weekday ranges and date lengths (#1622, #1639).

Anchor Tuesday 2017-06-27: the next Monday is 07-03.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _span(text):
    got = extract_timespan(text, "zh", ANCHOR)
    return tuple((p.month, p.day, p.hour)
                 for p in (got.span.start, got.span.end))


@pytest.mark.parametrize("text", [
    "周一到周五", "周一至周五", "星期一到星期五", "下周一到周五",
])
def test_zh_weekday_range(text):
    assert _span(text) == ((7, 3, 0), (7, 8, 0))


# 到 joins two weekdays only: a clock or date range keeps its first part.
@pytest.mark.parametrize("text, span", [
    ("明天到后天", ((6, 28, 0), (6, 29, 0))),
    ("下午三点到五点", ((6, 27, 15), (6, 27, 15))),
    ("3月4日到3月8日", ((3, 4, 0), (3, 5, 0))),
    ("周一到3月8日", ((7, 3, 0), (7, 4, 0))),
])
def test_zh_dao_outside_weekdays(text, span):
    assert _span(text) == span


# Behind 上 and 本 the range end resolves from the anchor, and a lone clock
# takes the place of the range end: these keep the reading of the first weekday.
@pytest.mark.parametrize("text, start", [
    ("上周一到周五", (6, 19)), ("本周一到周五", (6, 26)),
    ("从周一到周五上午九点", (7, 3)), ("周一到周五9点", (7, 3)),
])
def test_zh_range_that_stays_unread(text, start):
    first, last = _span(text)
    assert first[:2] == start
    assert last[:2] == (start[0], start[1] + 1)


@pytest.mark.parametrize("text, lang", [
    ("2026年3月4日", "ja"), ("3月4日", "ja"), ("2026年3月4日", "zh"),
    ("3月4日に会う", "ja"),
])
def test_a_date_is_no_length(text, lang):
    assert extract_duration(text, lang, anchor=ANCHOR) is None


@pytest.mark.parametrize("text, lang, days", [
    ("3日", "ja", 3), ("3月3日間の休み", "ja", 3), ("3月に3日間休んだ", "ja", 3),
    ("3月の5日間", "ja", 5), ("3월 10일 동안", "ko", 10),
])
def test_a_day_count_is_still_a_length(text, lang, days):
    got = extract_duration(text, lang, anchor=ANCHOR)
    assert got.duration == timedelta(days=days)


@pytest.mark.parametrize("text", [
    "周一到周五 9:00", "周一到周五8:30上课", "周一到周五，上午九点开会",
    "周一到周五 早上九点开会", "周一到周五，九点",
])
def test_zh_lone_clock_keeps_the_first_day(text):
    got = extract_timespan(text, "zh", ANCHOR)
    assert (got.span.start.month, got.span.start.day) == (7, 3)
    assert "周五" in got.remainder


@pytest.mark.parametrize("text", [
    "周一到周五 9:00-17:00", "周一至周五 09:00—18:00",
    "周一到周五，九点到十七点",
    "周一到周五，每天九点上班", "周一到周五上班，九点打卡",
])
def test_zh_range_beside_opening_hours(text):
    assert "周五" not in extract_timespan(text, "zh", ANCHOR).remainder


@pytest.mark.parametrize("text", [
    "9月周一到周五", "九月周一到周五", "2017年9月周一到周五", "9月的周一到周五开放",
    "7月周二到周四开会",
    "下个月周一到周五",
])
def test_zh_month_before_a_range(text):
    assert "到" in extract_timespan(text, "zh", ANCHOR).remainder


@pytest.mark.parametrize("text", [
    "3月4日間違えた", "3月4日間隔", "3月4日間近", "3月4日間もなく", "3月4日間に合った",
])
def test_ja_aida_word_after_a_date(text):
    got = extract_timespan(text, "ja", ANCHOR)
    assert (got.span.start.month, got.span.start.day,
            got.span.end.day) == (3, 4, 5)

