"""Text -> tuple[Token] with per-language mode flags.

Two invented-word-friendly modes matter for the synthetic locale and the
first migration wave:

* ``split_contractions`` -- an apostrophe acts as a token separator
  (``d'aujourd'hui`` -> ``d aujourd hui``) rather than an in-word letter.
* ``ordinal_dot`` -- a digit run followed by a dot (``5.``) is one numeric
  token, the trailing dot stripped (German-style ordinals).

Numbers are detected as digit runs (optionally decimal); spelled-number
normalisation is a separate binding applied by the normaliser, so the
tokenizer stays language-neutral.  ISO date literals (``2017-06-30``) are
kept as a single token for the ``iso_date`` pre-pass.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from chronologia.extract.model import Token, TokenizerModes

# A character that looks like an ASCII one, by that ASCII one.  Each entry is
# one codepoint for one codepoint, so an offset into the folded text is an offset
# into the original text, from which the remainder is cut.  NFKC keeps no length
# (½ -> "1⁄2") and recomposes the combining marks of month names.  Arabic-Indic
# digits need no entry: the number pattern reads them.
_UNICODE_FOLD = {
    # curly single quotes / apostrophe / prime -> straight apostrophe
    "\u2018": "'", "\u2019": "'", "\u02bc": "'", "\u2032": "'",
    # curly / low double quotes -> straight quote
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
    # fullwidth digits U+FF10..FF19 -> ASCII 0..9
    **{chr(0xFF10 + d): str(d) for d in range(10)},
    # fullwidth punctuation used to glue date/clock components -> ASCII
    "\uff1a": ":", "\uff0c": ",", "\uff0e": ".", "\uff0f": "/",
    "\uff0d": "-", "\uff01": "!", "\uff1b": ";",
    # no-break, narrow-no-break, figure, thin spaces, ideographic space
    # -> ordinary space
    "\u00a0": " ", "\u202f": " ", "\u2007": " ", "\u2009": " ",
    "\u3000": " ",
    # Turkish capital dotted I: its lower() is two codepoints
    "\u0130": "i",
}
_UNICODE_TABLE = str.maketrans(_UNICODE_FOLD)
# Marks inside a word that a writer can leave out: the zero-width joiners
# (Persian "پنج‌شنبه" and "پنجشنبه", Thursday) and the Arabic vowel marks
# ("الثَّالِثة" and "الثالثة").  ``text`` drops them and ``raw`` keeps them, so
# both spellings match.  The loader reads its vocabulary through this class too.
_INTRAWORD_ZW = dict.fromkeys((0x200C, 0x200D, *range(0x064B, 0x0653), 0x0670))
# Bengali ড়, ঢ়, য় have a one-codepoint form and a base-plus-nukta form, which
# is the NFC one.
_INTRAWORD_ZW.update({0x09DC: "\u09a1\u09bc", 0x09DD: "\u09a2\u09bc",
                      0x09DF: "\u09af\u09bc"})
# the º / ª behind a digit, with the dot of the RAE: "1º de abril", "1.º"
_ORDINAL_IND = re.compile(r"(\d)(\.?[ºª])")


def normalise_unicode(text: str) -> str:
    """``text`` with the typographic fold, of the same length: an ordinal
    indicator becomes spaces."""
    text = text.translate(_UNICODE_TABLE)
    return _ORDINAL_IND.sub(lambda m: m.group(1) + " " * len(m.group(2)), text)


# The literals that one token holds whole.  Each ends in a guard such as
# ``(?!\d)``, so that it takes all of a run of digits or nothing: without it
# "1914-1918" holds the year and month "1914-19", and "2026-071" is July 2026.
#
# A date with its year first, in every locale: "2017-06-30", "2024/3/6", the
# Hungarian "2020.06.15" (AkH. 297), and the year and month "2024-03".
_ISO = (r"\d{4}-\d{2}-\d{2}(?!\d)|\d{4}/\d{1,2}/\d{1,2}(?!\d)"
        r"|\d{4}\.\d{1,2}\.\d{1,2}(?!\d)(?!\.\d)"
        r"|\d{4}-\d{2}(?!\d)(?!-\d)")
# The week of ISO 8601 §4.4.4.2, with or without its day: "2026-W05-3".  The
# standard pads the week, and "2026-W1" is common.
_ISOWEEK = r"\d{4}-[wW]\d{1,2}(?:-\d)?(?!\d)"
# "12/11/2024", "5-6-24": the resolver knows which part is the day.  With no year
# it is a fraction or a score.
_NUMDATE = r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?!\d)"
# "15.06.2020", "15. 6. 2020": the civil form of German (DIN 5008), Russian (GOST
# R 6.30-2003), Czech and Slovak (CSN 01 6910), Finnish (SFS 4175) and others.
# The mode ``dotted_date`` turns it on: English reads "06.15.2020" as numbers.
# The guards refuse "15.06.20201", "1.2.3.4" and the tail of "1.15.06.2020", and
# let "1. 15.06.2020" through, which is an item of a list.
_DOTDATE = r"(?<!\d\.)\d{1,2}\. ?\d{1,2}\. ?\d{2,4}(?!\d)(?!\.\d)"
# what the ``NUMDATE`` slot takes
_NUMDATE_ANY = f"(?:{_NUMDATE})|(?:{_DOTDATE})"
# "1/2", "3/4", "5/7": one number, which a unit can follow.  "12/11/20244" is no
# date and holds no fraction.
_SLASHFRAC = r"\d{1,2}/\d{1,2}(?!\d)(?!/\d)"
# "½", "¾" alone: ``\w`` matches them, so "1½h" would hold the word "½h"
VULGAR_FRACTION = "[\u00bc-\u00be\u2150-\u215e]"
_CLOCK = r"\d{1,2}:\d{2}(?::\d{2})?(?!\d)"
# "9.15", "15.30": the Finnish clock (Kielikello: "kellonajan tunnit ja minuutit
# erotetaan toisistaan pisteellä").  The modes ``dotted_clock`` and
# ``dotted_clock_cued`` turn it on, because elsewhere it is a decimal.  "1.000",
# "15.70" and the date with no year "15.06." are no clock.
_DOTCLOCK = r"(?<!\d)(?<!\d\.)(?:[01]?\d|2[0-3])\.[0-5]\d(?!\d)(?!\.)"
# "utc+2", "gmt-5", "utc"; ``zone_cities.json`` has the cities
_ZONE = r"(?:utc|gmt)(?:[+-]\d{1,2}(?::?\d{2})?)?"
# "-0500", "+05:30", from 00:00 to 14:59: "-1918" is no offset, and neither is
# the end of "1400-1000"
_NUMOFFSET = r"(?<!\d)[+-](?:0\d|1[0-4]):?[0-5]\d(?!\d)"

_IS_FRACTION = re.compile(_SLASHFRAC).fullmatch
_IS_DOT_CLOCK = re.compile(_DOTCLOCK).fullmatch
_IS_LITERAL = re.compile(
    "|".join((_ISOWEEK, _ISO, _NUMDATE_ANY, _CLOCK))).fullmatch

# The letters of a word.  ``\w`` has no combining mark, so the marks of each
# script (Unicode 16.0) stand here.  Its digits and its currency signs do not.
_LETTER = (r"(?:[^\W\d]"
           # Devanagari
           r"|[\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963]"
           # Thai
           r"|[\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]"
           # Tamil
           r"|[\u0b82\u0bbe-\u0bcd\u0bd7]"
           # Bengali
           r"|[\u0981-\u0983\u09bc\u09be-\u09c4\u09c7\u09c8\u09cb-\u09cd"
           r"\u09d7\u09e2\u09e3]"
           # Arabic
           r"|[\u064b-\u0652\u0670])")
# What joins two runs of letters: the zero-width joiners and the marks of a
# Hebrew number (geresh and gershayim, "תשפ״ה").  A geresh can also end a word of
# one letter: "א׳" is 1.
_JOINERS = "\u200c\u200d\u05f3\u05f4"
_HEBREW_MARK = "[\u05f3\u05f4]?"

#: the characters that glue the components of a written date together.
_DATE_SEPS = "./-"


def _adjacent_group(text: str, sep: int, step: int) -> int:
    """How many digits stand on the far side of the separator at ``sep``."""
    if not 0 <= sep < len(text) or text[sep] not in _DATE_SEPS:
        return 0
    i, n = sep + step, 0
    while 0 <= i < len(text) and text[i].isdigit():
        n += 1
        i += step
    return n


def _year_inside_a_broken_date(text: str, start: int, end: int,
                               digits: str) -> bool:
    """Whether a number of four digits or more is a part of a date that no
    literal took: "31.02.2020", "15.06.20201", "15.06.2020" in French.  The year
    alone is a wrong reading of it.  Two numbers of four digits are a range of
    years: "1914-1918"."""
    if len(digits) < 4 or not digits.isdigit():
        return False
    left = _adjacent_group(text, start - 1, -1)
    right = _adjacent_group(text, end, 1)
    return bool((left and left != 4) or (right and right != 4))


#: punctuation the tokenizer treats as word-internal, so it never ends a clause
_WORD_INTERNAL_PUNCT = frozenset("'-\u2019\u2010\u2011")


def _is_clause_break(char: str) -> bool:
    """Whether ``char`` is punctuation that ends a clause between two tokens
    (ASCII, Arabic, Greek and typographic marks alike)."""
    return (unicodedata.category(char).startswith("P")
            and char not in _WORD_INTERNAL_PUNCT)


def _currency_follows(text: str, pos: int) -> bool:
    """Whether a currency symbol is the next character of ``text`` after
    ``pos``, spaces apart."""
    rest = text[pos:pos + 3].lstrip()
    return bool(rest) and unicodedata.category(rest[0]) == "Sc"


def _gap_breaks_clause(gap: str) -> bool:
    """Whether the text between two tokens ends a clause.  A hyphen that
    touches both words joins them ("segunda-feira"); a spaced or doubled
    one ("segunda - aula", "terça -- aula") is a dash."""
    return (any(_is_clause_break(c) for c in gap)
            or ("-" in gap and gap != "-"))

#: punctuation that ends a sentence between two tokens
#: (U+0964 and U+0965 are the danda and double danda of the Indic scripts)
_SENTENCE_END = frozenset(".!?;\u2026\u037e\u061f\u06d4\u0964\u0965\u3002\uff01\uff1f\uff1b")


# signs that make the number before them a share, a measure or a part of a
# list; a currency sign has its own flag
_SYMBOLS = frozenset("%‰°/*-–")


def _word_pattern(modes: TokenizerModes) -> str:
    """An apostrophe joins two runs of letters, or separates them when the
    contractions split ("d'aujourd'hui")."""
    joiners = _JOINERS if modes.split_contractions else "'\u2019" + _JOINERS
    return f"{_LETTER}+(?:[{joiners}]{_LETTER}+)*{_HEBREW_MARK}"


def _number_pattern(decimal: str, grouping: str) -> str:
    """Digits with a decimal part, or groups of three digits: "1,000.5".  The
    guard binds both forms, so that "5,2025" holds no "5,202"."""
    decimal, grouping = re.escape(decimal), re.escape(grouping)
    return (rf"(?:\d{{1,3}}(?:{grouping}\d{{3}})+(?:{decimal}\d+)?"
            rf"|\d+(?:{decimal}\d+)?)(?!\d)")


class Tokenizer:
    """Configured once from a language's :class:`TokenizerModes`."""

    def __init__(self, modes: TokenizerModes):
        self.modes = modes
        self._decimal, self._grouping = (
            (",", ".") if modes.decimal_comma else (".", ","))
        # the Arabic decimal and thousands separators
        self._native_separators = str.maketrans(
            {"\u066b": self._decimal, "\u066c": self._grouping})
        # The first pattern that matches wins, so a literal stands before the
        # ones that match a part of it.
        parts = [_ISOWEEK, _ISO, _NUMDATE, _SLASHFRAC]
        if modes.dotted_date:
            parts.append(_DOTDATE)
        parts += [_CLOCK, _ZONE, _NUMOFFSET]
        if modes.dotted_clock or modes.dotted_clock_cued:
            parts.append(_DOTCLOCK)
        if modes.ordinal_dot:
            digits = (rf"\d{{1,{modes.ordinal_dot_max_digits}}}"
                      if modes.ordinal_dot_max_digits else r"\d+")
            parts.append(digits + r"\.(?!\d)")
        parts += [_number_pattern(self._decimal, self._grouping),
                  VULGAR_FRACTION, _word_pattern(modes)]
        self._re = re.compile("|".join(parts))

    def tokenize(self, text: str) -> Tuple[Token, ...]:
        low = normalise_unicode(text).lower().translate(self._native_separators)
        found: List[Dict[str, Any]] = []   # the fields of each token
        glued = False
        for m in self._re.finditer(low):
            raw, start, end = m.group(), m.start(), m.end()
            token = dict(text=raw, raw=raw, char_start=start, char_end=end)
            if not raw[0].isdecimal():
                token.update(text=raw.translate(_INTRAWORD_ZW),
                             cap=text[start] != low[start])
            elif (literal := self._read_literal(raw)) is not None:
                # a date or "9:15" in full-width digits has a capital (#2654)
                token.update(cap=text[start] != low[start])
                token.update(literal)
            else:
                # "2,5 hours" in English, "march5,2025": a grouping mark with no
                # group of three digits joins two numbers, and neither reads
                behind = glued
                glued = (low[end:end + 1] == self._grouping
                         and low[end + 1:end + 2].isdigit())
                if not (behind or glued):
                    after_number = bool(found) and "value" in found[-1]
                    token.update(self._read_number(text, low, raw, start, end,
                                                   after_number))
            found.append(token)
        return _with_neighbours(found, text, low)

    def _read_literal(self, raw: str) -> Optional[Dict[str, Any]]:
        """What a fraction, a date or a clock that is written whole adds to its
        token, or ``None`` for another word."""
        if _IS_FRACTION(raw):
            count, parts = map(int, raw.split("/"))
            if parts:
                return dict(cap=False, is_number=True, value=count / parts)
            return {}
        if _IS_DOT_CLOCK(raw):
            if self.modes.dotted_clock_cued:
                return dict(cap=False)
            if self.modes.dotted_clock:
                # the ``CLOCK`` slot reads the colon
                return dict(cap=False, text=raw.replace(".", ":"))
        return {} if _IS_LITERAL(raw) else None

    def _read_number(self, text: str, low: str, raw: str, start: int, end: int,
                     after_number: bool) -> Dict[str, Any]:
        """What a run of digits adds to its token: a value only when the run is a
        number of its own."""
        digits = raw.rstrip(".").replace(self._grouping, "").replace(
            self._decimal, ".")
        # no year, day or count has more digits, and int() refuses 4300
        if (len(digits.replace(".", "")) > 18
                or _year_inside_a_broken_date(low, start, end, digits)):
            return {}
        # "in -3 days" is no three days.  "1914 -1918" is a range, and "- 3
        # days" an item of a list.
        if (start >= 2 and low[start - 1] == "-" and low[start - 2].isspace()
                and not after_number):
            signed = text[start - 1:end]
            return dict(text=signed, raw=signed, char_start=start - 1)
        return dict(
            text=raw.rstrip("."), is_number=True,
            value=float(digits) if "." in digits else int(digits),
            # "1ª semana" is an ordinal as "1. Woche" is
            ordinal=(raw.endswith(".")
                     or _ORDINAL_IND.match(text, end - 1) is not None),
            apostrophe=start > 0 and low[start - 1] == "'")


