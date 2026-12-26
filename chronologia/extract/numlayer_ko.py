"""Korean date words over the numtag number layer.

numtag holds the two Korean numeral series: the native one (하나, 둘; before a
counter 한, 두) and the Sino-Korean one (일, 이).  This module holds what only
a date phrase decides:

* The counter chooses the series.  The native series counts the hour of the
  clock (시), a span of hours (시간) and the native month (달).  The
  Sino-Korean series counts the minutes, the seconds and the calendar fields.
  A numeral of the other series, or a numeral with no counter, stays a word:
  numtag reads "이천" as 2000, and the word is also the name of a city.
* A lone digit is a number only before its counter.  numtag gives no number
  for "세" or "이", because each is also a common word.
* A numeral, its counter and a particle are often one written word:
  "열두시반에".  Such a word is cut only when numerals and their counters
  cover it to the end, so 시일 and 일요일 stay whole.
* A numeral can stand in more than one written word: "이 천 이 십 육 년".
  All the numeral words before the counter are one number, or none.
* 반 after a length is the half of its unit: "한 시간 반" is 90 minutes.
  반 is also a school class, so it stays a word before a person: "반 친구".
  A spelled count of 시간 or 달 before another word with 반 is not read.

Sources: Wikipedia, "Korean numerals"
(https://en.wikipedia.org/wiki/Korean_numerals), for the series of the hours,
the dates and the minutes; 표준국어대사전 (https://stdict.korean.go.kr), "두
시간", "한 달", 반(半) ("둘로 똑같이 나눈 것의 한 부분") and 반(班);
Unicode CLDR 47, ko ``dateFields``, for the other counters; ko.wikipedia, "교향곡
8번 (드보르자크)": "두 달 반 동안", from 26 August to 8 November, and "매리너 4호":
"7개월 반 동안", from 28 November to 14 July.
"""
from __future__ import annotations

import re
from dataclasses import replace
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple

from numtag import Form, spell, tag_numbers

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import numeric, reindex
from chronologia.extract.numlayer import covers, number_token

_NATIVE_COUNTERS = frozenset({"시", "시간", "달"})
_SINO_COUNTERS = frozenset({"분", "초", "년", "월", "일", "개월", "주",
                            "주일"})
_COUNTERS = _NATIVE_COUNTERS | _SINO_COUNTERS
#: The powers of ten of the Sino-Korean series.
_POWERS = "십백천만억조"
_HALF = "반"
#: The units of a length that 반 halves.  No source gives "일주일 반".
_LENGTHS = frozenset({"시간", "달", "개월", "주", "년"})
#: 반 with the endings written onto it: a suffix, then a particle or the copula
#: ("반짜리를", "반쯤이면", "반보다", "반인데요").  The particles of
#: :data:`_PARTICLES` are cut off before.
_HALF_WORD = re.compile(
    "반(?:(?:짜리|쯤|정도|가량|동안|만|간|씩|째)"
    r"(?:[을를은는이가의도만에면야]|이\w+|인\w*|입니\w*|으?로\w?)?"
    "|[을은의도요과]|하고|보다|처럼|만큼|에서|(?:까지|부터|밖에|에|으로)[는도]|으로"
    r"|이\w*|인|인데\w*|인가\w*|인지\w*|일까\w*|입니\w*|였\w*)?")
#: The spelled lengths that are read only when a word with 반 after them is the
#: half.  "한 시간 반복" and an ending that is not above leave no wrong hour.
_STRICT_LENGTHS = frozenset({"시간", "달"})
#: The persons of a school class: "반 친구" is a classmate.
_CLASS_NOUNS = ("친구", "아이", "애들", "학생", "대표", "담임")
#: at, from, until, every, only: written onto the noun before them.
_PARTICLES = ("부터", "까지", "마다", "밖에", "에")
#: A period word and the determiner and unit that it stands for.
_PERIODS = {"작년": ("지난", "해"), "올해": ("이번", "해"),
            "내년": ("다음", "해")}
_PERIOD = re.compile("(지난|이번|다음)(주일|주|달|해)")
#: "만일" is "if" and "일일" is "daily".
_WORDS = frozenset({"만일", "일일"})


@lru_cache(maxsize=None)
def _native() -> Dict[str, int]:
    """Each native numeral, alone and before a counter: 스물, 스무."""
    return {s.text: n for n in range(1, 100)
            for form in ({"variant": "native"}, {"case": "attributive"})
            for s in spell(str(n), "ko", first=True, **form)}


@lru_cache(maxsize=None)
def _digits() -> Dict[str, int]:
    return {spell(str(n), "ko", first=True)[0].text: n for n in range(1, 10)}


@lru_cache(maxsize=4096)
def _value(word: str, counter: str) -> Optional[int]:
    """The value of the numeral ``word`` in the series of ``counter``."""
    native = _native().get(word)
    if counter in _NATIVE_COUNTERS or native is not None:
        return native if counter in _NATIVE_COUNTERS else None
    if word in _digits():
        return _digits()[word]
    found = tag_numbers(word, "ko")
    if len(found) == 1 and found[0].text == word and found[0].value.isdigit():
        return int(found[0].value)
    return None


