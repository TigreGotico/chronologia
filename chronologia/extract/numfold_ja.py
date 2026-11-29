# -*- coding: utf-8 -*-
"""Han numeral folding for Japanese.

The digits are 〇 (0) and 一 二 三 四 五 六 七 八 九 (1-9).  The place words are
十 (10), 百 (100), 千 (1000) and 万 (10 000).  A numeral reads only in its CLDR
spelling, which :func:`spell` builds:

* 十, 百 and 千 take no 一 (十二, 百五, 千), and take a multiplier from 2 up
  (二十五, 三百, 三千).
* 万 always takes a multiplier (一万, 十二万).
* A gap below a place takes no zero (百五 is 105, 千十 is 1010).

A numeral folds to a digit token only when a unit or clock word of the
locale follows it (:func:`~chronologia.extract.segment_cjk.fold_numerals`).

Source: Unicode CLDR 47 (release-47, 2ef784e3a416), ``common/rbnf/ja.xml``,
rulesets ``spellout-numbering`` and ``spellout-cardinal``.
"""
from __future__ import annotations

from typing import Optional, Tuple

from chronologia.extract.model import Token
from chronologia.extract.numfold_zh import han_value
from chronologia.extract.segment_cjk import binders, fold_numerals

DIGITS = "〇一二三四五六七八九"
LIMIT = 10 ** 8


def spell(n: int) -> str:
    """The CLDR spelling of ``0 <= n < 10**8``."""
    if n < 10:
        return DIGITS[n]
    head, rest = (divmod(n, 10000) if n >= 10000 else (0, n))
    out = spell(head) + "万" if head else ""
    for place, word in ((1000, "千"), (100, "百"), (10, "十")):
        count, rest = divmod(rest, place)
        if count:
            out += (DIGITS[count] if count > 1 else "") + word
    return out + (DIGITS[rest] if rest else "")


def read(text: str) -> Optional[int]:
    """The value of ``text`` if it is a CLDR spelling, else ``None``."""
    value = han_value(text)
    if value is None or value >= LIMIT:
        return None
    return value if text == spell(value) else None


def fold_ja(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return fold_numerals(tokens, read, binders("ja"))
