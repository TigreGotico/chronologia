"""Vietnamese date words over the numtag number layer.

numtag reads the spelled numbers, with the forms that the place of a digit
gives it ("mươi", "mốt", "tư", "lăm"), the filler "linh" or "lẻ" and the
regional pair "nghìn" and "ngàn".  This module holds what only a date phrase
decides:

* A weekday and a month are numbered: "thứ hai" is Monday and "tháng ba" is
  March.  A one-word numeral after "thứ" or "tháng" stays a word, because the
  ``weekday_`` and ``month_`` files name the whole phrase.  After a century
  word "thứ hai" is the ordinal: "thế kỷ thứ hai" is the second century.
* A number needs a word beside it that takes it, from :data:`_TAKERS`.  All
  other numbers are one word each, so "trả một triệu rưỡi hôm qua" is
  yesterday and "phòng ba trăm hai hai giờ chiều" is two o'clock.
* A digit after a scale word is a short form: "hai triệu ba" is 2,300,000.
  Before a unit of time the digit counts that unit: "chuyển hai triệu ba giờ
  trước" is three hours ago.  In a year the digit is a unit digit: "năm hai
  nghìn ba" is 2003.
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
from chronologia.extract.numfold_engine import numeric, reindex, run_extent
from chronologia.extract.numlayer import (BIG_COUNT, CLOCK, CLOCK_UNIT_COUNT,
                                          COUNT, DAY, MONTH, PERIOD_LIMIT,
                                          UNIT_LIMIT, VETO, YEAR, YEARS,
                                          Claims, DateWords, Takers,
                                          count_words, fold, limit_after,
                                          locale_words, mention_end,
                                          mention_number, numbers_in_place,
                                          one_word)

_WORDS = DateWords(lang="vi", fractions=locale_words("vi", "clock_fraction_"),
                   counts=replace(count_words("vi"), scales=frozenset(
                       {"nghìn", "ngàn", "triệu", "tỷ", "tỉ"})))
_MONTHS = locale_words("vi", "month_")
#: The last words of the century and decade nouns: "kỷ" of "thế kỷ".
_SCOPES = frozenset(w.split()[-1] for w in locale_words("vi", "scope_unit_"))
#: The first word of each unit noun: "thế" of "thế kỷ".
_UNITS = frozenset(w.split()[0] for w in locale_words("vi", "unit_"))
_ORDINAL, _YEAR, _MONTH, _DAY = "thứ", "năm", "tháng", "ngày"
_HOUR, _MINUTE, _SECOND, _WEEK = "giờ", "phút", "giây", "tuần"
_DIRECTIONS = locale_words("vi", "marker_past.", "marker_last.",
                           "marker_future.", "marker_next.")
#: The units that a direction word makes one period: "tuần trước", last week.
_PERIODS = frozenset({_WEEK, _MONTH, _YEAR})
#: The start of "trước công nguyên" (before Christ), and its short form.
_BC = ("trước công", "tcn")
_THOUSANDS = frozenset({"nghìn", "ngàn"})
_DIGITS = {spell(str(n), "vi")[0].text: n for n in range(1, 10)}
#: The other digits of a short form: "hai nghìn mốt".
_YEAR_DIGITS = {"mốt": 1, "tư": 4}
#: After a scale word these end a price, and no count of a period: "ba trăm
#: rưỡi tuần trước".
_PRICE_ENDS = frozenset({"mốt", "tư", "rưỡi"})
#: The words before the digit of a short form.
_SCALES = _WORDS.counts.scales | {"trăm"}

_TAKERS = Takers(
    before={
        _ORDINAL: COUNT, **dict.fromkeys(_SCOPES, COUNT),  # thứ hai, thế kỷ hai
        _DAY: DAY, "mùng": DAY, "mồng": DAY,             # ngày ba, mùng ba
        _MONTH: MONTH, _YEAR: YEAR,                      # tháng ba, năm hai nghìn
        "lúc": CLOCK,                                    # lúc ba rưỡi
        **dict.fromkeys(locale_words("vi", "clock_dir_"), CLOCK),  # kém mười
    },
    after={
        **dict.fromkeys(_UNITS, BIG_COUNT),              # một nghìn tuần
        **dict.fromkeys((_HOUR, _MINUTE, _SECOND), CLOCK_UNIT_COUNT),
        _YEAR: COUNT,                                    # hai triệu năm
        **dict.fromkeys(locale_words("vi", "named_day_"), VETO),  # ngày mai
        **dict.fromkeys(_WORDS.fractions, CLOCK),        # hai rưỡi
        **dict.fromkeys(_BC, YEAR),                      # trước công nguyên
        f"{_YEAR} trước": COUNT,                         # hai triệu năm trước
        # "năm giờ" is five hours: "trả hai triệu năm giờ chiều"
        **{f"{_YEAR} {unit}": UNIT_LIMIT - 1 for unit in _UNITS},
        # "ngày hôm qua" is yesterday, "tuần này" this week
        f"{_DAY} hôm": PERIOD_LIMIT - 1,
        **{f"{unit} này": PERIOD_LIMIT - 1 for unit in _UNITS},
    },
    months=_MONTHS,
    before_direction={
        **dict.fromkeys(_UNITS, UNIT_LIMIT - 1),
        _WEEK: PERIOD_LIMIT - 1, _MONTH: PERIOD_LIMIT - 1,
    },
    directions=_DIRECTIONS,
    date_openers=frozenset({_DAY, _MONTH, _YEAR}))


def _counted(tokens: Tuple[Token, ...], i: int) -> bool:
    """Do the words at ``i`` name a unit, and no day or month: "ngày mai",
    "tháng ba"?"""
    if i >= len(tokens) or tokens[i].text not in _UNITS:
        return False
    if i + 1 == len(tokens):
        return True
    nxt = tokens[i + 1]
    phrase = f"{tokens[i].text} {nxt.text}"
    return (phrase not in _MONTHS and _TAKERS.after.get(phrase, COUNT) == COUNT
            and not (tokens[i].text in _TAKERS.date_openers
                     and (nxt.is_number or nxt.mention is not None
                          or nxt.text in _TAKERS.before)))


def _tens_after_scale(tokens: Tuple[Token, ...], start: int, end: int
                      ) -> Tuple[Token, ...]:
    """The mention from ``start`` to ``end`` as an amount and a number from 10
    to 99 that counts the word after it: "trả hai triệu | mười giờ trước",
    "trả hai triệu | mười rưỡi chiều".  Empty when it is one number.

    A zero in the hundreds is spoken "không trăm": 10,055 is "mười nghìn không
    trăm năm mươi lăm" (Wikipedia, "Vietnamese numerals").  So tens straight
    after "nghìn" or "triệu" are a number of their own.  A year drops the
    zero: "hai nghìn mười", "ba nghìn mười trước công nguyên"."""
    half = tokens[end - 1].text in _WORDS.fractions
    texts = [t.text for t in tokens[start:end - half]]
    tens = max((k + 1 for k, text in enumerate(texts)
                if text in _WORDS.counts.scales), default=0)
    value = int(mention_number(tokens[start].mention))
    if (not 0 < tens < len(texts) or "trăm" in texts[tens:]
            or value % 1000 not in range(10, 100) or value in YEARS
            or _before_christ(tokens, end)
            or limit_after(tokens, end - half, _TAKERS) <= 0):
        return ()
    first = start + tens
    return (one_word(tokens[start:first]),
            numeric(tokens[first], value % 1000, tokens[end - half - 1]),
            *(replace(t, mention=None) for t in tokens[end - half:end]))


def _short_forms(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read the digit after a scale word: a unit digit in a year, and the
    count of a unit of time that follows it."""
    out = []
    i, n = 0, len(tokens)
    while i < n:
        m = tokens[i].mention
        if m is None:
            out.append(tokens[i])
            i += 1
            continue
        start, i = i, mention_end(tokens, i)
        run, last = tokens[start:i], tokens[i - 1]
        scale = tokens[i - 2].text if len(run) > 1 else None
        head = tokens[start - 1].text if start else None
        if head == _YEAR or start > 1 and (
                f"{tokens[start - 2].text} {head}" in _MONTHS):
            digit = _DIGITS.get(last.text) or _YEAR_DIGITS.get(last.text)
            follows = _DIGITS.get(tokens[i].text) if i < n else None
            if scale in _THOUSANDS and digit:
                # numtag reads the digit as hundreds
                year = mention_number(m) - 99 * digit
                out.append(numeric(run[0], year, last))
            elif (last.text in _THOUSANDS and follows
                  and mention_end(tokens, i) == i + 1
                  and not _counted(tokens, i + 1)
                  and not (i + 1 < n and tokens[i + 1].text in _DIRECTIONS)):
                out.append(numeric(run[0], mention_number(m) + follows,
                                   tokens[i]))
                i += 1
            else:
                out.extend(run)
        elif (scale in _SCALES and last.text in _DIGITS
              and _counted(tokens, i)):
            out += [one_word(run[:-1]),
                    numeric(last, _DIGITS[last.text])]
        elif (scale in _SCALES and last.text in _PRICE_ENDS
              and i + 1 < n and tokens[i].text in _PERIODS
              and tokens[i + 1].text in _DIRECTIONS
              and (tokens[i].text, tokens[i + 1].text) != (_YEAR, "trước")):
            out.append(one_word(run))
        elif split := _tens_after_scale(tokens, start, i):
            out += split
        else:
            out.extend(run)
    return reindex(tuple(out))


