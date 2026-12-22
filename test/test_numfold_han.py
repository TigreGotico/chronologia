# -*- coding: utf-8 -*-
"""Han numerals for zh and ja: the spellings numtag reads, the numeral class
of the scan, and the guard that folds a numeral only before a unit or clock
word.

The gold values are the plain arithmetic of the CLDR 47 rbnf rules
(common/rbnf/zh.xml, ja.xml), written out by hand.  No unit .voc ships for
zh or ja, so the fold tests bind with the test-only set ``UNITS``.
"""
import json
import os

import pytest

from chronologia.extract.base_grammar import BASE_GRAMMAR
from chronologia.extract.loader import LOCALE_DIR
from chronologia.extract.model import TokenizerModes
from chronologia.extract.segment_cjk import (FILLER_MARK, NUMERALS, blocklist,
                                             dictionary, fold_numerals, fold_zh,
                                             read_numeral, segment_tokens)
from chronologia.extract.tokenizer import Tokenizer

UNITS = frozenset({"天", "年", "个", "人", "日", "時", "点"})

ZH = {"〇": 0, "零": 0, "一": 1, "九": 9, "十": 10, "十二": 12, "二十": 20,
      "二十五": 25, "九十九": 99, "一百": 100, "一百〇五": 105,
      "一百零五": 105, "一百一十": 110, "一百一十二": 112, "三百": 300,
      "一千": 1000, "三千": 3000, "一千零五": 1005, "一千零一十": 1010,
      "一千零五十": 1050, "一千一百": 1100, "两": 2, "一万": 10000,
      "一万零五": 10005, "十二万": 120000, "二千零二十六": 2026}
# Spellings outside CLDR that numtag reads: the 一 before 十, a bare 千 or
# 万, 一百十 without 一 before 十, 两 as a multiplier, and the short last
# place (一百五 is 150, numtag lexicon zh.json).
ZH_VARIANTS = {"一十二": 12, "千": 1000, "一百五": 150, "一百十": 110,
               "两百": 200, "万": 10000}
ZH_NO = ["十十", "百", "一千五十", "二两", "零五", "一二", "五十零"]
JA = {"〇": 0, "一": 1, "十": 10, "十二": 12, "二十五": 25, "百": 100,
      "百五": 105, "百十": 110, "三百": 300, "千": 1000, "千十": 1010,
      "三千": 3000, "一万": 10000, "十二万": 120000, "二千二十六": 2026}
# Spellings outside CLDR that numtag reads: 一 before a place word, a bare
# 万, and the zero 零.
JA_VARIANTS = {"一十": 10, "一百": 100, "一千": 1000, "万": 10000, "零": 0}
JA_NO = ["一百零五", "百〇五", "两", "十十"]


@pytest.mark.parametrize("text,value", {**ZH, **ZH_VARIANTS}.items())
def test_zh_reads_spelling(text, value):
    assert read_numeral(text, "zh") == value


@pytest.mark.parametrize("text", ZH_NO)
def test_zh_refuses_other_spelling(text):
    assert read_numeral(text, "zh") is None


@pytest.mark.parametrize("text,value", {**JA, **JA_VARIANTS}.items())
def test_ja_reads_spelling(text, value):
    assert read_numeral(text, "ja") == value


@pytest.mark.parametrize("text", JA_NO)
def test_ja_refuses_other_spelling(text):
    assert read_numeral(text, "ja") is None


DIGITS = "〇一二三四五六七八九"


