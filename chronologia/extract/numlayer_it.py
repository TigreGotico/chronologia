"""Italian date words over the numtag number layer."""
from __future__ import annotations

from dataclasses import replace
from typing import List, Set, Tuple

from chronologia.extract.model import Token
from chronologia.extract.numlayer import (collapse_marked_h_clock,
                                          collapse_phrase, elision_split,
                                          glue_abbreviations, reindex)
from chronologia.extract.numlayer_romance import (Claims, DateWords,
                                                  count_words, fold,
                                                  locale_words)

_WORDS = DateWords(
    lang="it",
    fractions=locale_words("it", "clock_fraction_") | {"quarti"},
    definite=frozenset({"il", "lo", "la", "i", "gli", "le", "l"}),
    quarter_articles=frozenset({"un"}),
    articles_are_words=True,
    clock_prepositions=frozenset({"alle", "all"}),
    clock_articles=frozenset({"l"}),
    unit_nouns=frozenset({"secondi"}),
    unit_ordinals=frozenset({"secondo"}),
    counts=count_words("it", locale_words("it", "marker_since")))

#: The proclitics that elide before a vowel: "l'undici", "dell'anno".
_PROCLITICS = frozenset({"l", "un", "d", "dell", "all", "nell", "dall",
                         "sull", "quest", "quell", "c"})
#: The markers before which the hour-letter clock folds: "alle 21h30".
_CLOCK_MARKERS = frozenset({"alle", "all", "alla", "a", "ad", "ore", "ora"})
_PHRASES = [
    (["avanti", "cristo"], "ac"), (["dopo", "cristo"], "dc"),
    (["avanti", "l", "era", "volgare"], "ac"), (["era", "volgare"], "dc"),
    # the dotted abbreviations "a.e.v."/"e.v." of the areligious era formula
    # (https://it.wikipedia.org/wiki/Era_volgare) have no rows.  The tokenizer
    # shatters them on their dots and this table matches on token text alone,
    # so a row would equally match the same letters written apart: "a", "e"
    # and "v" are an ordinary preposition, the conjunction "and" and a Roman
    # numeral, and "1500 a e V" or "il 3 e V maggio" would read as a dated era
    # marker -- a sign flip on ordinary Italian.  The spelled-out
    # "(avanti l') era volgare" above carries the same meaning unambiguously.
    (["altro", "ieri"], "altroieri"), (["avanti", "ieri"], "avantieri"),
    (["dopo", "domani"], "dopodomani"),
    (["fine", "settimana"], "finesettimana"),
]
#: The di-family prepositions that introduce the date after "prima":
#: "prima di gennaio", "prima del 5 aprile".
_OFFSET_PREP = frozenset({"di", "del", "dello", "della", "dell", "dei",
                          "degli", "delle", "d"})


