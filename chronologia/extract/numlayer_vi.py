"""Vietnamese date words over the numtag number layer.

numtag reads the spelled numbers, with the forms that the place of a digit
gives it ("mươi", "mốt", "tư", "lăm"), the filler "linh" or "lẻ" and the
regional pair "nghìn" and "ngàn".  This module holds what only a date phrase
decides:

* A weekday and a month are numbered: "thứ hai" is Monday and "tháng ba" is
  March.  A one-word numeral after "thứ" or "tháng" stays a word, because the
  ``weekday_`` and ``month_`` files name the whole phrase.  After a century
  word "thứ hai" is the ordinal: "thế kỷ thứ hai" is the second century.
* An amount with a scale word that counts no unit of time stays words.
  "ngày" and "tháng" also start a date, so "trả hai triệu ngày mai" is
  tomorrow.
* A round amount of 10,000 or more counts no unit of time that a direction word
  closes: "trả hai triệu tuần trước" is last week.  Only before "năm trước"
  it counts: "hai triệu năm trước" is two million years ago.
* A digit after a scale word is a short form: "hai triệu ba" is 2,300,000.
  Before a unit of time that it can count, the digit belongs to the unit:
  "chuyển hai triệu ba giờ trước" is three hours ago.
* "năm" is five and also "year".  numtag gives no number for a lone "năm".
  Right before a unit of time it counts that unit: "năm ngày" is five days
  and "năm năm" five years.
* "không" is zero and also "not".  Before "giờ" it is the hour 00.
* The minutes stand after the hour with "phút": "bốn giờ mười phút" is 04:10.

Sources: Wiktionary, "năm" (https://en.wiktionary.org/wiki/n%C4%83m), "thứ"
(https://en.wiktionary.org/wiki/th%E1%BB%A9) and "phút", "4 giờ 5 phút"
(https://en.wiktionary.org/wiki/ph%C3%BAt), and "mùng"
(https://en.wiktionary.org/wiki/m%C3%B9ng); the scale words: Wikipedia, "Vietnamese numerals"
(https://en.wikipedia.org/wiki/Vietnamese_numerals).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Tuple

from numtag import spell

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import reindex, run_extent
from chronologia.extract.numlayer import (Claims, DateWords, count_words, fold,
                                          is_count, locale_words, mention_end,
                                          mention_number, names_a_day)

_WORDS = DateWords(lang="vi", fractions=locale_words("vi", "clock_fraction_"),
                   counts=replace(count_words("vi"), scales=frozenset(
                       {"nghìn", "ngàn", "triệu", "tỷ", "tỉ"})))
_MONTHS = locale_words("vi", "month_")
#: The last words of the century and decade nouns: "kỷ" of "thế kỷ".
_SCOPES = frozenset(w.split()[-1] for w in locale_words("vi", "scope_unit_"))
#: The first word of each unit noun: "thế" of "thế kỷ".
_UNITS = frozenset(w.split()[0] for w in locale_words("vi", "unit_"))
_ORDINAL, _YEAR, _MONTH, _DAY = "thứ", "năm", "tháng", "ngày"
_HOUR, _MINUTE = "giờ", "phút"
#: The words between "ngày" and one of the first ten days of a month.
_EARLY_DAY = frozenset({"mùng", "mồng"})
_DIGITS = frozenset(spell(str(n), "vi")[0].text for n in range(1, 10))
#: The words before the digit of a short form.
_SCALES = _WORDS.counts.scales | {"trăm"}
#: The words after a unit that make it a relative period.
_RELATIVE = locale_words("vi", "marker_past.", "marker_last.",
                         "marker_future.", "marker_next.") | {
    "này", "nay", "tới", "qua"}


def _counts(tokens: Tuple[Token, ...], i: int) -> bool:
    """Do the words at ``i`` name the unit that the number before them counts,
    and no day or month: "ngày mai", "ngày ba", "tháng ba"?"""
    if tokens[i].text not in _UNITS:
        return False
    nxt = tokens[i + 1] if i + 1 < len(tokens) else None
    return nxt is None or not (
        f"{tokens[i].text} {nxt.text}" in _MONTHS
        or tokens[i].text == _DAY and (nxt.is_number or nxt.text in _EARLY_DAY
                                       or nxt.mention is not None)
        or names_a_day(tokens, i, "vi"))


def _dated_amount(tokens: Tuple[Token, ...], end: int) -> bool:
    """Is the mention before ``end`` an amount beside a relative period:
    "hai triệu" in "hai triệu tuần trước", "ba tỷ" in "ba tỷ năm năm trước"?"""
    if end + 1 == len(tokens):
        return False
    unit, nxt = tokens[end].text, tokens[end + 1].text
    if unit == _YEAR and nxt in _UNITS:
        return True
    value = mention_number(tokens[end - 1].mention)
    return (nxt in _RELATIVE and (unit, nxt) != (_YEAR, "trước")
            and value >= 10000 and value % 1000 == 0)


def _names(tokens: Tuple[Token, ...]) -> Claims:
    """Claim the numeral of a weekday or a month name, and an amount that
    counts no unit of time."""
    claimed = set()
    n = len(tokens)
    start = 0
    while start < n:
        if tokens[start].mention is None:
            start += 1
            continue
        end = mention_end(tokens, start)
        # the mention of an ordinal starts at "thứ"
        first = start + (tokens[start].text == _ORDINAL)
        head = tokens[first - 1].text if first else None
        if (end - first > 2 and end < n and head != _YEAR
                and tokens[end - 1].text in _DIGITS
                and tokens[end - 2].text in _SCALES
                and _counts(tokens, end)):
            claimed.update(range(start, end - 1))
            start = end
            continue
        if end - first == 1 and head in (_ORDINAL, _MONTH):
            named = first < 2 or tokens[first - 2].text not in _SCOPES
        else:
            named = (end < n and head != _YEAR
                     and (tokens[end].mention is None
                          or tokens[end].text == _ORDINAL)
                     and is_count(tokens, end, _WORDS.counts)
                     and (not _counts(tokens, end)
                          or _dated_amount(tokens, end)))
        if named:
            claimed.update(range(start, end))
        start = end
    return claimed, set(), {}


def _lone_words(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read "năm" before a unit of time as 5 and "không" before "giờ" as 0.
    A number after the year word is no count: "năm hai nghìn tháng ba"."""
    out = []
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1].text if i + 1 < len(tokens) else None
        head = tokens[i - 1].text if i else None
        value = None
        if t.count and head == _YEAR:
            t = replace(t, count=False)
        if (t.text == _YEAR and nxt in _UNITS
                and head not in (_ORDINAL, _MONTH)):
            value = 5
        elif t.text == "không" and nxt == _HOUR:
            value = 0
        out.append(t if value is None else replace(
            t, text=str(value), raw=str(value), is_number=True, value=value))
    return tuple(out)


def _clock(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Join an hour and its minutes into one clock literal: "4:10".

    No direction word stands beside the minutes, so the clock grammar has no
    place for them."""
    out = []
    i = 0
    while i < len(tokens):
        run = tokens[i:i + 4]
        if (len(run) == 4 and run[0].is_number and run[2].is_number
                and run[1].text == _HOUR and run[3].text == _MINUTE
                and run[0].value in range(24) and run[2].value in range(60)):
            text = f"{int(run[0].value)}:{int(run[2].value):02d}"
            start, end = run_extent(run)
            out.append(Token(text=text, raw=text, index=0, char_start=start,
                             char_end=end))
            i += 4
            continue
        out.append(tokens[i])
        i += 1
    return reindex(tuple(out))


def fold_vi(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Vietnamese number fold."""
    return _clock(_lone_words(fold(tokens, _WORDS, extra=_names)))
