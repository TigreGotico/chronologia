"""The shared pre-match token pipeline: text -> the exact tokens the matcher sees.

Both the public :func:`~chronologia.extract.extract_timespan` path and the
:func:`~chronologia.extract.explain` debug window run this identical sequence
so a trace never misrepresents a real parse:

1. tokenize (language tokenizer modes);
2. normalise (temporal-lemma / suffix-strip morphology);
3. the language ``hook`` (the spelled-number fold, read through numtag), so a
   written-out number ("the fifth of june") binds the same slot a digit would;
4. multiword-vocab merge -- period surfaces the tokenizer split ("bronze age")
   folded back into one token so a single slot can bind them.

Factored here (rather than duplicated in the engine facade and the explain
window) precisely because a divergence between the two is the bug this module
exists to prevent.
"""
from __future__ import annotations

import re
import unicodedata
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from fractions import Fraction
from itertools import pairwise, takewhile
from typing import List, Optional, Tuple

from numtag import Kind

from chronologia.dayparts import lookup as daypart_lookup
from chronologia.extract.matcher import _bind, mark_clock_joins
from chronologia.extract.model import LangSpec, Token
from chronologia.extract.normaliser import TemporalNormaliser
from chronologia.extract.numfold_engine import reindex
from chronologia.extract.numfold_roman import fold_roman_numerals
from chronologia.extract.numlayer import (LENGTH_LEADS, attach,
                                          follows_clock_word, locale_words)
from chronologia.extract.tokenizer import (VULGAR_FRACTION, _SENTENCE_END,
                                             _gap_breaks_clause, Tokenizer)

_WS = re.compile(r"\s+")


def require_text(text, caller: str) -> str:
    """The input contract of every public extractor, checked once at the edge.

    An extractor reads text, so anything that is not a ``str`` -- ``None``,
    a number, a ``bytes`` blob -- is a mistake in the calling program, and
    the library says so with a :class:`TypeError` that names the contract
    instead of letting an internal ``AttributeError`` leak out several
    frames later.  Text the library simply cannot read, the empty string
    included, is an ordinary answer of "nothing here" and returns the
    extractor's empty result.

    Checking here, at the one place text enters the pipeline, is what keeps
    the internals free of type tests.
    """
    if not isinstance(text, str):
        raise TypeError(
            f"{caller}() reads text: expected str, got "
            f"{type(text).__name__}; unreadable text returns the empty "
            f"result rather than raising")
    return text


def render_remainder(text: str, tokens) -> str:
    """The leftover text of the *unconsumed* ``tokens``, read from ``text``.

    The single source of a remainder string.  ``tokens`` are the tokens no
    construction claimed, in stream order, each still carrying its character
    extent into the original ``text``.  Every maximal run of index-consecutive
    unconsumed tokens is sliced straight out of ``text`` -- so punctuation and
    spacing *inside* a run survive verbatim, where the older ``" ".join(raw)``
    silently dropped them -- then the runs are joined by a single space and inner
    whitespace is collapsed.  A token with no recorded extent (a fully
    engine-synthesised one) falls back to its ``raw`` surface.
    """
    if not tokens:
        return ""
    runs: List[List[Token]] = []
    for t in tokens:
        if runs and t.index == runs[-1][-1].index + 1:
            runs[-1].append(t)
        else:
            runs.append([t])
    parts = []
    for run in runs:
        s, e = run[0].char_start, run[-1].char_end
        if s is None or e is None:
            parts.append(" ".join(x.raw for x in run))
        else:
            parts.append(text[s:e])
    return _WS.sub(" ", " ".join(parts)).strip()


def consumed_extent(tokens, consumed=None) -> Optional[Tuple[int, int]]:
    """The half-open ``[start, end)`` offsets into the original text from the
    first to the last character of the ``tokens`` whose index is in
    ``consumed`` (every token when ``consumed`` is ``None``).  Tokens without a
    recorded extent are skipped; ``None`` when none has one."""
    lo = hi = None
    for t in tokens:
        if t.char_start is None or t.char_end is None or (
                consumed is not None and t.index not in consumed):
            continue
        if lo is None or t.char_start < lo:
            lo = t.char_start
        if hi is None or t.char_end > hi:
            hi = t.char_end
    return None if lo is None else (lo, hi)


def consumed_pieces(tokens, consumed=None) -> Tuple[Tuple[int, int], ...]:
    """The ``[start, end)`` offsets of each of the ``tokens`` whose index is in
    ``consumed`` (every token when ``consumed`` is ``None``): the exact words a
    reading claims, where :func:`consumed_extent` gives only their outer
    extent.  Tokens without a recorded extent are skipped."""
    return tuple((t.char_start, t.char_end) for t in tokens
                 if t.char_start is not None and t.char_end is not None
                 and (consumed is None or t.index in consumed))


def join_extents(*extents: Optional[Tuple[int, int]]
                 ) -> Optional[Tuple[int, int]]:
    """The smallest extent that holds every extent given; ``None`` is skipped."""
    found = [e for e in extents if e is not None]
    if not found:
        return None
    return min(e[0] for e in found), max(e[1] for e in found)


