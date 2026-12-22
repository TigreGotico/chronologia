# -*- coding: utf-8 -*-
"""zh and ja counted day offsets (CLDR 47 dateFields, relativeTime patterns).

CLDR gives zh «{0}天后» / «{0}天前» and ja «{0} 日後» / «{0} 日前».  The anchor
is Tuesday 2017-06-27 13:04; each gold date is 06-27 plus or minus N days.
The first sentences come from the ``date_missing_langs`` bench.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

READS = [
    ("zh", "我们的读书会定在两天后举行，记得提前把那本小说读完哦。", date(2017, 6, 29)),
    ("zh", "我们的新书发布会定在三天后举行，欢迎大家到时候来捧场。", date(2017, 6, 30)),
    ("zh", "四天后我们全家要去海边看望外婆。", date(2017, 7, 1)),
    ("zh", "我们小区的游泳池五天后就要重新开放了，孩子们都特别期待。", date(2017, 7, 2)),
    ("zh", "两天后，我们小区的游泳池就要重新开放了。", date(2017, 6, 29)),
    ("zh", "五天前他来了", date(2017, 6, 22)),
    ("zh", "十五天后见", date(2017, 7, 12)),
    ("zh", "3天后见", date(2017, 6, 30)),
    ("zh", "我们3天后见，好吗？", date(2017, 6, 30)),
    ("zh", "三天后天气很好", date(2017, 6, 30)),
    ("zh", "两天后天就晴了", date(2017, 6, 29)),
    ("ja", "三日後に新しい図書館がついに開館するそうです。", date(2017, 6, 30)),
    ("ja", "借りた本の返却期限は四日後だから、急いで読み終えなきゃ。", date(2017, 7, 1)),
    ("ja", "六日後に、弟がようやく留学先から帰ってくるんだ。", date(2017, 7, 3)),
    ("ja", "3 日後に会いましょう", date(2017, 6, 30)),
    ("ja", "3日後に会いましょう", date(2017, 6, 30)),
    ("ja", "五日前に会った", date(2017, 6, 22)),
    ("ja", "一日後に会いましょう", date(2017, 6, 28)),
    ("ja", "三日後日本へ帰る", date(2017, 6, 30)),
]


@pytest.mark.parametrize("lang,text,gold", READS)
def test_counted_day_offset(lang, text, gold):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got is not None
    assert got.span.start.date() == gold


@pytest.mark.parametrize("lang,text,hours", [
    ("zh", "三小时后见", 3), ("zh", "两小时前他来了", -2),
    ("ja", "二時間後に会いましょう", 2), ("ja", "五時間前に会った", -5)])
def test_counted_hour_offset(lang, text, hours):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got is not None
    assert got.span.start == datetime(2017, 6, 27, 13 + hours, 4)


# A count and a unit with no 后/後/前 after them is no offset: 一天 "one day",
# 二十五日 "the 25th".  ja 一日 is both "the 1st" and "one day".  天 in 天气 and
# 日 in 日本 / 星期日 hold no count.  十分 is "very" (CC-CEDICT).  No source
# gives N天以后, so it does not read.  后来 is "afterwards" and 第 makes an
# ordinal (CC-CEDICT), so 这三天后来 and 第三天后 hold no offset.
TRAPS = [
    ("zh", "他一天到晚都在工作"),
    ("zh", "我等了三天"),
    ("zh", "天气很好"),
    ("zh", "二十五日"),
    ("zh", "十分好"),
    ("zh", "五天以后出发"),
    ("zh", "后来他走了"),
    ("zh", "这三天后来他一直在家"),
    ("zh", "第三天后"),
    ("zh", "第三天后他走了"),
    ("zh", "第3天后"),
    ("ja", "第三日後"),
    ("ja", "二十五日に会いましょう"),
    ("ja", "一日に会いましょう"),
    ("ja", "一日中雨でした"),
    ("ja", "日本へ行きます"),
    ("ja", "星期日"),
    ("ja", "時間がない"),
    ("ja", "十分です"),
]


@pytest.mark.parametrize("lang,text", TRAPS)
def test_count_without_marker_reads_nothing(lang, text):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None


def test_today_wins_over_the_day_unit():
    got = extract_timespan("今天天气很好", "zh", anchor=ANCHOR)
    assert got.span.start.date() == date(2017, 6, 27)


def test_scan_unit_needs_a_count_and_marker_binds_after_unit():
    from chronologia.extract.segment_cjk import NUMERALS, scan
    words = frozenset({"天", "后", "后天"})
    units, markers = frozenset({"天"}), frozenset({"后"})
    assert scan("三天后天气", words, frozenset(), NUMERALS["zh"], units,
                markers) == [(0, 1, True), (1, 2, True), (2, 3, True),
                             (3, 5, False)]
    assert scan("后天", words, frozenset(), NUMERALS["zh"], units,
                markers) == [(0, 2, True)]
