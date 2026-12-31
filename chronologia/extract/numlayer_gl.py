"""Galician date words over the numtag number layer."""
from __future__ import annotations

from dataclasses import replace
from typing import Tuple

from chronologia.extract.model import Token
from chronologia.extract.numlayer import (collapse_h_clock, glue_abbreviations,
                                          reindex)
from chronologia.extract.numlayer_romance import (DateWords, count_words,
                                                  fold, locale_words)

_WORDS = DateWords(
    lang="gl",
    fractions=locale_words("gl", "clock_fraction_") | {"cuartos"},
    definite=frozenset({"o", "a", "os", "as"}),
    quarter_articles=frozenset(),
    unit_nouns=frozenset({"segundos"}),
    unit_ordinals=frozenset({"segundo"}),
    counts=count_words("gl", locale_words("gl", "marker_since")))


#: Contractions of "de" with the indefinite article.  Real Academia Galega,
#: Dicionario, https://academia.gal/dicionario/-/termo/dunha: "Contracción da
#: preposición de co artigo indeterminado un, unha, uns, unhas."
_DE_ARTICLE = frozenset({"dun", "dunha"})
_OFFSET_LEADS = locale_words("gl", "marker_future")


def split_dun(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Galician ``pre_hook``: "dentro dunha hora" gives "dentro", "de",
    1 and "hora", as "dentro de unha hora" does.  numtag reads whole words, so
    it finds no numeral in "dunha"."""
    out = []
    for i, t in enumerate(tokens):
        if (t.text not in _DE_ARTICLE or i == 0
                or tokens[i - 1].text not in _OFFSET_LEADS):
            out.append(t)
            continue
        cut = t.char_start + 1
        out.append(replace(t, text="de", raw=t.raw[0], char_end=cut))
        out.append(replace(t, text="1", raw=t.raw[1:], is_number=True, value=1,
                           char_start=cut, break_before=False,
                           sentence_break_before=False))
    return reindex(tuple(out))


def fold_gl(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Galician number fold."""
    return fold(glue_abbreviations(collapse_h_clock(tokens)), _WORDS)