def multiword_surfaces(spec: LangSpec) -> Tuple[str, ...]:
    """Every multiword vocabulary surface the tokenizer split on whitespace,
    longest first so "late bronze age" wins over "bronze age".

    A period ("bronze age"), a named day ("day after tomorrow" / Arabic
    "بعد غد"), a weekday (Hebrew "יום ראשון"), a clock landmark
    ("gece yarısı" / "منتصف الليل"), a meridiem ("öğleden sonra"), a
    season, a decade phrase (Hebrew "שנות השמונים"), a calendar month
    (Levantine "تشرين الأول") or a weekend ("hafta sonu", "آخر هفته",
    "סוף שבוע" / "نهاية الأسبوع") can all be written as several words; the
    tokenizer breaks them apart and this pass glues each back into the single
    token its slot binds.  Numbers never participate, so a merged surface is
    always a lexical token.

    Multiword *connectors* ("vor christus", "قبل الميلاد", "que vén") are
    excluded on purpose -- the matcher binds those natively via
    ``_connector_span``, so pre-merging them here would double-handle the
    surface.  The one exception is ``marker_refused_day.voc``: a phrase that
    holds a day word and names no day (Kabyle "seld uzekka").  Merged, it
    fills no slot, so no reader takes the day word out of it."""
    seen = {s for s in spec.connectors.get("refused_day", ()) if " " in s}
    for table in (spec.periods, spec.named_days, spec.clock_landmarks,
                  spec.meridiems, spec.seasons, spec.units, spec.months,
                  spec.weekdays, spec.rel_markers, spec.directions,
                  spec.scope_units, spec.clock_fractions, spec.clock_dirs,
                  spec.decade_words, spec.weekend_words, spec.holidays,
                  spec.regnal_names, spec.archon_names, spec.dayparts,
                  spec.jurisdictions, spec.zone_cities):
        seen.update(s for s in table if " " in s)
    for cal in spec.calendar_months.values():
        seen.update(s for s in cal if " " in s)
    return tuple(sorted(seen, key=lambda s: len(s.split()), reverse=True))


def _num_unit_preamble(tokens: Tuple[Token, ...], i: int, spec: LangSpec) -> bool:
    """True when a folded ``NUM UNIT`` pre-amble sits immediately before
    index ``i`` ("**deux jours** " before "apres demain"). By the time
    :func:`merge_multiword` runs, the number fold has already turned a
    spelled numeral into a digit token, so a plain ``Token.is_number`` check
    suffices (unlike the earlier, still-spelled-number stage guarded in
    ``numlayer.collapse_phrase``)."""
    if i < 2:
        return False
    unit_tok, num_tok = tokens[i - 1], tokens[i - 2]
    return unit_tok.text in spec.units and num_tok.is_number


#: Hours that a night word can name; ruling 40 leaves 6, 7 and 8 open.
_NIGHT_HOURS = {0, 1, 2, 3, 4, 5, 9, 10, 11, 12, 21, 22, 23, 24}
_CLOCK_HOUR = re.compile(r"(\d{1,2}):\d\d")


def _hour_said(token: Token):
    """The hour of a number from 0 to 24 or of a clock ("6:30"), else ``None``."""
    clock = _CLOCK_HOUR.fullmatch(token.text)
    if clock:
        return int(clock[1])
    return token.value if token.is_number and 0 <= token.value <= 24 else None


def _is_second_number(tokens: Tuple[Token, ...], second: int,
                      spec: LangSpec) -> bool:
    """Whether one word joins an hour to the number at ``second`` (cs "v 9 a
    11", "v 10 nebo v 11", bg "в 10 без 5"), other than the word of a range, a
    unit or a month."""
    words = spec.connectors
    at = words.get("at", ())
    joint = second - 1
    if joint > 0 and tokens[joint].text in at:
        joint -= 1
    if joint < 1 or _hour_said(tokens[joint - 1]) is None:
        return False
    before = tokens[joint - 2].text if joint > 1 else ""
    if joint < second - 1 and before not in at:
        return False
    word = tokens[joint].text
    return not (tokens[joint].is_number or word in at
                or word in words.get("to", ()) or word in spec.units
                or word in spec.months or word in words.get("oclock", ())
                or before in words.get("between", ()))


def _has_other_clock(tokens: Tuple[Token, ...], hour: int,
                     spec: LangSpec) -> bool:
    """Whether the text has another "at" and an hour, or an "and" and an hour
    directly behind the clock at ``hour``."""
    words = spec.connectors
    return any(i != hour and _hour_said(token) is not None
               and (before.text in words.get("at", ())
                    or i == hour + 2 and before.text in words.get("and", ()))
               for i, (before, token) in enumerate(zip(tokens, tokens[1:]), 1))


def _beside_clock(tokens: Tuple[Token, ...], start: int, end: int,
                  spec: LangSpec) -> bool:
    """Whether the night phrase ``tokens[start:end]`` stands directly behind a
    clock (cs "ve 2 hodiny v noci") or before "at" and a clock ("v noci ve 2").
    Elsewhere its words stay unread.

    A count is no clock (cs "za 2 hodiny v noci", "jednou v noci",
    bg "преди 2 часа през нощта"), a phrase
    that opens the next clause belongs to it (cs "přijď ve 2, v noci nespím"),
    a phrase before one of two clocks sets neither
    (cs "v noci ve 2 a v 6 ráno"), two numbers are two clocks or a clock with minutes (cs "v 9 a 11 v noci",
    bg "в 10 без 5 през нощта"), and a number behind a month or an ordinal
    behind a weekday is a date (sk "v piatok piateho v noci")."""
    if tokens[start].char_start is None:  # lent by the other end of a range
        return True
    words = spec.connectors
    hours = _NIGHT_HOURS
    phrase = " ".join(t.text for t in tokens[start:end])
    if spec.dayparts.get(phrase, "").startswith("evening"):
        hours = hours - {4, 5}  # open in ruling 40 (el "το βράδυ")
    first = end
    while first < len(tokens) and tokens[first].text in words.get("at", ()):
        first += 1
    if end < first < len(tokens) and not tokens[end].break_before \
            and _hour_said(tokens[first]) is not None:
        return (_hour_said(tokens[first]) in hours
                and not _has_other_clock(tokens, first, spec))
    hour = start - 1
    if hour > 0 and tokens[hour].text in words.get("oclock", ()):
        hour -= 1
        counted = (hour and tokens[hour - 1].text in spec.directions
                   and tokens[hour - 1].text not in words.get("at", ()))
    else:
        counted = hour >= 0 and tokens[hour].spelled in words.get("once", ())
        if (hour > 1 and tokens[hour - 1].text in words.get("and", ())
                and tokens[hour].text in spec.clock_fractions):
            hour -= 2  # bg "десет и половина през нощта"
    return (hour >= 0 and not counted
            and not _is_second_number(tokens, hour, spec)
            and not (hour and (tokens[hour - 1].text in spec.months
                               or tokens[hour].ordinal
                               and tokens[hour - 1].text in spec.weekdays))
            and _hour_said(tokens[hour]) in hours
            and not opens_clause(tokens, start, end))


