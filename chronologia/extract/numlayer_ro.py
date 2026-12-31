"""Romanian date words over the numtag number layer."""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import Tuple

from chronologia.extract.model import Token
from chronologia.extract.numlayer import (collapse_phrase, drop_digit_suffix,
                                          glue_abbreviations,
                                          with_marked_h_clock, word_numbers)
from chronologia.extract.numlayer_romance import (DateWords, count_words,
                                                  fold, locale_words)

_WORDS = DateWords(
    lang="ro",
    fractions=locale_words("ro", "clock_fraction_"),
    definite=frozenset(),
    # "un sfert", "o jumătate": the article before the fraction
    quarter_articles=frozenset({"un", "o"}),
    unit_nouns=frozenset(),
    unit_ordinals=frozenset(),
    counts=count_words("ro", locale_words("ro", "marker_since")))
_PHRASES = [
    (["înainte", "de", "hristos"], "ihr"), (["inainte", "de", "hristos"], "ihr"),
    (["după", "hristos"], "dhr"), (["dupa", "hristos"], "dhr"),
    (["î", "hr"], "ihr"), (["i", "hr"], "ihr"), (["d", "hr"], "dhr"),
    (["miezul", "nopții"], "miezulnoptii"), (["miezul", "noptii"], "miezulnoptii"),
    (["week", "end"], "weekend"),
]
#: The cardinals "două" (2) and "nouă" (9) written without diacritics, which
#: numtag does not read: "doua minute".  After "a" the same spelling is the
#: ordinal ("a doua zi"), which numtag reads (DOOM 3, "doilea" and "doi").
_NO_DIACRITICS = {"doua": (2, False), "noua": (9, False)}
#: The endings a digit ordinal takes: "al 2-lea", "a 3-a".
_ORD_SUFFIXES = frozenset({"lea", "a", "ea", "le"})

#: The day 1 of a month, with its older spelling and without diacritics
#: (dexonline "întâi"; Wikipedia "Romanian numbers": "For the first day of a
#: month the ordinal number întâi is often used").
_SPOKEN_FIRST = frozenset({"întâi", "întîi", "intai"})
#: Month names that are also another word: "mai" (more), "noi" (we).
_HOMOGRAPHS = locale_words("ro", "marker_homograph_month")
_MONTHS = locale_words("ro", "month_") - _HOMOGRAPHS
#: The prepositions of a date: "pe întâi mai", "de la întâi mai".
_DATE_PREPOSITIONS = locale_words(
    "ro", "marker_from", "marker_date_lead", "marker_after", "marker_until",
    "marker_at", "marker_of")
#: What a clock, a part of the day or a weekday starts with, behind a date.
_CLOCK = locale_words("ro", "marker_oclock", "clock_landmark_")
_DAY_WORDS = locale_words("ro", "daypart_", "weekday_") | _CLOCK


def _is_year(token: Token) -> bool:
    """Whether a number of a thousand or more starts at ``token``, in digits or
    in words. A small number counts something: "întâi mai două cafele"."""
    value = token.mention.value if token.mention else token.value
    return value is not None and Fraction(value) >= 1000


def _first_of_month(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read "întâi" before a month name as the day 1.

    "Întâi mai mergem" is "first we still go", so before "mai" it is the day
    only behind a preposition of a date, before a year, a clock, a part of the
    day or a weekday, or when "mai" ends the clause. "Mai întâi" is "first of
    all" (dexonline "întâi": "în primul rând"), and never a day.
    """
    out = list(tokens)
    for i, (first, month) in enumerate(zip(tokens, tokens[1:])):
        if first.text not in _SPOKEN_FIRST or month.break_before:
            continue
        if i and tokens[i - 1].text == "mai" and not first.break_before:
            continue
        behind = tokens[i + 2] if i + 2 < len(tokens) else None
        at_clock = (tuple(t.text for t in tokens[i + 2:i + 4])
                    in {("la", word) for word in _CLOCK})
        if month.text in _MONTHS or month.text == "mai" and (
                behind is None or behind.break_before or _is_year(behind)
                or behind.text in _DAY_WORDS or at_clock
                or i and tokens[i - 1].text in _DATE_PREPOSITIONS):
            out[i] = replace(first, text="1", raw="1", value=1, is_number=True,
                             spelled=first.text)
    return tuple(out)


def _fold_ro(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    for seq, surface in _PHRASES:
        tokens = collapse_phrase(tokens, seq, surface)
    tokens = _first_of_month(tokens)
    tokens = word_numbers(drop_digit_suffix(tokens, _ORD_SUFFIXES),
                          _NO_DIACRITICS)
    return fold(glue_abbreviations(tokens), _WORDS)


# The hour-letter clock is written only where a clock marker announces one:
# "la ora 21h30".  The markers are ro's own marker_at and marker_oclock
# surfaces.
fold_ro = with_marked_h_clock(_fold_ro, {"la", "ora", "ore"})
