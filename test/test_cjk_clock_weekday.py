"""zh and ja: clocks, week words with no の, week offsets of two, minute durations.

Every expected value is worked out by hand from the anchor.  2017-06-27 is a
Tuesday and 2020-05-20 a Wednesday.  The ja week starts on Sunday, so the week
of 2017-06-27 is 06-25 to 07-01 and the week of 2020-05-20 is 05-17 to 05-23.
"""
from datetime import datetime

import pytest

from chronologia import extract_duration, extract_timespan

TUE = datetime(2017, 6, 27, 13, 4)
WED = datetime(2020, 5, 20, 12, 0)
FRI = datetime(2026, 5, 22, 12, 0)


def read(text, lang, anchor):
    got = extract_timespan(text, lang, anchor=anchor)
    assert got is not None, text
    return got.span.start, got.remainder


def at(*parts):
    return datetime(*parts)


# a clock after a day word, a clock alone, and day-period words.  Sources:
# CLDR 47 zh dayPeriods, CC-CEDICT 點 «(after a number) o'clock», 半 «and a
# half»; Wiktionary 午前 and 午後 usage examples.
CLOCKS = [
    ("zh", "明天下午三点", at(2017, 6, 28, 15), ""),
    ("zh", "今天下午3点", at(2017, 6, 27, 15), ""),
    ("zh", "后天下午两点", at(2017, 6, 29, 14), ""),
    ("zh", "昨天下午三点", at(2017, 6, 26, 15), ""),
    ("zh", "三天后下午三点", at(2017, 6, 30, 15), ""),
    ("zh", "明天上午十点半", at(2017, 6, 28, 10, 30), ""),
    ("zh", "明天晚上八点", at(2017, 6, 28, 20), ""),
    ("zh", "明天凌晨三点", at(2017, 6, 28, 3), ""),
    ("zh", "明天23:30", at(2017, 6, 28, 23, 30), ""),
    ("zh", "23:30", at(2017, 6, 27, 23, 30), ""),
    ("zh", "00:00", at(2017, 6, 28, 0, 0), ""),
    ("zh", "下午三点", at(2017, 6, 27, 15), ""),
    ("zh", "三点十分", at(2017, 6, 27, 15, 10), ""),
    ("zh", "3点半", at(2017, 6, 27, 15, 30), ""),
    ("zh", "早上七点", at(2017, 6, 28, 7), ""),
    ("zh", "凌晨六点", at(2017, 6, 28, 6), ""),
    ("zh", "晚上十二点", at(2017, 6, 28, 0), ""),
    ("zh", "下午一点", at(2017, 6, 28, 13), ""),
    ("zh", "一点半", at(2017, 6, 27, 13, 30), ""),
    ("ja", "明日の午後3時", at(2017, 6, 28, 15), ""),
    ("ja", "明日の午前九時", at(2017, 6, 28, 9), ""),
    ("ja", "明後日の午後3時半", at(2017, 6, 29, 15, 30), ""),
    ("ja", "来週の金曜日の午後3時に会議", at(2017, 7, 7, 15), "に会議"),
    ("ja", "次の金曜日 13:00", at(2017, 6, 30, 13), ""),
    ("ja", "来週の金曜日１３：００", at(2017, 7, 7, 13), ""),
    ("ja", "23:30", at(2017, 6, 27, 23, 30), ""),
    ("ja", "00:00", at(2017, 6, 28, 0, 0), ""),
    ("ja", "朝の7時", at(2017, 6, 28, 7), ""),
    ("ja", "明日の朝7時", at(2017, 6, 28, 7), ""),
    ("ja", "夜10時", at(2017, 6, 27, 22), ""),
    ("ja", "夕方5時", at(2017, 6, 27, 17), ""),
    ("ja", "3時15分", at(2017, 6, 27, 15, 15), ""),
    ("ja", "三時半", at(2017, 6, 27, 15, 30), ""),
    ("ja", "午後3時", at(2017, 6, 27, 15), ""),
]


@pytest.mark.parametrize("lang,text,start,remainder", CLOCKS)
def test_clock(lang, text, start, remainder):
    assert read(text, lang, TUE) == (start, remainder)


# 一点 is «a bit» and «1 o'clock» (CC-CEDICT 一點), 一時 «for a time» and «one
# o'clock» (Wiktionary); 中午 and 昼 fix no half of the day; 十分 is «enough»
# (Wiktionary); the 分 of 三分の一 is «a part».
NO_CLOCK = [
    ("zh", "给我一点时间"), ("zh", "快一点"), ("zh", "一点"),
    ("zh", "差一点就到了"), ("zh", "中午一点"), ("zh", "中午十二点"),
    ("ja", "昼12時"), ("ja", "今朝7時"), ("ja", "一時停止"),
    ("ja", "一時的な問題"), ("ja", "十分です"), ("ja", "三分の一"),
]


@pytest.mark.parametrize("lang,text", NO_CLOCK)
def test_no_clock_is_read(lang, text):
    assert extract_timespan(text, lang, anchor=TUE) is None


# 再来週 «the week after next», 先々週 «the week before last» (Wiktionary);
# the week word with no の and 金曜 for 金曜日 are on ja.wikipedia (see
# locale/ja).  Wednesday 2020-05-20: next week is 05-24 to 05-30, the week
# after next 05-31 to 06-06, the week before last 05-03 to 05-09.
WEEKS = [
    ("再来週の金曜日", WED, at(2020, 6, 5), ""),
    ("再来週金曜日", WED, at(2020, 6, 5), ""),
    ("先々週の金曜日", WED, at(2020, 5, 8), ""),
    ("来週金曜日", WED, at(2020, 5, 29), ""),
    ("先週金曜日", WED, at(2020, 5, 15), ""),
    ("次の金曜", WED, at(2020, 5, 22), ""),
    ("次の金曜日", WED, at(2020, 5, 22), ""),
    ("次の日曜日", WED, at(2020, 5, 24), ""),
    # on Friday the next Friday is a week away
    ("次の金曜日", FRI, at(2026, 5, 29), ""),
    ("次の金曜日は何日", WED, at(2020, 5, 22), "は何日"),
]


@pytest.mark.parametrize("text,anchor,start,remainder", WEEKS)
def test_ja_weeks(text, anchor, start, remainder):
    assert read(text, "ja", anchor) == (start, remainder)


# CC-CEDICT 分鐘 «minute», 小時 «hour»; 个 is the general classifier.
DURATIONS = [
    ("zh", "五分钟", 300), ("zh", "两个小时", 7200), ("zh", "三个小时", 10800),
    ("zh", "十分钟", 600), ("ja", "5分", 300), ("ja", "五分間", 300),
]


@pytest.mark.parametrize("lang,text,seconds", DURATIONS)
def test_duration(lang, text, seconds):
    got = extract_duration(text, lang)
    assert got is not None, text
    assert got.duration.total_seconds() == seconds
    assert got.remainder == ""


# Readings that held before and must not move.
KEPT = [
    ("zh", "后天", at(2017, 6, 29)), ("zh", "昨天", at(2017, 6, 26)),
    ("zh", "下周五", at(2017, 7, 7)), ("zh", "三天后", at(2017, 6, 30, 13, 4)),
    ("ja", "明後日", at(2017, 6, 29)), ("ja", "昨日", at(2017, 6, 26)),
    ("ja", "来週の月曜日", at(2017, 7, 3)),
    ("ja", "三日後", at(2017, 6, 30, 13, 4)),
]


@pytest.mark.parametrize("lang,text,start", KEPT)
def test_kept(lang, text, start):
    assert read(text, lang, TUE) == (start, "")