def opens_clause(tokens: Tuple[Token, ...], start: int, end: int) -> bool:
    """Whether ``tokens[start:end]`` follow a comma or a stop, with more words
    of their clause after them."""
    return (tokens[start].break_before and end < len(tokens)
            and not tokens[end].break_before)


def opens_after_night(clock, match, tokens: Tuple[Token, ...],
                      spec: LangSpec) -> bool:
    """Whether ``match`` is in the clause after a ``clock`` with a night phrase
    (cs "v 11 v noci, zítra jedeme")."""
    end = clock.span[1]
    return (clock.construction == "clock_time" and "MERIDIEM" in clock.slots
            and clock.slots["MERIDIEM"].text
            in spec.connectors.get("night_phrase", ())
            and end <= match.span[0]
            and opens_clause(tokens, end, match.span[1]))


def _leads_one_oclock(tokens: Tuple[Token, ...], i: int,
                      spec: LangSpec) -> bool:
    """Whether ru "час дня" at ``i`` is 13:00: it opens a clause or stands
    behind "в", "на", a day or "без пяти".  Behind any other word "час" is a
    unit or has its own number: "в любой час дня", "в 3 час. дня".  A zone in
    words is not read: "в час дня по нью-йоркскому времени"."""
    words = spec.connectors
    after = tokens[i + 2:i + 6]
    if (after and not after[0].break_before
            and after[0].text in words.get("to", frozenset()) & spec.zone_words
            and any(t.text in spec.zone_words - words["to"]
                    for t in after[1:])):
        return False
    if (tokens[i + 1].text in spec.am_night_meridiems
            and not (i and tokens[i - 1].is_number)
            and any(t.text in spec.dayparts
                    and daypart_lookup(spec.dayparts[t.text]).start.hour >= 12
                    for t in tokens)):
        # the evening of "сегодня вечером в час ночи" would make it 13:00
        return False
    if i == 0 or tokens[i].break_before:
        return True
    i -= 1 + (tokens[i - 1].text in words.get("minut", ()))
    if tokens[i].is_number:
        # "без двадцати пяти", but "без пяти один час дня" has its hour
        i -= i > 0 and tokens[i - 1].is_number and tokens[i - 1].value >= 20
        return i > 0 and tokens[i - 1].text in spec.clock_dirs
    return any(tokens[i].text in lead for lead in (
        words.get("at", ()), words.get("na", ()), spec.clock_fractions,
        spec.named_days, spec.weekdays))


def merge_multiword(tokens: Tuple[Token, ...],
                    surfaces: Tuple[str, ...],
                    spec: "LangSpec | None" = None) -> Tuple[Token, ...]:
    """Fold runs matching a multiword surface back into one token.

    A named-day surface whose FIRST word is itself a directional
    "after"/"before" connector ("apres demain", "avant hier") is held back
    from merging when a ``[NUM] UNIT`` pre-amble immediately precedes it
    ("deux jours apres demain"): in that shape the leading word is the
    MARKER of a genuine numeral-scaled offset ("N days after/before <day>"
    = <day>+-N), not the fixed +-2-day idiom a bare, unpre-ambled "apres
    demain"/"avant hier" names. Every other multiword surface (a
    period, a fused month, a weekend phrase, ...) has no such competing
    numeral-offset reading and merges unconditionally, exactly as before;
    passing no ``spec`` (as pre-existing callers outside this module might)
    also degrades to the old unconditional behaviour.

    A spaced compound does not merge across punctuation: "پس، فردا" is "so,
    tomorrow"."""
    if not surfaces:
        return tokens
    dir_markers = (frozenset(spec.connectors.get("after", ()))
                   | frozenset(spec.connectors.get("before", ())))\
        if spec is not None else frozenset()
    named_days = spec.named_days if spec is not None else {}
    compounds = spec.spaced_compounds if spec is not None else frozenset()
    night_phrases = (spec.connectors.get("night_phrase", frozenset())
                     if spec is not None else frozenset())
    phrases = [(s.split(), s) for s in surfaces]
    out: List[Token] = []
    i = 0
    while i < len(tokens):
        for words, surface in phrases:
            n = len(words)
            if (words[0] in dir_markers and surface in named_days
                    and spec is not None
                    and _num_unit_preamble(tokens, i, spec)):
                continue
            if [t.text for t in tokens[i:i + n]] == words:
                run = tokens[i:i + n]
                if surface in compounds and any(t.break_before
                                                for t in run[1:]):
                    continue
                # pl "nad ranem" names one half of the day beside any number
                if surface in night_phrases and (
                        not _beside_clock(tokens, i, i + n, spec)
                        if surface in spec.night_meridiems
                        else opens_clause(tokens, i, i + n)):
                    continue
                if (spec is not None and surface in spec.clock_landmarks
                        and words[0] in spec.connectors.get("oclock", ())
                        and not _leads_one_oclock(tokens, i, spec)):
                    continue
                if spec is not None and surface in spec.relative_phrases and (
                        opens_clause(tokens, i, i + n)
                        and not tokens[i].sentence_break_before
                        or i + n < len(tokens)
                        and not tokens[i + n].break_before
                        and (tokens[i + n].text in spec.dayparts
                             or tokens[i + n].text in spec.clock_landmarks)):
                    continue
                raw = " ".join(t.raw for t in run)
                # the merged token spans the whole surface run: its extent runs
                # from the first constituent's start to the last's end.
                out.append(Token(text=surface, raw=raw, index=len(out),
                                 char_start=run[0].char_start,
                                 char_end=run[-1].char_end, cap=run[0].cap,
                                 prev_cap=run[0].prev_cap,
                                 break_before=run[0].break_before,
                                 sentence_break_before=(
                                     run[0].sentence_break_before)))
                i += n
                break
        else:
            out.append(replace(tokens[i], index=len(out)))
            i += 1
    return tuple(out)