def _with_neighbours(found: List[Dict[str, Any]], text: str,
                     low: str) -> Tuple[Token, ...]:
    """The tokens, each with what stands between it and the next ones."""
    # capitals prove a code only beside lower-case words, or when the code
    # is the one cased word of the text ("18:00 EST", "18時 JST")
    mixed_case = (any(c.islower() for c in text)
                  or sum(t["raw"] != t["raw"].upper() for t in found) == 1)
    starts = [t["char_start"] for t in found[1:]] + [len(low)]
    tokens: List[Token] = []
    gap, gap_breaks = low[:found[0]["char_start"]] if found else "", False
    for index, (fields, next_start) in enumerate(zip(found, starts)):
        before = tokens[-1] if tokens else None
        end = fields["char_end"]
        behind = low[end:next_start]
        breaks_behind = _gap_breaks_clause(behind)
        rest = low[end:].lstrip(" ")[:1]
        tokens.append(Token(
            **fields, index=index,
            prev_cap=before is not None and before.cap,
            break_before=gap_breaks,
            ends_clause=index + 1 == len(found) or breaks_behind,
            sentence_break_before=before is not None and (
                not _SENTENCE_END.isdisjoint(gap)
                or before.is_number and before.raw.endswith(".")),
            colon_before=before is not None and ":" in gap,
            exclaim_before="\u00a1" in gap,
            one_space_before=(
                before is not None
                and text[before.char_end:fields["char_start"]] == " "),
            trailing_dot=low[end:end + 1] == ".",
            trailing_hyphen=low[end:end + 1] == "-",
            trailing_currency=_currency_follows(low, end),
            trailing_symbol=rest in _SYMBOLS,
            trailing_percent=low[end:end + 3].lstrip().startswith("%"),
            upper=(mixed_case
                   and text[fields["char_start"]:end].isupper())))
        gap, gap_breaks = behind, breaks_behind
    return tuple(tokens)