def split_elisions(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Italian ``pre_hook``: split an elided proclitic from its word
    ("l'undici" gives "l" and "undici"), so the number layer finds the
    number in the word."""
    return elision_split(tokens, _PROCLITICS)


def _prima(tokens: Tuple[Token, ...]) -> Claims:
    """Claim "prima" where it is the marker "before", not the ordinal.

    "prima" is the feminine ordinal "first" and the marker "before".  It is
    the marker before a di-family preposition ("prima di gennaio"), before a
    written year ("prima 2030"), and after a count and its unit ("tre giorni
    prima del 5 aprile").  Everywhere else it is the ordinal: "la prima
    settimana".
    """
    claimed = set()
    for i, t in enumerate(tokens):
        if t.text != "prima" or t.mention is None:
            continue
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        prev = tokens[i - 1] if i > 0 else None
        prev2 = tokens[i - 2] if i > 1 else None
        if ((nxt is not None and nxt.text in _OFFSET_PREP)
                or (nxt is not None and nxt.is_number and nxt.raw is not None
                    and len(nxt.raw) == 4 and nxt.raw.isdigit())
                or (prev is not None and prev.mention is None
                    and not prev.is_number and prev2 is not None
                    and (prev2.is_number or prev2.mention is not None))):
            claimed.add(i)
    return claimed, set(), {}


def _three_quarters(tokens: Tuple[Token, ...]) -> Set[int]:
    """The indices of "tre" in the clock construction "e tre quarti".

    "tre quarti" after the hour with "e" is three quarters of an hour past
    the hour: "le nove e tre quarti" is 21:45, as "le nove e un quarto" is
    21:15.  Source: GDLI, s.v. "quarto": "E un quarto; e tre quarti: nelle
    indicazioni dell'ora, quindici o quarantacinque minuti oltre le ore
    intere"; Crusca consulenza 24272, quoting Zingarelli 2022 s.v. quarto:
    "sono le nove e tre quarti, o le dieci meno un quarto".

    Left to the number layer "tre" folds to the count 3 and the clock reads
    21:03 with "quarti" left over.  Kept as a word, it joins "quarti" into
    the multi-word fraction surface of clock_fraction_45.voc, the way
    Portuguese "três quartos" does.  Without the "e" ("tre quarti di
    un'ora", "tra tre quarti d'ora") the fraction counts a duration and
    stays a number, and so it does between two units: "un giorno e tre quarti
    d'ora".
    """
    claimed = set()
    for i, t in enumerate(tokens):
        if t.text != "tre" or t.is_number or t.mention is None:
            continue
        nxt = tokens[i + 1].text if i + 1 < len(tokens) else None
        prev = tokens[i - 1].text if i > 0 else None
        if (nxt == "quarti" and prev == "e"
                and not (i > 1 and tokens[i - 2].text in _WORDS.counts.units
                         and _names_unit(tokens, i + 2))):
            claimed.add(i)
    return claimed


def _names_unit(tokens: Tuple[Token, ...], i: int) -> bool:
    """True where "di" and a unit stand at ``i``: "tre quarti d'ora"."""
    return (i + 1 < len(tokens) and tokens[i].text in _OFFSET_PREP
            and tokens[i + 1].text in _WORDS.counts.units)


def _join_three_quarters(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """"e tre quarti" and "e 3 quarti" for the grammar.

    Behind the hour as a unit it is one quantity, 0.75 of that unit: "un'ora e
    tre quarti".  Before "di" with an article it is a share of a noun: "dopo
    un'ora e tre quarti dei posti".  A clock keeps the two words, and the digit
    becomes the word: "alle 9 e 3 quarti".  With a unit behind it the number
    counts the quarters of that unit and stays: "due ore e 3 quarti d'ora".
    """
    out: List[Token] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if (t.text in ("tre", "3") and i and tokens[i - 1].text == "e"
                and not tokens[i - 1].break_before
                and i + 1 < len(tokens) and tokens[i + 1].text == "quarti"
                and not tokens[i + 1].break_before
                and not _names_unit(tokens, i + 2)):
            share = (i + 2 < len(tokens)
                     and tokens[i + 2].text in _OFFSET_PREP - {"di", "d"})
            if i > 1 and tokens[i - 2].text in ("ora", "ore") and not share:
                out += collapse_phrase(tokens[i:i + 2], [t.text, "quarti"],
                                       "tre-quarti")
                i += 2
                continue
            t = replace(t, text="tre")
        out.append(t)
        i += 1
    return reindex(out)


def _claims(tokens: Tuple[Token, ...]) -> Claims:
    """The Italian homograph positions: "prima" as the marker "before", and
    the "tre" of the clock's "e tre quarti"."""
    claimed, kept, scales = _prima(tokens)
    claimed |= _three_quarters(tokens)
    return claimed, kept, scales


def fold_it(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Italian number fold."""
    tokens = split_elisions(collapse_marked_h_clock(tokens, _CLOCK_MARKERS))
    for words, surface in _PHRASES:
        tokens = collapse_phrase(tokens, words, surface)
    tokens = _join_three_quarters(glue_abbreviations(tokens))
    return fold(tokens, _WORDS, _claims)