def _sign_leading_count(tokens: Tuple[Token, ...], text: str,
                        spec: LangSpec) -> Tuple[Token, ...]:
    """A minus written onto a count that opens the text and counts a unit is a
    sign, not a bullet ("-1 uur"): the count is no number, as mid-text.
    """
    if (len(tokens) < 2 or not tokens[0].is_number or tokens[0].char_start != 1
            or text[0] not in "-\u2212" or tokens[1].text not in spec.units):
        return tokens
    signed = text[:tokens[0].char_end]
    return (replace(tokens[0], text=signed, raw=signed, is_number=False,
                    value=None, char_start=0),) + tokens[1:]


_FRACTION_CHAR = re.compile(VULGAR_FRACTION)
_SPACES = re.compile("[ \u00a0\u2009\u202f]*")


def _proper_fraction(token: Token) -> Optional[Fraction]:
    """The value of a written fraction below one ("1/2", "½"), or ``None``."""
    if _FRACTION_CHAR.fullmatch(token.text):
        return Fraction(unicodedata.numeric(token.text)).limit_denominator(10)
    if token.is_number and "/" in token.text and 0 < token.value < 1:
        return Fraction(token.text)
    return None


def _counted_word(tokens: Tuple[Token, ...], end: int,
                  spec: LangSpec) -> Optional[str]:
    """The unit or scale word that the number before ``end`` counts, or
    ``None``.  The lower bound of a range counts the unit of the upper bound:
    "1 1/2 to 2 1/2 hours"."""
    joins = spec.connectors.get("to", frozenset()) | spec.connectors.get(
        "and", frozenset())
    if (end + 1 < len(tokens) and tokens[end].text in joins
            and tokens[end + 1].is_number):
        end += 2
        if end < len(tokens) and _proper_fraction(tokens[end]) is not None:
            end += 1
    word = tokens[end].text if end < len(tokens) else None
    return word if word in spec.units or word in spec.scales else None


def _is_plural(word: str, spec: LangSpec) -> bool:
    """Whether a unit word is known to be a plural form."""
    return (word in spec.plural_units
            or spec.units.get(word) in spec.singular_units.values()
            and word not in spec.singular_units)


#: The slots of a clock order that stand for minutes.
_CLOCK_PARTS = frozenset({"FRACTION", "HALF", "QUARTS", "CLOCKMIN", "MINUTE"})


def _names_a_clock_hour(tokens: Tuple[Token, ...], i: int, plural: bool,
                        spec: LangSpec) -> bool:
    """Whether the number at ``i`` is the hour of a whole clock phrase, by the
    clock orders of the locale: "quarter past 5", "za kwadrans 5", "dos quarts
    de 5", "halv 3".

    Minutes need a clock word before them, or are a spelled multiple of five.  A
    joining word that also opens a length or a range leaves a plural to the
    number: "klockan 10 i 2 1/2 timmar", "five to 10 1/2 hours".
    """
    for order in spec.orders.get("clock_time", ()):
        names = [e.name for e in order.elements]
        lead = names[:names.index("HOUR")] if "HOUR" in names else ()
        first = next((n for n, name in enumerate(lead) if name.isupper()), None)
        if first is None or not _CLOCK_PARTS.intersection(lead):
            continue
        k, bare = i, False
        for element in reversed(order.elements[first:len(lead)]):
            t = tokens[k - 1] if k else None
            if t is not None and (k == i or not tokens[k].break_before) and (
                    _bind(element, t, spec) or t.mention is not None and (
                        element.name == "QUARTS" or element.name == "MINUTE"
                        and t.mention.kind is Kind.CARDINAL)):
                k -= 1
            elif element.optional:
                # es "10 para las 5", but "a las 10 para 2 1/2 horas" is "for"
                bare = bare or element.name == "article"
            else:
                break
        else:
            part, link = tokens[k], tokens[i - 1].text
            if lead[first] != "MINUTE":
                # "quarter 5" names an hour in some locales only
                if (k < i - 1 or spec.clock_fractions[part.text] == 30
                        or spec.conventions.bare_quarter_to
                        or spec.conventions.bare_quarter_past):
                    return True
                continue
            value = part.value if part.is_number else float(part.mention.value)
            timed = follows_clock_word(tokens, k, spec.lang)
            leads = (("marker_recur_for.", "marker_after.") if timed
                     else LENGTH_LEADS)
            if (timed or value in (5, 10, 20, 25) and not part.raw.isdigit()
                    and link not in locale_words(spec.lang, "marker_future.")
                    ) and not (plural and (bare or link in locale_words(
                        spec.lang, *leads))):
                return True
    return False


def _has_owner(tokens: Tuple[Token, ...], i: int, counted: str,
               spec: LangSpec) -> bool:
    """Whether the words before the number at ``i`` take it as a date or a
    clock hour, so that the fraction after it is a count of its own: "march 24
    1/2 day off", "at 5 1/2 hour meeting".

    A bare unit word owns the number after it: "day 5", "in week 5", "year 5".  A
    rate, "every", "this", an indefinite word or a count before the unit word
    takes that away: "per day 1 1/2 hours", "this week 1 1/2 hours", "one day 1
    1/2 hours".  Before a day word, "al" and "this" also open a date ("al día 5"),
    and a plural after the fraction decides.

    So does the hour of a whole clock phrase: "quarter past 5".  After a clock
    word alone, a plural counts the whole number ("a 1 1/2 horas de Madrid").
    Slavic writes the genitive singular after a fraction with the letters of a
    plural, so "o 5 1/2 godziny" has two readings and takes the same one.
    """
    if i == 0 or (tokens[i].break_before and not tokens[i - 1].trailing_dot):
        return False
    word = tokens[i - 1].text
    before = i - 2
    articles = spec.connectors.get("article", ())
    on = spec.connectors.get("on", ())
    if word in spec.months or word in spec.connectors.get("ad", ()):
        # "24. März 1 1/2 Stunden", "5 of may 1 1/2 hours": the day is named
        if before >= 0 and tokens[before].text in spec.connectors.get("of", ()):
            before -= 1
        return before < 0 or not tokens[before].is_number
    if _names_a_clock_hour(tokens, i, _is_plural(counted, spec), spec):
        return True
    dated = tokens[before].text if before >= 0 else None
    if not _is_plural(word, spec) and (
            word in spec.units or word in spec.connectors.get("week_num", ())):
        rates = ["rate_per", "every", "recur_other", "indef"]
        # "this", "next", "last"; "o próximo dia 5" is a date
        deictic = dated in spec.rel_markers
        if spec.units.get(word) == "day":
            deictic = spec.rel_markers.get(dated) == 0 and _is_plural(
                counted, spec)
        if spec.units.get(word) != "day" or _is_plural(counted, spec):
            rates.append("unit_rate")
        return tokens[i - 1].break_before or not (
            deictic
            or any(dated in spec.connectors.get(name, ()) for name in rates)
            or dated is not None and tokens[before].is_number
            or spec.quantifiers.get(dated) == 1)
    if _is_plural(counted, spec):
        return False
    # a rule names its day: "every month on the 5 1/2 day off"
    every = spec.connectors.get("every", ())
    return word in spec.connectors.get("at", ()) or (
        word in articles
        and (word in on or dated in on or dated in spec.months)
        and any(t.text in every for t in tokens[:i]))


