"""When an era name in running words joins the number beside it.

"44 before Christ" is a year, and the same words also stand before a clause or
a longer name: "In 2019, before Christ Church reopened", "meet me at 5 before
Christ".  The names are those of ``marker_bc_name.voc``.
"""
from __future__ import annotations

from typing import Collection, Sequence

from chronologia.extract.model import Token


def name_joins(tokens: Sequence[Token], first: int, end: int, leads: bool,
               at_words: Collection[str], articles: Collection[str]) -> bool:
    """Whether the era name ``tokens[first:end]`` dates the number beside it.

    ``leads`` tells that the name comes before its number ("Krisztus előtt
    44").  ``at_words`` are the words that announce a clock time, ``articles``
    the articles of the language.
    """
    if any(t.break_before for t in tokens[first + leads:end + leads]):
        return False
    if leads:
        return True
    # "before Christ Church", "before Christ the Redeemer": the capital counts
    # only in text that has lower-case words, the preposition of the name included
    after = tokens[end:end + 2]
    if len(after) == 2 and after[0].text in articles and not after[0].break_before:
        after = after[1:]
    if (after and after[0].cap and not after[0].break_before
            and any(t.text.isalpha() and not t.cap
                    for t in tokens[:end - 1])):
        return False
    # "at 5 before Christ"
    if first < 2 or tokens[first - 2].text not in at_words:
        return True
    hour = tokens[first - 1].text
    return hour.isdigit() and int(hour) > 24