@lru_cache(maxsize=4096)
def _is_numeral(word: str) -> bool:
    """Is ``word`` a numeral, or a part of a Sino-Korean one: "천", "구"?"""
    return word in _native() or not word.strip("".join(_digits()) + _POWERS)


@lru_cache(maxsize=None)
def _groups() -> re.Pattern:
    """A numeral and its counter, or 반 after the hour."""
    native = "|".join(sorted(_native(), key=len, reverse=True))
    sino = "".join(_digits()) + _POWERS
    counters = "|".join(sorted(_SINO_COUNTERS, key=len, reverse=True))
    return re.compile(f"(?:({native})(시간|시|달)|([{sino}]+)({counters})"
                      f"|(?<=[간달월주년시])({_HALF}))")


def _cut(word: str) -> Tuple[str, ...]:
    """The parts of a written word: its numerals and counters, or the word."""
    if word in _PERIODS:
        return _PERIODS[word]
    period = _PERIOD.fullmatch(word)
    if period:
        return period.groups()
    if word in _WORDS or word in _native() or _value(word, "분") is not None:
        return (word,)
    parts: List[str] = []
    at = 0
    while at < len(word):
        group = _groups().match(word, at)
        if group is None:
            return (word,)
        found = [g for g in group.groups() if g]
        if len(found) == 2 and _value(*found) is None:
            return (word,)
        parts += found
        at = group.end()
    return tuple(parts)


def _split(tokens: Tuple[Token, ...]) -> List[Token]:
    out = []
    for tok in tokens:
        if tok.is_number:
            out.append(tok)
            continue
        particle = next((p for p in _PARTICLES if tok.text.endswith(p)
                         and len(tok.text) > len(p)), "")
        stem = tok.text[:len(tok.text) - len(particle)]
        parts = _cut(stem) + ((particle,) if particle else ())
        if len(parts) == 1:
            out.append(tok)
            continue
        at = tok.char_start
        for part in parts:
            start, end = at, None if at is None else at + len(part)
            if stem in _PERIODS and part != particle and at is not None:
                # 작년 is no written "지난 해", so both words span it
                start, end = tok.char_start, tok.char_start + len(stem)
                at = end if part == parts[1] else at
            else:
                at = end
            out.append(Token(text=part, raw=part, index=0, char_start=start,
                             char_end=end))
    return out


def _number(run: List[Token], counter: str) -> Tuple[int, Optional[Token]]:
    """The number that ends ``run`` before ``counter``, and where it starts."""
    end = len(run)
    m = run[-1].mention
    if m is not None and m.form is Form.MIXED:
        start = end
        while start and run[start - 1].mention is m:
            start -= 1
        if counter in _SINO_COUNTERS and covers(tuple(run[start:]), m):
            return start, number_token(m, run[start], run[-1])
        return end, None
    start = end
    while start and not run[start - 1].is_number and _is_numeral(
            run[start - 1].text):
        start -= 1
    for first in range(start, end):
        value = _value("".join(t.text for t in run[first:]), counter)
        if value is not None:
            return first, numeric(run[first], value, run[-1])
    return end, None


def _halves(tokens: Sequence[Token], i: int) -> bool:
    """Is ``tokens[i]`` the half of the unit before it?"""
    return (_HALF_WORD.fullmatch(tokens[i].text) is not None
            and not (tokens[i].text == _HALF and i + 1 < len(tokens)
                     and tokens[i + 1].text.startswith(_CLASS_NOUNS)))


def _add_halves(tokens: List[Token]) -> List[Token]:
    """Add the half to the number before its unit: "한 시간 반" counts 1.5."""
    out: List[Token] = []
    for i, tok in enumerate(tokens):
        if (len(out) > 1 and out[-1].text in _LENGTHS and out[-2].is_number
                and out[-2].value is not None and out[-2].value % 1 == 0
                and _halves(tokens, i)):
            value = out[-2].value + 0.5
            out[-2] = replace(out[-2], text=str(value), raw=str(value),
                              value=value)
            end = tok.char_end
            if end is not None:
                end -= len(tok.text) - len(_HALF)
            out[-1] = replace(out[-1], char_end=end)
            if tok.text != _HALF:
                rest = tok.text[len(_HALF):]
                out.append(replace(tok, text=rest, raw=rest, char_start=end))
            continue
        out.append(tok)
    return out


def fold_ko(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Korean number fold."""
    out: List[Token] = []
    words = _split(tokens)
    for i, tok in enumerate(words):
        other = (tok.text in _STRICT_LENGTHS and i + 1 < len(words)
                 and words[i + 1].text.startswith(_HALF)
                 and not _halves(words, i + 1))
        if tok.text in _COUNTERS and not other and out and (
                not out[-1].is_number or out[-1].mention is not None):
            start, number = _number(out, tok.text)
            if number is not None:
                out[start:] = [number]
        out.append(tok)
    return reindex(_add_halves(out))
