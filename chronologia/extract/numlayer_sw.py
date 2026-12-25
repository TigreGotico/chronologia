"""Swahili date words over the numtag number layer.

numtag reads the numbers, with the concord of the counted noun ("tano",
"mitano").  A Swahili number follows its unit: "miaka elfu mbili" is two
thousand years.  So a number with a scale word that follows no unit, no month
and no year word, and stands before another word, is an amount: it stays
words, and "shilingi laki moja jana" is yesterday.

Source of the scale words: Wiktionary, Appendix:Swahili numbers
(https://en.wiktionary.org/wiki/Appendix:Swahili_numbers).
"""
from __future__ import annotations

from typing import Tuple

from chronologia.extract.model import Token
from chronologia.extract.numlayer import (Claims, DateWords, count_words, fold,
                                          locale_words, mention_end)

_WORDS = DateWords(lang="sw", fractions=frozenset(), counts=count_words("sw"))
_SCALES = frozenset({"mia", "elfu", "laki", "milioni", "bilioni"})
#: "saa tatu na nusu asubuhi": the half after an hour that a day part names.
_HALVES = frozenset({"nusu", "robo"})
_DAYPARTS = locale_words("sw", "daypart_")
_MONTHS = locale_words("sw", "month_")
#: The words before a number that is a count of a unit or a year: "miaka",
#: "mwaka", "mwaka wa", "mnamo", "tangu", "hadi".
_LEADS = (locale_words("sw", "unit_", "marker_year", "marker_at",
                       "marker_since", "marker_from", "marker_until")
          | {"wa"})


def _claims(tokens: Tuple[Token, ...]) -> Claims:
    claimed = set()
    start, n = 0, len(tokens)
    while start < n:
        if tokens[start].mention is None:
            start += 1
            continue
        end = mention_end(tokens, start)
        before = [t.text for t in tokens[max(0, start - 2):start]]
        if end < n:
            if (any(t.text in _SCALES for t in tokens[start:end])
                    and not (before and before[-1] in _LEADS)
                    and not _MONTHS.intersection(before)):
                claimed.update(range(start, end))
            elif (tokens[end - 1].text in _HALVES and end - start > 2
                  and tokens[end].text in _DAYPARTS):
                claimed.update((end - 2, end - 1))
        start = end
    return claimed, set(), {}


def fold_sw(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Swahili number fold."""
    return fold(tokens, _WORDS, extra=_claims)