def _before_christ(tokens: Tuple[Token, ...], i: int) -> bool:
    """Do the words at ``i`` start "trước công nguyên", or its short form?"""
    return " ".join(t.text for t in tokens[i:i + 2]) == _BC[0] or (
        i < len(tokens) and tokens[i].text == _BC[1])


def _names(tokens: Tuple[Token, ...]) -> Claims:
    """Claim the numeral of a weekday or a month name, and keep the year
    before Christ a number."""
    claimed, kept = set(), set()
    for i, t in enumerate(tokens):
        if t.mention is None or i and tokens[i - 1].mention is t.mention:
            continue
        end = mention_end(tokens, i)
        # the mention of an ordinal starts at "thứ"
        first = i + (t.text == _ORDINAL)
        if (end - first == 1 and first
                and tokens[first - 1].text in (_ORDINAL, _MONTH)
                and (first < 2 or tokens[first - 2].text not in _SCOPES)):
            claimed.update(range(i, end))
        if _before_christ(tokens, end):
            kept.update(range(i, end))
    return claimed, kept, {}


def _lone_words(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read "năm" before a unit of time as 5 and "không" before "giờ" as 0.
    A year is no count: "năm hai nghìn tháng ba", "hai nghìn trước công
    nguyên"."""
    out = []
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1].text if i + 1 < len(tokens) else None
        head = tokens[i - 1].text if i else None
        value = None
        if t.count and (head == _YEAR or _before_christ(tokens, i + 1)):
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
    tokens = numbers_in_place(_short_forms(tokens), _TAKERS)
    return _clock(_lone_words(fold(tokens, _WORDS, extra=_names)))
