# -*- coding: utf-8 -*-
"""Han numerals for zh and ja: the CLDR spellings, the numeral class of the
scan, and the guard that folds a numeral only before a unit or clock word.

The gold values are the plain arithmetic of the CLDR 47 rbnf rules
(common/rbnf/zh.xml, ja.xml), written out by hand.  No unit .voc ships for
zh or ja, so the fold tests bind with the test-only set ``UNITS``.
"""
import json
import os

import pytest

from chronologia.extract import numfold_ja, numfold_zh
from chronologia.extract.base_grammar import BASE_GRAMMAR
from chronologia.extract.loader import LOCALE_DIR
from chronologia.extract.model import TokenizerModes
from chronologia.extract.segment_cjk import (FILLER_MARK, NUMERALS, blocklist,
                                             dictionary,
                                             fold_numerals, segment_tokens)
from chronologia.extract.tokenizer import Tokenizer

UNITS = frozenset({"天", "年", "个", "人", "日", "時", "点"})

ZH = {"〇": 0, "零": 0, "一": 1, "九": 9, "十": 10, "十二": 12, "二十": 20,
      "二十五": 25, "九十九": 99, "一百": 100, "一百〇五": 105,
      "一百零五": 105, "一百一十": 110, "一百一十二": 112, "三百": 300,
      "一千": 1000, "三千": 3000, "一千零五": 1005, "一千零一十": 1010,
      "一千零五十": 1050, "一千一百": 1100, "两": 2, "一万": 10000,
      "一万零五": 10005, "十二万": 120000, "二千零二十六": 2026}
ZH_NO = ["十十", "一十二", "百", "千", "一百五", "一百十", "一千五十",
         "两百", "二两", "万", "零五", "一二", "五十零"]
JA = {"〇": 0, "一": 1, "十": 10, "十二": 12, "二十五": 25, "百": 100,
      "百五": 105, "百十": 110, "三百": 300, "千": 1000, "千十": 1010,
      "三千": 3000, "一万": 10000, "十二万": 120000, "二千二十六": 2026}
JA_NO = ["一十", "一百", "一千", "一百零五", "百〇五", "万", "两", "十十",
         "零"]


@pytest.mark.parametrize("text,value", ZH.items())
def test_zh_reads_cldr_spelling(text, value):
    assert numfold_zh.read(text) == value


@pytest.mark.parametrize("text", ZH_NO)
def test_zh_refuses_other_spelling(text):
    assert numfold_zh.read(text) is None


@pytest.mark.parametrize("text,value", JA.items())
def test_ja_reads_cldr_spelling(text, value):
    assert numfold_ja.read(text) == value


@pytest.mark.parametrize("text", JA_NO)
def test_ja_refuses_other_spelling(text):
    assert numfold_ja.read(text) is None


@pytest.mark.parametrize("module", [numfold_zh, numfold_ja])
def test_spell_and_read_agree(module):
    for n in list(range(0, 3000)) + [10 ** k + d for k in range(4, 8)
                                     for d in (0, 5, 10, 105, 1010)]:
        assert module.read(module.spell(n)) == n


def tokens(text, lang):
    toks = Tokenizer(TokenizerModes()).tokenize(text)
    return segment_tokens(toks, dictionary(lang) | UNITS, blocklist(lang),
                          NUMERALS[lang])


def fold(text, lang, module):
    return fold_numerals(tokens(text, lang), module.read, UNITS)


def view(toks):
    return [(t.text, t.is_number, t.char_start, t.char_end) for t in toks]


def test_zh_numeral_before_unit_folds_with_offsets():
    assert view(fold("我们一百零五天", "zh", numfold_zh)) == [
        (FILLER_MARK + "我们", False, 0, 2), ("105", True, 2, 6), ("天", False, 6, 7)]


def test_zh_liang_before_measure_word():
    assert view(fold("两个", "zh", numfold_zh))[0] == ("2", True, 0, 1)


def test_ja_numeral_before_unit_folds():
    assert view(fold("二十五日", "ja", numfold_ja))[0] == ("25", True, 0, 3)


def test_numeral_without_unit_stays_a_word():
    out = fold("三千", "zh", numfold_zh)
    assert [(t.text, t.is_number) for t in out] == [("三千", False)]


@pytest.mark.parametrize("text", ["一共", "一起", "一下", "一点儿", "十分",
                                  "我们一起去", "十分好"])
def test_zh_words_never_fold(text):
    assert not any(t.is_number for t in fold(text, "zh", numfold_zh))


@pytest.mark.parametrize("text", ["十分", "一緒"])
def test_ja_words_never_fold(text):
    assert not any(t.is_number for t in fold(text, "ja", numfold_ja))


def test_shipped_hook_folds_before_the_day_unit():
    out = numfold_zh.fold_zh(tokens("一百零五天", "zh"))
    assert [(t.text, t.is_number) for t in out] == [("105", True), ("天", False)]


@pytest.mark.parametrize("lang", ["zh", "ja"])
def test_base_grammar_allow_list(lang):
    with open(os.path.join(LOCALE_DIR, lang, "lang.json"),
              encoding="utf-8") as fh:
        spec = json.load(fh)
    disabled = spec["base_grammar"]["disable"]
    assert set(BASE_GRAMMAR) - set(disabled) == {
        "named_day", "weekday_ref", "weekday_of_week"}
    assert set(spec["constructions"]) == {"relative_offset"}


def test_scan_numeral_run_is_one_word_and_stops_at_a_surface():
    from chronologia.extract.segment_cjk import scan
    nums = NUMERALS["zh"]
    assert scan("甲二十五乙", frozenset(), frozenset(), nums) == [
        (0, 1, False), (1, 4, True), (4, 5, False)]
    assert scan("二十一月", frozenset({"一月"}), frozenset(), nums) == [
        (0, 2, True), (2, 4, True)]


def test_zh_yi_dian_folds_but_yi_dian_er_does_not():
    assert view(fold("一点", "zh", numfold_zh))[0] == ("1", True, 0, 1)
    assert not any(t.is_number for t in fold("一点儿", "zh", numfold_zh))
