# -*- coding: utf-8 -*-
"""zh and ja weekdays, alone and with this, next and last week.

Sources: CLDR 47 (release-47) common/main/{zh,ja}.xml, days wide and
abbreviated, dates/fields week and mon..sun relative; 萌典 星期天; デジタル大辞泉
今度 sense ２; the Leipzig zho counts for 本周X, 下周X and 这个星期X.  CLDR
supplementalData weekData: the week starts on Monday in CN and on Sunday in JP.

The anchor is Tuesday 2017-06-27.  Each gold date comes from a calendar of
June and July 2017: Sun 25, Mon 26, Tue 27, Wed 28, Thu 29, Fri 30, Sat 1,
Sun 2, Mon 3.  The first sentences come from the ``date_missing_langs`` bench.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

READS = [
    # bare weekday: the next occurrence, today when it is that weekday
    ("zh", "我们公司的新咖啡机星期三终于要装好了。", date(2017, 6, 28)),
    ("zh", "我们小区周三要停水，记得提前多接几桶水备着。", date(2017, 6, 28)),
    ("zh", "星期天见", date(2017, 7, 2)),
    ("zh", "星期日见", date(2017, 7, 2)),
    ("zh", "星期二开会", date(2017, 6, 27)),
    ("zh", "星期一开会", date(2017, 7, 3)),
    ("ja", "日曜日に会いましょう", date(2017, 7, 2)),
    ("ja", "月曜日に会いましょう", date(2017, 7, 3)),
    # this, next and last week; the CN week runs Monday to Sunday
    ("zh", "图书馆下周一终于要重新开放了。", date(2017, 7, 3)),
    ("zh", "下周三开会", date(2017, 7, 5)),
    ("zh", "下周日开会", date(2017, 7, 9)),
    ("zh", "本周三开会", date(2017, 6, 28)),
    ("zh", "本周一开会了", date(2017, 6, 26)),
    ("zh", "本周日开会", date(2017, 7, 2)),
    ("zh", "上周五他来了", date(2017, 6, 23)),
    ("zh", "上周一他来了", date(2017, 6, 19)),
    ("zh", "这个星期三我们部门要搬到新办公楼去。", date(2017, 6, 28)),
    ("zh", "这个星期天晚上我们去看电影。", date(2017, 7, 2)),
    # CC-CEDICT 上星期 «last week», 下星期 «next week», 本星期 «this week»
    ("zh", "下星期三开会", date(2017, 7, 5)),
    ("zh", "上星期三他来了", date(2017, 6, 21)),
    ("zh", "本星期三开会", date(2017, 6, 28)),
    # the JP week runs Sunday to Saturday
    ("ja", "今週の木曜日に、駅前の新しいパン屋がようやく開店するらしいよ。",
     date(2017, 6, 29)),
    ("ja", "今週の日曜日は雨でした", date(2017, 6, 25)),
    ("ja", "今週の土曜日に会いましょう", date(2017, 7, 1)),
    ("ja", "来週の月曜日、駅前に新しいパン屋がようやく開店するらしいよ。",
     date(2017, 7, 3)),
    ("ja", "来週の日曜日に会いましょう", date(2017, 7, 2)),
    ("ja", "先週の金曜日に会った", date(2017, 6, 23)),
    ("ja", "先週の日曜日に会った", date(2017, 6, 18)),
    # A week word with no の before the weekday.  ja.wikipedia: 土屋まり
    # «来週月曜日から新人アナの土屋まりがイチオシ！に出演します», 小野美希
    # «先週金曜日のNスタふくしまが最後の出演となりました», 横山玲奈
    # «今週木曜日放送!», 赤岸K «来週水曜日です、観てね～～»; the Tuesday 2017-06-27
    # sits in the week 06-25 to 07-01, which starts on Sunday.
    ("ja", "来週水曜日に会いましょう", date(2017, 7, 5)),
    ("ja", "今週木曜日に会いましょう", date(2017, 6, 29)),
    ("ja", "先週金曜日に会った", date(2017, 6, 23)),
    # 今度の: the nearest coming weekday, after today
    ("ja", "今度の土曜日、駅前の広場で小さな夏祭りが開かれるらしいよ。",
     date(2017, 7, 1)),
    ("ja", "駅前の古本屋が今度の水曜日に閉店セールを始めるらしい。",
     date(2017, 6, 28)),
    ("ja", "今度の火曜日に会いましょう", date(2017, 7, 4)),
    # たら is a condition, not a past ending
    ("ja", "今度の日曜日に行ったら楽しいよ", date(2017, 7, 2)),
]


@pytest.mark.parametrize("lang,text,gold", READS)
def test_weekday(lang, text, gold):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got is not None
    assert got.span.start.date() == gold
    assert got.span.end.date() == date.fromordinal(gold.toordinal() + 1)


# 周 is a surname, and 先 of 先生 is no marker (CC-CEDICT 周 «surname Zhou»).
# 这周X and 这星期X have no source (Leipzig 0 hits), so they do not read.
# 马上 «at once» and 晚上 «evening» (CC-CEDICT) hold no marker 上.  今度 +
# a past verb is 今度 sense ３ «最近。このごろ。» (デジタル大辞泉), as in
# «今度九州に転勤しました»: no future date.  这个周X, 上周星期X, 下周星期X and
# 本周星期X have no source.
TRAPS = [
    ("zh", "周先生来了"),
    ("zh", "周总理"),
    ("zh", "这周四我们部门要去郊外爬山。"),
    ("zh", "这星期四我们去爬山"),
    ("zh", "晚上周"),
    ("ja", "先生に会った"),
    ("ja", "今度引っ越してきた田中です"),
    ("ja", "今度の旅行は楽しかった"),
    ("ja", "来週"),
    ("ja", "週に一回"),
    ("zh", "这个周三开会"),
    ("zh", "上周星期一他来了"),
    ("zh", "下周星期三开会"),
    ("zh", "本周星期五开会"),
    ("ja", "今度の日曜日に行った"),
    ("ja", "今度の日曜日に行きました"),
    ("ja", "今度の日曜日は雨でした"),
    ("ja", "今度の日曜日に本を読んだよ"),
]


@pytest.mark.parametrize("lang,text", TRAPS)
def test_weekday_trap_reads_nothing(lang, text):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None


# 马上星期一 is "Monday soon": the bare weekday, not last week's Monday.
@pytest.mark.parametrize("text", ["马上周一了", "马上星期一了"])
def test_mashang_is_no_last_week_marker(text):
    got = extract_timespan(text, "zh", anchor=ANCHOR)
    assert got.span.start.date() == date(2017, 7, 3)


def test_scan_lends_the_week_word_to_the_weekday():
    from chronologia.extract.segment_cjk import segment_zh
    from chronologia.extract.model import TokenizerModes
    from chronologia.extract.tokenizer import Tokenizer
    toks = segment_zh(Tokenizer(TokenizerModes()).tokenize("下周一见"))
    assert [(t.text, t.raw) for t in toks][:3] == [
        ("下", "下"), ("周", "周"), ("周一", "一")]


# の is a word only after a week word or a marker: elsewhere it is filler.
@pytest.mark.parametrize("text,words", [
    ("友達の新しいパン屋", []),
    ("来週の月曜日", ["来", "週", "の", "月曜日"]),
    ("今度の土曜日", ["今度", "の", "土曜日"]),
])
def test_scan_no_is_a_word_only_after_a_week_word(text, words):
    from chronologia.extract.segment_cjk import FILLER_MARK, segment_ja
    from chronologia.extract.model import TokenizerModes
    from chronologia.extract.tokenizer import Tokenizer
    toks = segment_ja(Tokenizer(TokenizerModes()).tokenize(text))
    assert [t.text for t in toks if not t.text.startswith(FILLER_MARK)] \
        == words