def spell_zh(n, zero="〇"):
    """The CLDR 47 zh spelling of ``0 <= n < 10**8`` (spellout-numbering)."""
    if n < 10:
        return zero if n == 0 else DIGITS[n]
    if n < 20:
        return "十" + (DIGITS[n - 10] if n > 10 else "")
    if n < 100:
        return DIGITS[n // 10] + "十" + (DIGITS[n % 10] if n % 10 else "")
    for place, word in ((10000, "万"), (1000, "千"), (100, "百")):
        if n >= place:
            head, rest = divmod(n, place)
            out = spell_zh(head, zero) + word
            if not rest:
                return out
            if rest < place // 10:
                out += zero
                if 10 <= rest < 20:
                    out += "一"
            elif place == 100 and rest < 20:
                out += "一"
            return out + spell_zh(rest, zero)


def spell_ja(n):
    """The CLDR 47 ja spelling of ``0 <= n < 10**8`` (spellout-numbering)."""
    if n < 10:
        return DIGITS[n]
    head, rest = divmod(n, 10000) if n >= 10000 else (0, n)
    out = spell_ja(head) + "万" if head else ""
    for place, word in ((1000, "千"), (100, "百"), (10, "十")):
        count, rest = divmod(rest, place)
        if count:
            out += (DIGITS[count] if count > 1 else "") + word
    return out + (DIGITS[rest] if rest else "")


@pytest.mark.parametrize("lang,spell", [("zh", spell_zh), ("ja", spell_ja)])
def test_every_cldr_spelling_reads(lang, spell):
    for n in list(range(0, 3000)) + [10 ** k + d for k in range(4, 8)
                                     for d in (0, 5, 10, 105, 1010)]:
        assert read_numeral(spell(n), lang) == n


def tokens(text, lang):
    toks = Tokenizer(TokenizerModes()).tokenize(text)
    return segment_tokens(toks, dictionary(lang) | UNITS, blocklist(lang),
                          NUMERALS[lang])


def fold(text, lang):
    return fold_numerals(tokens(text, lang),
                         lambda t: read_numeral(t, lang), UNITS)


def view(toks):
    return [(t.text, t.is_number, t.char_start, t.char_end) for t in toks]


def test_zh_numeral_before_unit_folds_with_offsets():
    assert view(fold("我们一百零五天", "zh")) == [
        (FILLER_MARK + "我们", False, 0, 2), ("105", True, 2, 6), ("天", False, 6, 7)]


def test_zh_liang_before_measure_word():
    assert view(fold("两个", "zh"))[0] == ("2", True, 0, 1)


def test_ja_numeral_before_unit_folds():
    assert view(fold("二十五日", "ja"))[0] == ("25", True, 0, 3)


def test_numeral_without_unit_stays_a_word():
    out = fold("三千", "zh")
    assert [(t.text, t.is_number) for t in out] == [("三千", False)]


@pytest.mark.parametrize("text", ["一共", "一起", "一下", "一点儿", "十分",
                                  "我们一起去", "十分好"])
def test_zh_words_never_fold(text):
    assert not any(t.is_number for t in fold(text, "zh"))


@pytest.mark.parametrize("text", ["十分", "一緒"])
def test_ja_words_never_fold(text):
    assert not any(t.is_number for t in fold(text, "ja"))


def test_shipped_hook_folds_before_the_day_unit():
    out = fold_zh(tokens("一百零五天", "zh"))
    assert [(t.text, t.is_number) for t in out] == [("105", True), ("天", False)]


@pytest.mark.parametrize("lang", ["zh", "ja"])
def test_base_grammar_allow_list(lang):
    with open(os.path.join(LOCALE_DIR, lang, "lang.json"),
              encoding="utf-8") as fh:
        spec = json.load(fh)
    disabled = spec["base_grammar"]["disable"]
    # calendar_date reads "2026年12月25日" and "12月25日" through the locale
    # orders; clock_time reads "下午三点半" and "午後3時".
    assert set(BASE_GRAMMAR) - set(disabled) == {
        "calendar_date", "named_day", "weekday_ref", "weekday_of_week"}
    assert set(spec["constructions"]) == {
        "calendar_date", "clock_time", "relative_offset"}


def test_scan_numeral_run_is_one_word_and_stops_at_a_surface():
    from chronologia.extract.segment_cjk import scan
    nums = NUMERALS["zh"]
    assert scan("甲二十五乙", frozenset(), frozenset(), nums) == [
        (0, 1, False), (1, 4, True), (4, 5, False)]
    assert scan("二十一月", frozenset({"一月"}), frozenset(), nums) == [
        (0, 2, True), (2, 4, True)]


def test_zh_yi_dian_folds_but_yi_dian_er_does_not():
    assert view(fold("一点", "zh"))[0] == ("1", True, 0, 1)
    assert not any(t.is_number for t in fold("一点儿", "zh"))


def shipped(text):
    from chronologia.extract.loader import load_lang_spec
    spec = load_lang_spec("zh")
    toks = Tokenizer(spec.tokenizer).tokenize(text)
    return [(t.text, t.is_number) for t in spec.hook(spec.pre_hook(toks))]


def test_zh_weekday_digit_is_no_number():
    # numtag#490: numtag reads the 三 of 周三 as 3; the scan keeps 周三 one
    # weekday word, so the fold never reads it
    assert shipped("下周三开会") == [("下", False), ("周", False),
                                   ("周三", False), (FILLER_MARK + "开会", False)]


def test_zh_weekly_count_folds_no_weekday_number():
    assert not any(is_number for _, is_number in shipped("每周三次"))
