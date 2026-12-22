"""zh weekly rules, weekday ranges, spoken "this week" and date lengths
(#1621, #1622, #1746, #1639).

Anchor Tuesday 2017-06-27: the next Monday is 07-03, the Thursday of this
week is 06-29.
"""
from datetime import datetime

import pytest

from chronologia import extract_duration, extract_recurrence, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _span(text):
    got = extract_timespan(text, "zh", ANCHOR)
    return tuple((p.month, p.day, p.hour)
                 for p in (got.span.start, got.span.end))


@pytest.mark.parametrize("text, rule", [
    ("每周一开会", "FREQ=WEEKLY;BYDAY=MO"),
    ("每个星期一", "FREQ=WEEKLY;BYDAY=MO"),
    ("每周一到周五", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
])
def test_zh_weekly_rule(text, rule):
    got = extract_recurrence(text, "zh", ANCHOR)
    assert str(got.recurrence) == rule


@pytest.mark.parametrize("text", ["每周一次", "一周一次", "星期一次"])
def test_zh_once_a_week_names_no_weekday(text):
    assert extract_recurrence(text, "zh", ANCHOR) is None
    assert extract_timespan(text, "zh", ANCHOR) is None


@pytest.mark.parametrize("text", [
    "周一到周五", "周一至周五", "星期一到星期五", "礼拜一到礼拜五", "下周一到周五",
])
def test_zh_weekday_range(text):
    assert _span(text) == ((7, 3, 0), (7, 8, 0))


# 到 joins two weekdays only: a clock or date range keeps its first part.
@pytest.mark.parametrize("text, span", [
    ("明天到后天", ((6, 28, 0), (6, 29, 0))),
    ("下午三点到五点", ((6, 27, 15), (6, 27, 15))),
])
def test_zh_dao_outside_weekdays(text, span):
    assert _span(text) == span


@pytest.mark.parametrize("text", [
    "这周四开会", "这星期四", "这礼拜四", "这个礼拜四",
])
def test_zh_spoken_this_week(text):
    assert _span(text) == ((6, 29, 0), (6, 30, 0))


@pytest.mark.parametrize("text, lang", [
    ("2026年3月4日", "ja"), ("3月4日", "ja"), ("2026年3月4日", "zh"),
])
def test_a_date_is_no_length(text, lang):
    assert extract_duration(text, lang, anchor=ANCHOR) is None


def test_ja_day_count_is_still_a_length():
    assert extract_duration("3日", "ja").duration.days == 3
