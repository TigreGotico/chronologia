"""The Lithuanian number fold: :mod:`chronologia.extract.numlayer_baltic`.

Sources of the forms: Wiktionary, "tūkstantis", "milijonas" and "milijardas"
(https://en.wiktionary.org/wiki/t%C5%ABkstantis).  "pusė pirmos" (12:30) beside
the cardinal of the other hours: elon.io, "Ordinal Numerals 1st to 12th and
Kelinta valanda?".
"""
from chronologia.extract.numlayer_baltic import make_fold

_SCALES = [stem + ending for stem in ("milijon", "milijard") for ending in
           ("as", "o", "ui", "ą", "u", "ai", "ų", "ams", "us", "ais")] + [
    "tūkstantis", "tūkstančio", "tūkstančiui", "tūkstantį", "tūkstančiu",
    "tūkstančiai", "tūkstančių", "tūkstančiams", "tūkstančius",
    "tūkstančiais"]

fold_lt = make_fold("lt", _SCALES, nominative=("as", "a", "asis", "oji"),
                    halves=("su", "puse"))
