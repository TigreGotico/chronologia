# -*- coding: utf-8 -*-
"""Han numeral folding for Chinese.

The digits are 〇 or 零 (0) and 一 二 三 四 五 六 七 八 九 (1-9).  The place
words are 十 (10), 百 (100), 千 (1000) and 万 (10 000).  A numeral reads only
in its CLDR spelling, which :func:`spell` builds:

* 10-19 is 十 plus the unit (十二); 20-99 is the tens digit, 十 and the unit
  (二十五).
* 百 and 千 always take a multiplier (一百, 三千), and 万 takes a multiplier up
  to 9999 (十二万).
* A gap below a place takes one zero (一百零五, 一千零五十).  A tens 1 after a
  zero or after 百 keeps its 一 (一百一十, 一千零一十).
* The spellout-numbering rules write the zero 〇, the spellout-cardinal rules
  write 零.  Both read.

两 (2) reads only as a whole numeral (两 before a measure word).  As a
multiplier inside a longer numeral (两百) it does not read.

A numeral folds to a digit token only when a unit or clock word of the
locale follows it (:func:`~chronologia.extract.segment_cjk.fold_numerals`).

Sources: Unicode CLDR 47 (release-47, 2ef784e3a416),
``common/rbnf/zh.xml``, rulesets ``spellout-numbering``, ``number2``-
``number4``, ``spellout-cardinal`` and ``cardinal2``-``cardinal4``.  两:
en.wiktionary 兩, rev 95667406, usage notes (secondary): «In many lects,
including Standard Mandarin, 兩 is used when counting things with a measure
word, 二 is used in numbers».
"""
from __future__ import annotations

from typing import Optional, Tuple

from chronologia.extract.model import Token
from chronologia.extract.segment_cjk import binders, fold_numerals

DIGITS = "〇一二三四五六七八九"
PLACES = {"十": 10, "百": 100, "千": 1000, "万": 10000}
LIMIT = 10 ** 8


def spell(n: int, zero: str = "〇") -> str:
    """The CLDR spelling of ``0 <= n < 10**8``, with ``zero`` as the gap mark."""
    if n < 10:
        return zero if n == 0 else DIGITS[n]
    if n < 20:
        return "十" + (DIGITS[n - 10] if n > 10 else "")
    if n < 100:
        return DIGITS[n // 10] + "十" + (DIGITS[n % 10] if n % 10 else "")
    for place, word in ((10000, "万"), (1000, "千"), (100, "百")):
        if n >= place:
            head, rest = divmod(n, place)
            out = spell(head, zero) + word
            if not rest:
                return out
            if rest < place // 10:
                out += zero
                if 10 <= rest < 20:
                    out += "一"
            elif place == 100 and rest < 20:
                out += "一"
            return out + spell(rest, zero)
    raise AssertionError(n)


def han_value(text: str) -> Optional[int]:
    """The plain arithmetic value of a Han numeral, or ``None``."""
    total = section = digit = 0
    for ch in text:
        if ch in "〇零":
            digit = 0
        elif ch in DIGITS:
            digit = DIGITS.index(ch)
        elif ch == "万":
            total += (section + digit) * 10000
            section = digit = 0
        elif ch in PLACES:
            section += (digit or 1) * PLACES[ch]
            digit = 0
        else:
            return None
    return total + section + digit


def read(text: str) -> Optional[int]:
    """The value of ``text`` if it is a CLDR spelling, else ``None``."""
    if text == "两":
        return 2
    value = han_value(text)
    if value is None or value >= LIMIT:
        return None
    return value if text in (spell(value), spell(value, "零")) else None


def fold_zh(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return fold_numerals(tokens, read, binders("zh"))