def _join_mixed_numbers(tokens: Tuple[Token, ...], text: str,
                        spec: LangSpec) -> Tuple[Token, ...]:
    """Join a whole number and the fraction after it into the one count they
    write: "1 1/2 hours", "2¾ hours", Swahili "masaa 1 1/2"."""
    out: List[Token] = []
    i = 0
    while i < len(tokens):
        whole = tokens[i]
        i += 1
        out.append(whole)
        # four digits before a fraction can be a year: "may 2027 1/2 hour"
        if (i == len(tokens) or not whole.is_number or whole.ordinal
                or not whole.raw.isdigit() or len(whole.raw) > 3):
            continue
        before = text[whole.char_start - 1:whole.char_start]
        if before.lower() != before.upper():
            continue  # a letter owns the number: "q2 1/2 year results"
        part = tokens[i]
        value = _proper_fraction(part)
        gap = text[whole.char_end:part.char_start]
        if value is None or not _SPACES.fullmatch(gap):
            continue
        if spec.conventions.duration_count_follows_unit:
            joined = i > 1 and tokens[i - 2].text in spec.units
        else:
            counted = _counted_word(tokens, i + 1, spec)
            joined = counted is not None and not (
                gap and _has_owner(
                    attach(tokens, text, spec.number_lang or spec.lang),
                    i - 1, counted, spec))
        if joined:
            # one decimal in ``raw``: no hour slot takes it, and two would be
            # the clock "7.25"
            count = float(whole.value + value)
            out[-1] = replace(whole, text=f"{whole.text} {value}",
                              raw=f"{count:.1f}", value=count,
                              char_end=part.char_end,
                              trailing_dot=part.trailing_dot,
                              trailing_hyphen=part.trailing_hyphen,
                              trailing_currency=part.trailing_currency)
            i += 1
    return reindex(tuple(out)) if len(out) != len(tokens) else tokens


_SPACED_DASHES = (" - ", " \u2013 ", " \u2014 ")


def _join_dotted_meridiems(tokens: Tuple[Token, ...], text: str,
                           spec: LangSpec) -> Tuple[Token, ...]:
    """"p.m." as one word that owns its last dot, which then ends no sentence:
    "at 6 p.m. tomorrow".  Before a capital letter the dot ends the sentence too,
    except before the name of a day, a zone or a month with a number: "at 6 p.m.
    Friday", "at 6 p.m. May 6", not "at 6 p.m. May I ...".  A day in front of the
    first clock owns it, so the dot is an end too: "monday at 9 a.m. tuesday at 10
    a.m.".  A range word, a spaced dash or a zone goes on: "friday from 9 a.m. to
    5 p.m.".
    """
    dotted = tuple(s for s in spec.meridiems
                   if " " in s and all(len(letter) == 1 for letter in s.split()))
    tokens = merge_multiword(tokens, dotted, spec)
    if not any(t.text in dotted for t in tokens):
        return tokens
    days = (spec.weekdays.keys() | spec.named_days.keys() | spec.months.keys()
            | spec.holidays.keys() | spec.dayparts.keys()
            | {word for word, kind in spec.units.items() if kind in ("day", "week")})
    links = {words.split()[0] for key in ("to", "until")
             for words in spec.connectors.get(key, ())}
    out = list(tokens)
    clause = 0
    for i, (word, after) in enumerate(pairwise(out)):
        # "9 a.m.-5 p.m." is one clause
        if out[i].sentence_break_before and text[out[i].char_start - 1] not in "-\u2013\u2014":
            clause = i
        if word.text not in dotted or text[word.char_end:word.char_end + 1] != "." \
                or after.cap and not (after.text in spec.weekdays
                                      or after.text in spec.months
                                      and i + 2 < len(out) and out[i + 2].is_number
                                      or after.text in spec.clock_zones):
            continue
        lead = " ".join(t.text for t in takewhile(
            lambda t: t.text not in dotted, out[clause:i]))
        gap = text[word.char_end + 1:after.char_start]
        if after.text not in links and after.text not in spec.clock_zones \
                and gap not in _SPACED_DASHES \
                and any(f" {day} " in f" {lead} " for day in days):
            continue
        out[i] = replace(out[i], char_end=word.char_end + 1)
        out[i + 1] = replace(after, break_before=_gap_breaks_clause(gap),
                             sentence_break_before=not _SENTENCE_END.isdisjoint(gap))
    return tuple(out)


