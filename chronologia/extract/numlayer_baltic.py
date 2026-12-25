"""Date words over the numtag number layer, shared by the Latvian and the
Lithuanian fold.

numtag reads the cardinals and the ordinals in every case form.  This module
holds what a date phrase decides:

* An ordinal before a unit ranks that unit and counts none: Lithuanian
  "trečią valandą" is "at three o'clock" and not three hours.  It stays a
  word, except before a year, a decade or a century, and before the day word
  after a month ("birželio penktą dieną", on 5 June).
* After the half hour word the hour is a cardinal, and only "one" is an
  ordinal: Lithuanian "pusė trijų" is 2:30 and "pusė pirmos" 12:30.
* An ordinal of 1000 or more before the year word is that year: Latvian "divi
  tūkstoši divdesmit septītais gads" is 2027.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable, Collection, Tuple

from numtag import Kind

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import reindex
from chronologia.extract.numlayer import (Claims, DateWords, count_words, fold,
                                          locale_words, mention_end)

#: "of the year": before another word it names a part of the year ("2017. gada
#: maija", of May 2017), and not the whole year.
_GENITIVE = frozenset({"gada", "metų"})


def make_fold(lang: str, scales: Collection[str], nominative: Tuple[str, ...],
              halves: Tuple[str, str] = ("", "")
              ) -> Callable[[Tuple[Token, ...]], Tuple[Token, ...]]:
    """The number fold of ``lang``.

    ``scales`` are the forms of "thousand", "million" and "billion".  An
    ordinal with an ending in ``nominative`` names a week or a day of a
    period, and the grammar reads it.  ``halves`` are the two words of "and a
    half", which add to the number before them.
    """
    words = DateWords(lang=lang,
                      fractions=locale_words(lang, "clock_fraction_"),
                      counts=replace(count_words(lang),
                                     scales=frozenset(scales)))
    months = locale_words(lang, "month_")
    years = locale_words(lang, "marker_year_word")
    days = locale_words(lang, "unit_day", "unit1_day")
    ranked = (locale_words(lang, "unit_", "unit1_") - years
              - locale_words(lang, "scope_unit_"))

    def claims(tokens: Tuple[Token, ...]) -> Claims:
        claimed = set()
        start, n = 0, len(tokens)
        while start < n:
            m = tokens[start].mention
            if m is None:
                start += 1
                continue
            end = mention_end(tokens, start)
            before = tokens[start - 1].text if start else None
            nxt = tokens[end].text if end < n else None
            if ((m.kind is Kind.ORDINAL and nxt in ranked
                 and not tokens[end - 1].text.endswith(nominative)
                 and not (nxt in days and before in months))
                    or (m.kind is Kind.ORDINAL and before in words.fractions
                        and m.value != "1")
                    or (before, tokens[start].text) == halves):
                claimed.update(range(start, end))
            start = end
        return claimed, set(), {}

    def named_years(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
        out = []
        for i, t in enumerate(tokens):
            last = out[-1] if out else None
            if (last is not None and t.text in years and last.is_number
                    and last.ordinal and last.value >= 1000):
                nxt = tokens[i + 1] if i + 1 < len(tokens) else None
                year = replace(last, ordinal=False, count=False)
                if nxt is not None and (nxt.is_number or nxt.text in months):
                    out[-1] = year
                elif nxt is None or t.text not in _GENITIVE:
                    out[-1] = replace(year, char_end=t.char_end)
                    continue
            out.append(t)
        return reindex(out)

    return lambda tokens: named_years(fold(tokens, words, extra=claims))
