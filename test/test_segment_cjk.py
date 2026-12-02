# -*- coding: utf-8 -*-
"""The Han and kana scan of segment_cjk: offsets, filler, longest match
first, the run cap, and agreement with the loader's vocabulary keys.

The dictionaries are placeholder strings for the test only.  They are not
words of any locale.
"""
import json
import os
import shutil
import time
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans
from chronologia.extract import segment_cjk
from chronologia.extract.loader import LOCALE_DIR, load_lang_spec
from chronologia.extract.model import TokenizerModes
from chronologia.extract.segment_cjk import (FILLER_MARK, MAX_RUN, scan,
                                             segment_tokens)
from chronologia.extract.tokenizer import Tokenizer

WORDS = frozenset({"甲乙", "甲乙丙", "丁", "かな"})


def tokens(text):
    return Tokenizer(TokenizerModes()).tokenize(text)


def view(toks):
    return [(t.text, t.raw, t.char_start, t.char_end) for t in toks]


def test_longest_word_wins():
    assert scan("甲乙丙", WORDS) == [(0, 3, True)]
    assert scan("甲乙戊", WORDS) == [(0, 2, True), (2, 3, False)]


def test_unmatched_span_is_one_filler():
    assert scan("戊己庚丁辛壬", WORDS) == [(0, 3, False), (3, 4, True),
                                          (4, 6, False)]


def test_offsets_and_filler_text():
    out = segment_tokens(tokens("12 戊甲乙丙己かな"), WORDS)
    assert view(out)[1:] == [
        (FILLER_MARK + "戊", "戊", 3, 4),
        ("甲乙丙", "甲乙丙", 4, 7),
        (FILLER_MARK + "己", "己", 7, 8),
        ("かな", "かな", 8, 10),
    ]
    assert [t.index for t in out] == list(range(len(out)))


def test_non_cjk_tokens_pass_through():
    toks = tokens("abc 12")
    assert segment_tokens(toks, WORDS) is toks


def test_blocklist_is_matched_first():
    assert scan("甲乙丙", WORDS, frozenset({"甲乙丙"})) == [(0, 3, False)]
    assert scan("戊甲乙", WORDS, frozenset({"甲乙"})) == [(0, 3, False)]


def test_run_cap():
    long = "丁" * (MAX_RUN + 1)
    assert scan(long, WORDS) == [(0, MAX_RUN + 1, False)]
    assert len(scan("丁" * MAX_RUN, WORDS)) == MAX_RUN


def test_scan_time_grows_linearly_with_input():
    # A ratio of CPU times, so runner load does not fail the test.
    # Linear growth gives a ratio near 4, quadratic growth near 16.
    paragraph = ("戊己庚甲乙辛壬丁癸子丑甲乙丙寅卯" * 16)[:MAX_RUN]
    words = WORDS | {"子丑寅" + chr(0x4E00 + i) for i in range(2000)}

    def best_time(count):
        toks = tokens("，".join([paragraph] * count))
        best = float("inf")
        for _ in range(3):
            t0 = time.process_time()
            out = segment_tokens(toks, words)
            best = min(best, time.process_time() - t0)
        assert sum(t.text == "甲乙丙" for t in out) == count * 16
        return best

    small = best_time(50)
    large = best_time(200)
    assert large / small < 8, (small, large)


def test_voc_surface_comes_out_as_the_loader_key(tmp_path, monkeypatch):
    lang_dir = tmp_path / "zh"
    lang_dir.mkdir()
    for name in ("lang.json", "unit_day.voc", "unit_hour.voc", "unit_week.voc",
                 "segment_blocklist.txt", "marker_future.voc", "marker_past.voc",
                 "marker_this.voc", "marker_next.voc", "marker_last.voc",
                 *(f"weekday_{k}.voc" for k in range(7))):
        shutil.copy(os.path.join(LOCALE_DIR, "zh", name), lang_dir)
    (lang_dir / "named_day_1.voc").write_text("甲乙丙\n", encoding="utf-8")
    spec = load_lang_spec("zh", str(tmp_path))
    assert spec.named_days == {"甲乙丙": 1}

    monkeypatch.setattr(segment_cjk, "_LOCALE_ROOT", str(tmp_path))
    segment_cjk.dictionary.cache_clear()
    segment_cjk.blocklist.cache_clear()
    segment_cjk.week_words.cache_clear()
    try:
        out = spec.pre_hook(tokens("戊甲乙丙己"))
    finally:
        segment_cjk.dictionary.cache_clear()
        segment_cjk.blocklist.cache_clear()
        segment_cjk.week_words.cache_clear()
    assert [t.text for t in out if not t.text.startswith(FILLER_MARK)] \
        == list(spec.named_days)


def test_locale_blocklists():
    assert segment_cjk.blocklist("zh") == {
        "一点儿", "一共", "一起", "大前天", "大后天", "后天性", "先天与后天",
        "也有今天", "后来", "这周", "这星期", "马上", "早上", "晚上", "加上",
            "这个周", "上周星期", "下周星期", "本周星期"}
    assert segment_cjk.blocklist("ja") == {
        "今日日", "明日香", "明日葉", "一昨日来い", "一昨日来やがれ", "一昨日きやがれ", "昨日今日"}
    for lang in ("zh", "ja"):
        assert json.load(open(os.path.join(LOCALE_DIR, lang, "lang.json")))[
            "pre_hook"] == f"chronologia.extract.segment_cjk:segment_{lang}"


ANCHOR = datetime(2017, 6, 27, 13, 4)
SENTENCES = [
    ("zh", "下午3点见"),
    ("zh", "春节快乐"),
    ("ja", "2017年6月27日"),
]


@pytest.mark.parametrize("lang,text", SENTENCES)
def test_extract_reads_nothing_yet(lang, text):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None
    assert extract_timespans(text, lang, anchor=ANCHOR) == []


WEEKDAY_SENTENCES = [
    ("zh", "我们星期三见面吧", "星期三"),
    ("ja", "水曜日に会いましょう", "水曜日"),
]


@pytest.mark.parametrize("lang,text,weekday", WEEKDAY_SENTENCES)
def test_weekday_is_one_token(lang, text, weekday):
    spec = load_lang_spec(lang)
    words = [t.text for t in spec.pre_hook(tokens(text))]
    assert words.count(weekday) == 1
    assert all(w == weekday or w.startswith(FILLER_MARK) for w in words)
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got.span.start == datetime(2017, 6, 28)