def pretokens(text: str, spec: LangSpec) -> Tuple[Token, ...]:
    """The pre-match stream *before* number folding: tokenize + normalise,
    with the number layer attached (:func:`~chronologia.extract.numlayer.attach`).

    Range detection reads this stream, not the folded one, because the
    spelled-number fold merges digits across a connector -- "3 and 5" collapses
    to one number -- which would erase the very ``and``/``to`` a range splits on.
    Every token still carries its original character extent, so an endpoint
    sub-slice can be folded on its own afterwards (:func:`fold_tokens`).
    """
    tokens = TemporalNormaliser(spec).normalise(
        Tokenizer(spec.tokenizer).tokenize(text))
    # a range splits this stream, and its end lends "p.m." to its start
    tokens = _join_dotted_meridiems(tokens, text, spec)
    if any(t.text in spec.zone_words for t in tokens):
        tokens = tuple(replace(t, zone_said=True) for t in tokens)
    if spec.pre_hook is not None:
        tokens = spec.pre_hook(tokens)
    tokens = _sign_leading_count(_join_mixed_numbers(tokens, text, spec),
                                 text, spec)
    tokens = attach(_mark_counted_nouns(tokens, text, spec), text,
                    spec.number_lang or spec.lang)
    if "count_and" in spec.connectors:
        tokens = _mark_range_joins(tokens, spec)
    if clockless_read.get() and any(t.text in spec.clockless_dayparts
                                    for t in tokens):
        tokens = _name_clockless_dayparts(tokens, text, spec)
    return _mark_dated_clocks(tokens, text, spec) if spec.dated_at else tokens


#: the connectors that open a year ("in 2000", "since 2000")
_YEAR_SIGNS = ("in", "during", "since", "until", "by", "before", "after")


def _mark_counted_nouns(tokens: Tuple[Token, ...], text: str,
                        spec: LangSpec) -> Tuple[Token, ...]:
    """Mark a round hundred directly before a counted noun as a count: "a town
    with 1000 people" (ruling 22).

    A sign of a year before the number keeps the year: "in 2000 people left".
    A range is a count as a whole, or years as a whole: "from 1000 to 2000
    people", but "from 1990 to 2000 people left"."""
    nouns = spec.counted_noun | spec.year_counted_noun | spec.counted_genitive
    counts = set()
    for i, noun in enumerate(tokens):
        if noun.text not in nouns or noun.break_before:
            continue
        numbers = _joined_numbers(tokens, i, text, spec)
        if (numbers and all(map(_is_round_year, (tokens[k] for k in numbers)))
                and not _opens_a_year(tokens, numbers[0], len(numbers) > 1,
                                      noun.text in spec.counted_genitive,
                                      spec)):
            counts.update(numbers)
    return tuple(replace(t, count=True) if i in counts else t
                 for i, t in enumerate(tokens)) if counts else tokens


def _is_round_year(token: Token) -> bool:
    return (token.raw.isdigit() and len(token.raw) == 4
            and token.raw[0] != "0" and token.raw.endswith("00")
            and not token.apostrophe)


def _joined_numbers(tokens: Tuple[Token, ...], end: int, text: str,
                    spec: LangSpec) -> List[int]:
    """The number that ends before ``end``, and the number that a range word,
    "and", "or", a slash or a dash joins to it."""
    last = end - 1
    if last < 0 or not tokens[last].is_number:
        return []
    if (last and tokens[last - 1].is_number
            and text[tokens[last - 1].char_end:tokens[last].char_start].strip()
            in ("/", "-", "\u2013", "\u2014")):
        return [last - 1, last]
    joints = spec.number_joins | spec.month_or | {
        word for name in ("to", "until", "to_after_from", "and")
        for word in spec.connectors.get(name, ())}
    for first in range(last - 2, max(last - 5, -1), -1):
        if (tokens[first].is_number
                and " ".join(t.text for t in tokens[first + 1:last]) in joints
                and not any(t.break_before for t in tokens[first + 1:last + 1])):
            return [first, last]
    return [last]


def _opens_a_year(tokens: Tuple[Token, ...], at: int, ranged: bool,
                  genitive: bool, spec: LangSpec) -> bool:
    """Whether the words before the number ``at`` make it a year: a calendar
    word ("the end of 2000"), or a preposition that opens a year.  A genitive
    after the number shows the count, so there a preposition is no sign: ru "с
    2000 рублей" is "from 2000 roubles".  The "from" of a range is none
    either."""
    words = spec.connectors
    articles = words.get("article", ())
    of = words.get("of", ())
    lead: List[str] = []
    while at and not tokens[at].break_before and len(lead) < 4:
        at -= 1
        lead.insert(0, tokens[at].text)
    bare = lead[:-1] if lead and lead[-1] in articles else lead
    head = bare[:-1] if bare and bare[-1] in of else bare
    head = head[:-1] if head and head[-1] in articles else head
    if head and _is_calendar_word(head[-1], spec):
        return True
    signs = set(spec.year_leads)
    if not genitive:
        openers = set(words.get("from", ()))
        signs.update(*(words.get(name, ()) for name in _YEAR_SIGNS))
        signs = signs - openers if ranged else signs | (openers - set(of))
    # with and without the article and the "of": it "nel 2000", es "antes de 2000"
    return any(" ".join(said[k:]) in signs
               for said in (lead, bare, head) for k in range(len(said)))


def _is_calendar_word(word: str, spec: LangSpec) -> bool:
    return (word.isdigit() or word in spec.months or word in spec.seasons
            or word in spec.units or word in spec.period_parts
            or any(word in spec.connectors.get(name, ())
                   for name in ("year_word", "half", "quarter_word", "eve",
                                "ordlast")))


#: whether a clockless daypart may be read: ``extract_event`` reads a text
#: again without its length, where hr "večeras" would be the only time
clockless_read: ContextVar[bool] = ContextVar("clockless_read", default=True)


def reads_clockless_daypart(text: str, spec: LangSpec) -> bool:
    """Whether a clockless daypart is the only time in ``text``."""
    return bool(spec.clockless_dayparts) and any(
        t.raw.lower() in spec.clockless_dayparts
        and t.text not in spec.clockless_dayparts
        for t in pretokens(text, spec))


