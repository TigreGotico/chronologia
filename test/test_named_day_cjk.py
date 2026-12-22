# -*- coding: utf-8 -*-
"""zh and ja relative day words (CLDR 47 dateFields, field day, -2..+2).

The anchor is Tuesday 2017-06-27; each gold date is that day plus the CLDR
offset.  The positive sentences come from the ``date_missing_langs`` bench.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

READS = [
    ("zh", "我们明天要去公园野餐，记得带上防晒霜。", date(2017, 6, 28)),
    ("zh", "我们明天下午去公园散步吧。", date(2017, 6, 28)),
    ("zh", "后天见", date(2017, 6, 29)),
    ("zh", "今天天气很好", date(2017, 6, 27)),
    ("zh", "昨天他来了", date(2017, 6, 26)),
    ("zh", "前天他来了", date(2017, 6, 25)),
    ("ja", "明日は駅前の小さな本屋でサイン会が開かれるらしいよ。", date(2017, 6, 28)),
    ("ja", "明日、駅前の新しいパン屋がいよいよ開店するらしいよ。", date(2017, 6, 28)),
    ("ja", "明日の水曜日は、駅前の新しいパン屋がようやく開店するらしいよ。",
     date(2017, 6, 28)),
    ("ja", "明後日会いましょう", date(2017, 6, 29)),
    ("ja", "今日は雨です", date(2017, 6, 27)),
    ("ja", "昨日は雨でした", date(2017, 6, 26)),
    ("ja", "一昨日は雨でした", date(2017, 6, 25)),
    ("ja", "一昨日来た", date(2017, 6, 25)),
]


@pytest.mark.parametrize("lang,text,gold", READS)
def test_relative_day_word(lang, text, gold):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got is not None
    assert got.span.start.date() == gold
    assert got.span.end.date() == date.fromordinal(gold.toordinal() + 1)


# Each trap holds a day word inside a longer word with another sense:
# CC-CEDICT 大前天 «three days ago», 大后天 «three days from now», 后天性
# «acquired», 也有今天 «to get one's just deserts»; デジタル大辞泉 今日日
# (きょうび) «these days».
TRAPS = [
    ("zh", "大后天见"),
    ("zh", "大前天他来了"),
    ("zh", "这是一种后天性疾病"),
    ("zh", "你也有今天"),
    ("ja", "今日日の若者は忙しい"),
    ("ja", "明日香"),
    ("ja", "明日香さんに会った"),
    ("ja", "明日葉"),
    ("ja", "一昨日来い"),
    ("ja", "一昨日来やがれ"),
    ("ja", "一昨日きやがれ"),
    ("ja", "昨日今日の話ではない"),
]


@pytest.mark.parametrize("lang,text", TRAPS)
def test_day_word_inside_a_longer_word_reads_nothing(lang, text):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None
