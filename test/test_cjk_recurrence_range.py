"""zh weekday ranges (#1622).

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


@pytest.mark.parametrize("text", [
    "周一到周五 9:00", "周一到周五8:30上课", "周一到周五，上午九点开会",
    "周一到周五 早上九点开会", "周一到周五，九点",
    "周一到周五每天9:00", "周一到周五 每晚 20:00", "周一到周五，每天九点上班",
])
def test_zh_lone_clock_keeps_the_first_day(text):
    got = extract_timespan(text, "zh", ANCHOR)
    assert (got.span.start.month, got.span.start.day) == (7, 3)
    assert "周五" in got.remainder


@pytest.mark.parametrize("text", [
    "周一到周五 9:00-17:00", "周一至周五 09:00—18:00",
    "周一到周五，九点到十七点",
    "周一到周五每天9:00-17:00", "周一到周五上班，九点打卡",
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


# The next Monday after Tuesday 2017-06-27 is 07-03, one day long.
@pytest.mark.parametrize("text", [
    "从下周一起实施", "从周一起放假", "周一起床", "周一共有三场会议", "自周一起",
    "星期一起上班", "周一点儿",
])
def test_zh_weekday_before_a_blocked_word(text):
    assert _span(text) == ((7, 3, 0), (7, 4, 0))


@pytest.mark.parametrize("text", [
    "周一到周五每天9:00", "周一到周五 每晚 20:00",
])
def test_zh_every_clock_reads_the_first_day(text):
    assert _span(text) == ((7, 3, 0), (7, 4, 0))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1010: hours before a weekday range")
def test_zh_hours_before_the_range():
    assert _span("9:00-17:00，周一到周五")[0][:2] == (7, 3)


@pytest.mark.parametrize("text, hours", [
    ("2時間近くかかった", 2), ("3時間食べていない", 3), ("1時間隔で", 1),
])
def test_ja_hours_before_an_aida_word(text, hours):
    got = extract_duration(text, "ja", anchor=ANCHOR)
    assert got.duration == timedelta(hours=hours)
    assert extract_timespan(text, "ja", ANCHOR) is None