def _name_clockless_dayparts(tokens: Tuple[Token, ...], text: str,
                             spec: LangSpec) -> Tuple[Token, ...]:
    """Read hr "večeras" as "navečer" where it is the only time in the text.

    Beside a clock the word stays unread: a known evening keeps a bare hour as
    it is written, and "u 8 igra Hajduk večeras" would be 08:00.  A length can
    be an offset from now: "za pola sata večeras".  A range word in front
    ("do ponoći večeras") makes it an end with no start."""
    from chronologia.extract.timespan import _timespan_engine

    at = next(i for i, t in enumerate(tokens)
              if t.text in spec.clockless_dayparts)
    ranges = {word for key in ("from", "to", "until", "since", "before", "after")
              for word in spec.connectors.get(key, ())}
    folded = fold_tokens(tokens, spec, text)
    if (any(t.text in ranges for t in tokens[:at])
            or any(t.is_number or t.text in spec.units
                   or any(c.isdigit() for c in t.raw) for t in folded)
            or _timespan_engine(spec.lang).matcher.match(folded)):
        return tokens
    band = spec.clockless_dayparts[tokens[at].text]
    known = next(w for w, name in spec.dayparts.items() if name == band)
    return (*tokens[:at], replace(tokens[at], text=known), *tokens[at + 1:])


#: the character offsets of the words with :attr:`Token.joins_clock`, for a text
#: that is cut out of a longer one
_clock_joins_of_cut: ContextVar[frozenset] = ContextVar(
    "clock_joins_of_cut", default=frozenset())


@contextmanager
def clock_joins_at(offsets):
    """Read a cut of a longer text, whose words at ``offsets`` join a clock
    there: ``extract_timespans`` reads "letnayen 5 d 10 n ddqayeq" without the
    "ar" behind it."""
    token = _clock_joins_of_cut.set(frozenset(offsets))
    try:
        yield
    finally:
        _clock_joins_of_cut.reset(token)


def range_ends(spec: LangSpec) -> frozenset:
    """The first word of each "to" and "until" of the locale."""
    return frozenset(surface.split()[0] for name in ("to", "until")
                     for surface in spec.connectors.get(name, ()))


def _mark_range_joins(tokens: Tuple[Token, ...],
                      spec: LangSpec) -> Tuple[Token, ...]:
    """Mark each word of ``marker_count_and.voc`` that stands in a range: behind
    a "to" word of its sentence, or before one with no "from" word between them.

    "seg 5 d 10 n ddqayeq ar 6" has two clocks, and in "semmus d mraw n ddqayeq
    seg 5 ar 6" (fifteen minutes from 5 to 6) the "d" is outside the range."""
    words = spec.connectors
    to = range_ends(spec)
    cut = _clock_joins_of_cut.get()
    out = [replace(t, joins_clock=True) if t.char_start in cut else t
           for t in tokens]
    for step in (1, -1):
        inside = False
        for i in range(len(out))[::step]:
            t = tokens[i]
            # a sentence end stands before its token
            if step == 1 and t.sentence_break_before:
                inside = False
            if t.text in to:
                inside = True
            elif t.text in words.get("from", ()):
                inside = False
            elif inside and t.text in words["count_and"]:
                out[i] = replace(t, joins_clock=True)
            if step == -1 and t.sentence_break_before:
                inside = False
    return tuple(out)


def _mark_dated_clocks(tokens: Tuple[Token, ...], text: str,
                       spec: LangSpec) -> Tuple[Token, ...]:
    """Mark the "alle" of "il 5 giugno alle 9" when that date is the only time
    in the text.

    Beside another day, hour, part of the day or range word the hour can belong
    to either, and a range reads the marked date as its end."""
    from chronologia.extract.timespan import _timespan_engine

    of = spec.connectors.get("of", frozenset())
    ranges = spec.hour_leads.union(
        *(spec.connectors.get(k, ()) for k in ("from", "between", "after")))
    spots = [i for i in range(2, len(tokens) - 1)
             if tokens[i].text in spec.dated_at
             and tokens[i - 1].text in spec.months]
    # "3/6" can be a day that has no reading of its own
    if len(spots) != 1 or any(t.text in ranges or "/" in t.text
                              for i, t in enumerate(tokens) if i != spots[0]):
        return tokens
    at = spots[0]
    start, end = at - 2, at + 2
    if tokens[start].text in of:
        start -= 1
    if start > 0 and tokens[start - 1].text in spec.weekdays:
        start -= 1
    if end < len(tokens) and tokens[end].text in of:
        end += 1
    if end < len(tokens) and tokens[end].text in spec.meridiems:
        end += 1
    # the "a" of "alla 3a edizione" is written onto its number
    elif (at + 2 < len(tokens)
          and tokens[at + 2].char_start == tokens[at + 1].char_end):
        return tokens
    matcher = _timespan_engine(spec.lang).matcher
    if any(matcher.match(fold_tokens(rest, spec, text))
           for rest in (tokens[:start], tokens[end:])):
        return tokens
    return (*tokens[:at], replace(tokens[at], dated_clock=True),
            *tokens[at + 1:])


def _is_a_numeral_one(tok: Token, hook) -> bool:
    """A digit token, or a spelled word the language's own fold reads as 1."""
    if tok.is_number:
        return True
    folded = hook((tok,))
    return len(folded) == 1 and folded[0].is_number and folded[0].value == 1


