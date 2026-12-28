"""Swahili date words over the numtag number layer.

numtag reads the numbers, with the concord of the counted noun ("tano",
"mitano").  A Swahili number follows the word that takes it: "miaka elfu
mbili" is two thousand years.  So :data:`_TAKERS` has no word that stands
after its number, and every other number is words: "shilingi laki moja jana"
is yesterday, and "mwezi wa kumi" (October) is no ten months.

Source of the scale words: Wiktionary, Appendix:Swahili numbers
(https://en.wiktionary.org/wiki/Appendix:Swahili_numbers).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Tuple

from chronologia.extract.model import Token
from chronologia.extract.numlayer import (BIG_COUNT, CLOCK_UNIT_COUNT, COUNT, DAY,
                                          NUMBER, YEAR, Claims, DateWords,
                                          Takers, count_words, fold,
                                          locale_words, mention_end,
                                          numbers_in_place)

_WORDS = DateWords(lang="sw", fractions=frozenset(), counts=count_words("sw"))
_HOUR = "saa"
_HALVES = frozenset({"nusu", "robo"})
_DAYPARTS = locale_words("sw", "daypart_")

_TAKERS = Takers(
    before={
        **dict.fromkeys(locale_words("sw", "unit_"), BIG_COUNT),  # siku tatu
        **dict.fromkeys(("saa", "dakika", "sekunde"), CLOCK_UNIT_COUNT),
        "miaka": COUNT, "mwaka": YEAR, "mwaka wa": YEAR,
        "tarehe": DAY,
        # tangu, hadi, mnamo, baada ya, kati ya
        **dict.fromkeys(locale_words(
            "sw", "marker_since", "marker_until", "marker_from", "marker_at",
            "marker_after", "marker_before", "marker_between"), YEAR),
        f"{NUMBER} na": YEAR,                                 # kati ya X na Y
    },
    after={},
    months=locale_words("sw", "month_"))
#: The word that makes an ordinal of the number after it, in the noun classes
#: of its noun: "siku ya tatu", "mwezi wa kumi".
_CONNECTIVES = frozenset({"wa", "ya", "la", "cha", "za", "vya", "pa", "kwa",
                          "mwa"})
#: Nine, beside "tisa".
_NINE = {"kenda": (9, False)}


def _clock_halves(tokens: Tuple[Token, ...]) -> Claims:
    """The half of an hour stays words beside a day part, because the clock
    has no place for it: "saa tatu na nusu asubuhi"."""
    claimed = set()
    if any(t.text in _DAYPARTS for t in tokens):
        for i, t in enumerate(tokens):
            if t.mention is not None and i and tokens[i - 1].text == _HOUR:
                end = mention_end(tokens, i)
                if end - i > 2 and tokens[end - 1].text in _HALVES:
                    claimed.update((end - 2, end - 1))
    return claimed, set(), {}


def _connective_outside(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """``tokens`` with the connective before an ordinal as a word of its own,
    so that "siku ya tatu Machi" has no number directly after its unit."""
    return tuple(
        replace(t, mention=None)
        if (t.mention is not None and t.text in _CONNECTIVES
            and not (i and tokens[i - 1].mention is t.mention)
            and i + 1 < len(tokens) and tokens[i + 1].mention is t.mention)
        else t for i, t in enumerate(tokens))


def fold_sw(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Swahili number fold."""
    return fold(numbers_in_place(_connective_outside(tokens), _TAKERS), _WORDS,
                extra=_clock_halves, table=_NINE)
