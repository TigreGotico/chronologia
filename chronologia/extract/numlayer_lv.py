"""The Latvian number fold: :mod:`chronologia.extract.numlayer_baltic`, and
the spoken half hour.

"pusčetri" is 3:30: "pus" (half) and the coming hour are one word, which the
fold splits for the ``FRACTION HOUR`` clock.  No source gives the compound
with "viens", so "pusviens" stays a word.

Sources: pronuncia.io, "How to Tell Time and Dates in Latvian for English
Speakers" ("Ir pusastoņi" is 7:30, "pusčetri" is half past three); the forms
of the scale words: Wiktionary, "tūkstotis", "miljons" and "miljards"
(https://en.wiktionary.org/wiki/t%C5%ABkstotis).
"""
from __future__ import annotations

from typing import Tuple

from numtag import spell

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import reindex
from chronologia.extract.numlayer_baltic import make_fold

_HALF = "pus"
_HOURS = {_HALF + spell(str(n), "lv")[0].text: n for n in range(2, 13)}
_SCALES = [stem + ending for stem in ("miljon", "miljard") for ending in
           ("s", "a", "am", "u", "i", "iem", "us")] + [
    "tūkstotis", "tūkstoša", "tūkstotim", "tūkstoti", "tūkstoši", "tūkstošu",
    "tūkstošiem", "tūkstošus", "tūkstoš"]

_fold = make_fold("lv", _SCALES, nominative=("ais",))


def fold_lv(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Latvian number fold."""
    out = []
    for t in _fold(tokens):
        hour = None if t.is_number else _HOURS.get(t.text)
        if hour is None:
            out.append(t)
            continue
        cut = None if t.char_start is None else t.char_start + len(_HALF)
        out += [Token(text=_HALF, raw=_HALF, index=0, char_start=t.char_start,
                      char_end=cut, cap=t.cap),
                Token(text=str(hour), raw=str(hour), index=0, is_number=True,
                      value=hour, char_start=cut, char_end=t.char_end)]
    return reindex(out)