def _fold_around_counted_seconds(tokens: Tuple[Token, ...], hook,
                                 spec: LangSpec) -> Tuple[Token, ...]:
    """Run the number fold with every counted second-unit word held out.

    In English and the Romance languages the unit of time and the ordinal
    "2nd" share one word ("second", "segundo", "seconde", "secondo",
    "segon", "segonda").  The spelled-number fold reads that word as the
    ordinal wherever it stands, so "one second" folds to the single numeral
    2 and "1 second" to the pair 1 2, and the length is gone before any
    unit rule sees it.  Right after a count the word can only be the unit,
    so the stream is folded in segments on either side of it and the word
    itself passes through untouched; every other position keeps the ordinal
    reading ("the second of May", "twenty second" == 22).
    """
    seconds = {s for s, unit in spec.units.items() if unit == "second"}
    if not seconds:
        return hook(tokens)
    # After a numeral ("1", "one", "un" read as 1) the word is the unit unless
    # a unit, weekday or month follows ("une seconde semaine").  After the
    # bare unit-of-one word that is also the indefinite article ("a", "une",
    # "um") it is the unit only when the phrase ends there or an offset
    # direction follows ("in a second", "un secondo fa"); before any other
    # word it is the ordinal adjective ("a second chance").
    nouns = set(spec.units) | set(spec.weekdays) | set(spec.months)
    trailers = set(spec.directions)
    postposed = spec.connectors.get("postposed_direction", frozenset())

    def unit_here(i):
        prev = tokens[i - 1]
        nxt = tokens[i + 1].text if i + 1 < len(tokens) else None
        if spec.conventions.second_ends_phrase:
            return ((nxt is None or nxt in postposed)
                    and hook((prev,))[0].value == 1)
        if _is_a_numeral_one(prev, hook):
            return nxt not in nouns
        if spec.quantifiers.get(prev.text) == 1.0:
            return nxt is None or nxt in trailers
        return False

    out = []
    seg = []
    for i, tok in enumerate(tokens):
        if tok.text in seconds and i > 0 and unit_here(i):
            if seg:
                out.extend(hook(tuple(seg)))
                seg = []
            out.append(tok)
        else:
            seg.append(tok)
    if seg:
        out.extend(hook(tuple(seg)))
    return reindex(tuple(out))


# One text is read several times (span, candidates, retries), each pass folding
# the same slices again.  The fold is pure, so its result is cached per
# (spec, text, tokens).  The value keeps the spec alive, so its id stays unique.
_FOLD_CACHE: dict = {}
_FOLD_CACHE_MAX = 4096


def fold_tokens(tokens: Tuple[Token, ...], spec: LangSpec,
                text: str) -> Tuple[Token, ...]:
    key = (id(spec), text, tokens)
    hit = _FOLD_CACHE.get(key)
    if hit is not None:
        return hit[1]
    folded = mark_clock_joins(_fold_tokens(tokens, spec, text), spec)
    if len(_FOLD_CACHE) >= _FOLD_CACHE_MAX:
        _FOLD_CACHE.clear()
    _FOLD_CACHE[key] = (spec, folded)
    return folded


def _fold_tokens(tokens: Tuple[Token, ...], spec: LangSpec,
                 text: str) -> Tuple[Token, ...]:
    """The folding tail of the pipeline applied to a (sub-)stream of pretokens.

    Number fold (the per-language ``hook``, then its ``post_hook``), the
    context-gated Roman-numeral fold, and the multiword-vocab merge.  Run on the whole stream for the
    single-span path, or on a lone range endpoint's slice so its numbers fold in
    isolation -- exactly as the old per-substring re-tokenization did, but
    without re-running the tokenizer.
    """
    if spec.hook is not None:
        tokens = _fold_around_counted_seconds(tokens, spec.hook, spec)
    if spec.post_hook is not None:
        tokens = spec.post_hook(tokens, spec)
    # context-gated Roman-numeral ordinals ("século XII", "anno MMXX"): a
    # spec-aware fold (it reads the language's own century/year vocabulary), so
    # it runs here rather than in the per-language hook.
    tokens = fold_roman_numerals(tokens, spec, text)
    tokens = merge_multiword(_mark_spelled(tokens, text),
                             multiword_surfaces(spec), spec)
    return _mark_spelled(_open_clock_before_fraction(tokens, spec), text)


def _mark_spelled(tokens: Tuple[Token, ...], text: str) -> Tuple[Token, ...]:
    """Record the source word of each number folded from one spelled word."""
    out = []
    for t in tokens:
        if t.is_number and t.char_start is not None:
            word = unicodedata.normalize(
                "NFC", text[t.char_start:t.char_end]).lower()
            if word.isalpha():
                t = replace(t, spelled=word)
        out.append(t)
    return tuple(out)


_WHOLE_HOUR = re.compile(r"(\d{1,2}):00")


def _open_clock_before_fraction(tokens: Tuple[Token, ...],
                                spec: LangSpec) -> Tuple[Token, ...]:
    """A whole-hour clock literal before "and a half" or "and a quarter"
    becomes its hour number again.

    "às 10h e meia" folds to "10:00 e meia", and no order adds a fraction
    after a literal, so the reading stopped at 10:00 with "e meia" left over.
    As the hour number, it reads as "às 10 e meia" reads: 10:30.  A locale
    whose hour word includes the symbol "h" (fr "10 h et demie") keeps the
    symbol after the number, since there the hour word stands before the
    fraction.  A locale with its own order for a fraction after a clock
    literal (ar "CLOCK CLOCKDIR FRACTION") reads the literal as it is.
    """
    if any("CLOCK CLOCKDIR FRACTION" in order.raw
           for orders in spec.orders.values() for order in orders):
        return tokens
    symbol = "h" in spec.connectors.get("oclock", ())
    indef = spec.connectors.get("indef", frozenset())
    words = [t.text for t in tokens] + ["", ""]
    out: List[Token] = []
    for i, t in enumerate(tokens):
        m = _WHOLE_HOUR.fullmatch(t.text)
        fraction = (words[i + 3] if words[i + 2] in indef
                    else words[i + 2])
        if (m and spec.clock_dirs.get(words[i + 1], 0) > 0
                and fraction in spec.clock_fractions):
            hour = int(m.group(1))
            out.append(replace(t, text=str(hour), is_number=True, value=hour))
            if symbol:
                out.append(Token(text="h", raw="h", index=0))
            continue
        out.append(t)
    return reindex(tuple(out)) if len(out) != len(tokens) else tuple(out)


def prematch_tokens(text: str, spec: LangSpec) -> Tuple[Token, ...]:
    """The complete pre-match pipeline for ``text`` under ``spec``."""
    return fold_tokens(pretokens(text, spec), spec, text)
