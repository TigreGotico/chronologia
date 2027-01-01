"""Extraction beyond a single span: durations, multi-mention, recurrence.

* :func:`extract_duration` -- a length of time as a :class:`datetime.timedelta`.
* :func:`extract_timespans` -- all non-overlapping temporal mentions, in reading order.
* :func:`extract_recurrence` -- a recurring phrase as an RFC 5545 :class:`~chronologia.recurrence.Recurrence`.

Facts stay in the ``locale/<code>/`` vocabulary; the grammar that assembles them is here.
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from functools import cache, partial
from itertools import takewhile
from typing import List, NamedTuple, Optional, Tuple, Union

import numtag

from chronologia.astrodate import _WEEKDAY_NAMES_FULL, DateSpan
from chronologia.dayparts import DAY_PARTS
from chronologia.extract.anchored import (_CALENDAR_UNIT_MONTHS,
                                          _is_ordinal_surface,
                                          _weekday_after_next, ordinal_counts)
from chronologia.extract.impossible import (bad_day, decline, ordinal_cap,
                                            reports_impossible)
from chronologia.extract.numlayer import (LENGTH_LEADS, NUMTAG_LANGS,
                                          follows_clock_minutes,
                                          follows_clock_word, locale_words)
from chronologia.langtag import resolve_tag
from chronologia.extract.matcher import ends_clock_minutes
from chronologia.extract.pipeline import (clock_joins_at, fold_tokens,
                                          opens_after_night, pretokens,
                                          range_ends, render_remainder,
                                          require_text)
from chronologia.extract import reading
from chronologia.extract.reading import read
from chronologia.extract.resolver import _nth_weekday_of_month as _month_weekday
from chronologia.extract.resolver import scoped_ordinal_n, scoped_ordinal_split
from chronologia.extract.timespan import (_RANGE_AND, _RANGE_BETWEEN, _RANGE_FROM,
                                          _postposition_at,
                                          _clause_goes_on, _closes_clause,
                                          _period_stays_apart,
                                          _more_words_behind,
                                          _count_from_dates,
                                          _lone_spoken_hour,
                                          reads_spoken_hours,
                                          _RANGE_TO, _conn_surfaces,
                                          _extract_range,
                                          _resolve_scale_mode,
                                          _extract_directional_range,
                                          _is_sub_day,
                                          _is_whole_duration,
                                          _closes_clause_of,
                                          _match_conn_at,
                                          _names_part_of_today, _phrases,
                                          _point_result,
                                          _since_marker_before,
                                          _since_month, _timespan_engine,
                                          _WEEKDAY_LABELABLE_DATES,
                                          _reason_flag, _SEPARATOR_KEYS,
                                          _separators, extract_timespan,
                                          without_range_ends)
from chronologia.extract.vetoes import (_bare_part_of_day_veto,
                                        _exclusion_governing_veto,
                                        _exclusion_vetoes, _greeting_veto,
                                        _holiday_cues, ends_clock_range,
                                        _minute_noun_veto, _month_noun_veto,
                                        _refused,
                                        _refused_reason_veto,
                                        _relday_daypart_homograph_veto)
from chronologia.recurrence import (HolidayRecurrence, JurisdictionHolidays,
                                     Recurrence)
from chronologia.recurrence import every as _build_every
from chronologia.recurrence import nth_weekday_of_month as _nth_weekday_of_month

# Calendar units have no fixed length; see extract_duration.
_DUR_CALENDAR_MONTHS = {unit: _CALENDAR_UNIT_MONTHS[unit]
                        for unit in ("month", "year", "decade", "century",
                                     "millennium")}
# A singular century or millennium after a number above one is an ordinal ("20 век", "il 20 secolo").
_DUR_ORDINAL_PRONE = ("century", "millennium")
# A Roman numeral, with the ordinal ending it may carry ("XIXe").
_ROMAN_ORDINAL = r"[IVXLCDM]+(e|er|re|ème|eme|o|º|ª|°|ᵉ|th|st|nd|rd)?"
# The periods a rate is counted per ("two days a year").
_RATE_PERIODS = ("day", "week", "fortnight", *_DUR_CALENDAR_MONTHS)

_DUR_UNIT_SECONDS = {
    "second": 1,
    "minute": 60,
    "hour": 3600,
    "day": 86400,
    "week": 604800,
    "fortnight": 1209600,
    # Dutch "kwartier" is a quarter-hour noun with a fixed length of its own ("drie kwartier" = 0.75 h).
    "quarter_hour": 900,
}


class _DurationFields(NamedTuple):
    duration: timedelta
    remainder: str


class DurationResult(_DurationFields):
    """Return of :func:`extract_duration`: a length of time and the leftover text.

    It unpacks as ``(duration, remainder)``.  ``spans`` are the half-open
    character extents of the input text that are not in ``remainder``.
    """

    spans: Tuple[Tuple[int, int], ...] = ()  # for ``_make``

    def __new__(cls, duration: timedelta, remainder: str,
                spans: Tuple[Tuple[int, int], ...] = ()):
        self = super().__new__(cls, duration, remainder)
        self.spans = spans
        return self

    def _replace(self, **changes):
        new = super()._replace(**changes)
        new.spans = self.spans
        return new


@dataclass(frozen=True)
class DurationMention:
    """One length of time inside a longer text.

    ``token_span`` is half-open.  ``char_span`` is half-open and indexes the
    original text; it covers the length alone, not a preposition before it.
    """
    duration: timedelta
    text: str
    token_span: Tuple[int, int]
    char_span: Tuple[int, int]


class _Length(NamedTuple):
    """One counted unit of a length: tokens ``[start, end)``.  ``joined`` marks
    the second end of a range, which belongs to the length before it.
    """
    start: int
    end: int
    unit: str
    count: float
    joined: bool = False


def _fraction_words(spec):
    """Quantifier surfaces standing for a proper fraction (``half`` -> 0.5, ``quarter``
    -> 0.25) -- a count below one.
    """
    return {s: v for s, v in spec.quantifiers.items() if 0 < v < 1}


def _article_words(spec):
    """Surfaces that act as bare articles/units-of-one filler (``a``, ``an``, ``the``)
    -- a leading one before a count is skipped, a lone one before a unit counts as
    one.
    """
    forms = set(spec.connectors.get("article", ()))
    forms |= {s for s, v in spec.quantifiers.items() if v == 1.0}
    return forms


def _and_words(spec):
    return set(spec.connectors.get("and", ()))


def extract_duration(
        text: str,
        lang: str = "en",
        anchor: Optional[Union[datetime, date]] = None,
) -> Optional[DurationResult]:
    """Extract a :class:`datetime.timedelta` length from ``text``.

    Returns ``(duration, remainder)`` or ``None``.  Calendar units (month, year,
    decade) need ``anchor`` (a ``date`` is its midnight); without one they give
    ``None``.  A non-``str`` ``text`` raises :class:`TypeError`.

    Calendar units are added months first, with the day pinned to the new month's last day
    (W3C XML Schema 1.1 Part 2, E.3.3), then the fixed-width units.
    """
    require_text(text, "extract_duration")
    lang = resolve_tag(lang)
    engine = _timespan_engine(lang)
    return _duration_core(text, engine, _naive(anchor))


def extract_durations(
        text: str,
        lang: str = "en",
        anchor: Optional[Union[datetime, date]] = None,
) -> List[DurationMention]:
    """Every length of time in ``text``, in reading order.

    A compound ("two hours and thirty minutes") is one mention; two lengths that
    do not form one are two.  The list is empty when :func:`extract_duration`
    gives ``None``.  ``anchor`` is as for :func:`extract_duration`; each calendar
    length is counted from it on its own.
    """
    require_text(text, "extract_durations")
    lang = resolve_tag(lang)
    engine = _timespan_engine(lang)
    anchor = _naive(anchor)
    got = _read_lengths(text, engine, anchor)
    if got is None:
        return []
    tokens, parts, _, _ = got
    and_words = _and_words(engine.spec)
    groups = []
    for part in parts:
        if groups:
            last = groups[-1][-1]
            gap = tokens[last.end:part.start]
            if part.joined or (
                    _unit_size(part.unit) < _unit_size(last.unit)
                    and all(t.text in and_words for t in gap)
                    and not _sentence_period_between(
                        tokens, last.end - 1, part.start, text)):
                groups[-1].append(part)
                continue
        groups.append([part])
    mentions = []
    for group in groups:
        value = _length_value(group, engine, anchor)
        lo, hi = group[0].start, group[-1].end
        # the fold writes "an hour and a half" as a count that spans its unit
        starts = [t.char_start for t in tokens[lo:hi]
                  if t.char_start is not None]
        if value is None or not starts:
            continue
        first = min(starts)
        last = max(t.char_end for t in tokens[lo:hi] if t.char_end is not None)
        mentions.append(DurationMention(value, text[first:last], (lo, hi),
                                        (first, last)))
    return mentions


def _naive(anchor):
    if anchor is None:
        return None
    if not isinstance(anchor, datetime):
        anchor = datetime(anchor.year, anchor.month, anchor.day)
    return anchor.replace(tzinfo=None)


def _unit_size(unit):
    months = _DUR_CALENDAR_MONTHS.get(unit)
    return _DUR_UNIT_SECONDS[unit] if months is None else months * 28 * 86400


def _length_value(parts, engine, anchor) -> Optional[timedelta]:
    """The sum of ``parts``, calendar months first, or ``None`` when a
    ``timedelta`` cannot hold it.
    """
    months = total = 0.0
    for p in parts:
        if p.unit in _DUR_CALENDAR_MONTHS:
            months += p.count * _DUR_CALENDAR_MONTHS[p.unit]
        else:
            total += p.count * _DUR_UNIT_SECONDS[p.unit]
    # A count in float range can still sum past what timedelta holds (~999999999 days).
    try:
        if not months:
            return timedelta(seconds=total)
        end = engine.resolver._calendar_grain_offset(anchor, "month", months)
        if end is None:
            return None
        return end + timedelta(seconds=total) - anchor
    except (OverflowError, ValueError):
        return None


def _decimal_points_as_commas(text, spec):
    """``text`` with "1.5 horas" read as "1,5 horas" where the comma is the
    decimal mark.  The length does not change, so offsets index ``text``.  Three
    digits group thousands, and two before an hour word write a clock.
    """
    def swap(m):
        unit = spec.units.get(m[3].lower())
        if unit is None or len(m[2]) == 3 or unit == "hour" and len(m[2]) > 1:
            return m[0]
        return m[0].replace(".", ",", 1)

    return re.sub(r"(?<![\d.,:])(\d+)\.(\d+)(?=\s*([^\s\d.,!?]+))", swap, text)


def _unmarked(text: str) -> str:
    """``text`` without diacritics: nl writes "tweeëntwintig", apart "twee en twintig"."""
    return "".join(c for c in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(c))


def _spaced_compound(tokens, j, text, spec) -> Optional[int]:
    """The value of ``units and tens`` written apart where numtag writes one
    word: da "ni og fyrre" for "niogfyrre".
    """
    if (spec.lang not in NUMTAG_LANGS or j + 2 >= len(tokens)
            or tokens[j + 1].text not in _and_words(spec)):
        return None
    low, high = tokens[j], tokens[j + 2]
    if not (low.is_number and high.is_number and 0 < low.value < 10
            and 20 <= high.value < 100 and high.value % 10 == 0
            and low.value == int(low.value)):
        return None
    between = {w for words in _conn_surfaces(spec, "between", _RANGE_BETWEEN)
               for w in words}
    if j and tokens[j - 1].text in between:
        return None
    written = text[low.char_start:high.char_end].lower()
    if any(c.isdigit() for c in written):
        return None
    value = int(low.value + high.value)
    spelled = numtag.spell(value, spec.lang)
    if spelled and _unmarked(spelled[0].text) == _unmarked(written.replace(" ", "")):
        return value
    return None


def _rate_parts(tokens, parts, text, spec) -> Tuple[set, set]:
    """What states a rate: the indices of the ``parts`` to drop, and of the
    period tokens ("twice a month") that are no unread length.

    A rate is the length right before "per" and a period ("2 hours per week")
    or a period counted as a length after a "times" word ("twice a day").
    ``marker_rate_per`` holds only words that always state a rate; "am Tag"
    and "al día" read as plain lengths.
    """
    words = [t.text for t in tokens]
    per = spec.connectors.get("rate_per", frozenset())
    times = (spec.connectors.get("recur_count", frozenset())
             | spec.connectors.get("recur_rate", frozenset()))
    and_words = _and_words(spec)
    drop, periods = set(), set()

    def _comma_free(k):
        return not text[tokens[k - 1].char_end:tokens[k].char_start].strip()

    def _chain(i):
        """``parts[i]`` and the earlier components of its compound."""
        drop.add(i)
        while i:
            left, right = parts[i - 1], parts[i]
            if not (right.joined
                    or _unit_size(right.unit) < _unit_size(left.unit)
                    and all(words[g] in and_words
                            for g in range(left.end, right.start))
                    and all(_comma_free(g)
                            for g in range(left.end, right.start + 1))):
                return
            i -= 1
            drop.add(i)

    for k in range(1, len(tokens)):
        if spec.units.get(words[k]) not in _RATE_PERIODS:
            continue
        start = k - 1
        if not start or words[start] not in per:
            continue
        owner = next((i for i, p in enumerate(parts) if p.end == start), None)
        # a comma between them starts a new phrase: "two days, a week at most"
        if not _comma_free(start) \
                or owner is None and words[start - 1] not in times:
            continue
        if owner is not None:
            _chain(owner)
        drop.update(i for i, p in enumerate(parts)
                    if p.start <= k and start < p.end)
        periods.add(k)
    return drop, periods


def _is_military_time(token) -> bool:
    """A four-digit hhmm with a leading zero, the shape the matcher's MILTIME slot reads
    as a clock: "0600", or the "zero six hundred" that folds to it.
    """
    raw = token.raw.rstrip(".")
    return (token.is_number and not token.count and raw.isdigit()
            and len(raw) == 4 and raw[0] == "0" and int(raw[2:]) <= 59)


# Words whose "de" opens an offset or a bound, not a noun's length:
# "después de dos horas", "antes de dos horas".
_LENGTH_OWNER_BLOCK = ("before", "after", "in", "ago", "since", "from", "to",
                       "until", "between", "during", "exclusion_bound")


def _duration_core(text: str, engine, anchor: Optional[datetime] = None,
                   calendar_needs_marker: bool = False
                   ) -> Optional[DurationResult]:
    """The engine-based body of :func:`extract_duration`.

    A caller that holds the engine (timespan's trailing "for <duration>") reuses it.
    With ``calendar_needs_marker`` a calendar unit must follow a duration marker
    ("for 3 months"), or the result is ``None``.
    """
    got = _read_lengths(text, engine, anchor)
    if got is None:
        return None
    tokens, parts, consumed, marked = got
    if calendar_needs_marker and not (
            marked and any(p.unit in _DUR_CALENDAR_MONTHS and p.count
                           for p in parts)):
        return None
    value = _length_value(parts, engine, anchor)
    if value is None:
        return None
    from chronologia.extract.pipeline import render_remainder
    remainder = render_remainder(text, [t for t in tokens
                                        if t.index not in consumed])
    spans = []
    for k in sorted(consumed):
        span = _char_span(tokens, k, k + 1)
        if span is None:
            continue
        if spans and k - 1 in consumed:
            spans[-1] = (spans[-1][0], max(spans[-1][1], span[1]))
        else:
            spans.append(span)
    return DurationResult(value, remainder, tuple(spans))


def _read_lengths(text: str, engine, anchor: Optional[datetime]):
    """``(tokens, parts, consumed, marked)`` for the lengths of ``text``, or
    ``None``.  ``marked`` says a duration marker ("for") stands before them.
    """
    spec = engine.spec
    tokens = engine.tokenize(_decimal_points_as_commas(text, spec)
                             if spec.tokenizer.decimal_comma else text)
    # "-1 hour and 30 minutes": the sign that opens the text is on the whole length
    if tokens and len(tokens[0].text) > 1 and tokens[0].text[0] in "-\u2212":
        return None
    fracs = _fraction_words(spec)
    articles = _article_words(spec)
    of_words = set(spec.connectors.get("of", ()))
    and_words = _and_words(spec)
    indef = frozenset(spec.connectors.get("indef", ()))
    article_nouns = frozenset(spec.connectors.get("article_noun", ()))
    filler = articles | of_words
    # the words between a fraction and its whole: nb "av", and not "i", which is also "for"
    parts_words = of_words - locale_words(spec.lang, "marker_at.", *LENGTH_LEADS)
    n = len(tokens)

    def _is_fraction(count):
        """Is the written ``count`` a fraction: "5/4", "1.5", "quattro terzi"? The clocks
        "17,30" and "cinque e mezza" are none."""
        words = count.lower().split()
        return (re.search(r"/|^\d+[.,]\d$", count) is not None
                or len(words) > 1 and and_words.isdisjoint(words))

    def _read_scale(k):
        """A thousand-scale count at ``k`` -> ``(value, end)`` or ``None``.

        Thousand words are withheld from the number fold because they head the
        deep-time frame ("mil milhões de anos"), so a duration count composes them here.
        """
        j = k
        mult = None
        if j < n and tokens[j].is_number:
            try:
                mult = float(tokens[j].value)
            except (TypeError, ValueError, OverflowError):
                return None
            j += 1
        if j >= n or tokens[j].text not in spec.scales:
            return None
        val = (mult if mult is not None else 1.0) * spec.scales[tokens[j].text]
        j += 1
        end = j + 1 if j < n and tokens[j].text in and_words else j
        if end < n and tokens[end].is_number:
            try:
                val += float(tokens[end].value)
                j = end + 1
            except (TypeError, ValueError, OverflowError):
                pass
        return val, j

    def _read_additive(k):
        """`` and a half`` / `` and a quarter`` at index ``k`` -> (frac, end)."""
        j = k
        # A Semitic waw/vav conjunction fuses onto the fraction word as one token (Arabic ونصف, "and a half"),
        # so recognise the fused form directly, gated on the remainder being a known fraction word.
        if j < n:
            for aw in and_words:
                txt = tokens[j].text
                if txt.startswith(aw) and len(txt) > len(aw) \
                        and txt[len(aw):] in fracs:
                    return fracs[txt[len(aw):]], j + 1
        if j < n and tokens[j].text in and_words:
            j += 1
            while j < n and (tokens[j].text in articles
                              or (tokens[j].is_number
                                  and tokens[j].value == 1.0)):
                # A folded "one" token doubles as the article before the fraction word where the numeral is the
                # article (Swedish "en och en halv timme"): skip it so "en halv" is consumed.
                j += 1
            if j < n and tokens[j].text in fracs:
                return fracs[tokens[j].text], j + 1
            # A fraction already folded to a number (German "eine halbe" -> 0.5) is invisible to the
            # surface-word lookup, so read a folded proper fraction (0 < value < 1) here too.
            if (j < n and tokens[j].is_number and tokens[j].value is not None
                    and 0 < tokens[j].value < 1):
                return float(tokens[j].value), j + 1
        return None, k

    calendar_months = _DUR_CALENDAR_MONTHS if anchor is not None else {}
    # "l'ora", "the hour": a definite article counts one only when the text
    # names no other length ("dura dodici giorni ... non vedo l'ora").
    definite = articles - indef - {
        s for s, v in spec.quantifiers.items() if v == 1.0}
    definite_reads = []
    clock_read = False
    consumed = set()

    def _unit_of(tok):
        kind = spec.units.get(tok.text)
        return kind if kind in _DUR_UNIT_SECONDS or kind in calendar_months \
            else None

    # Singular and date forms of the year noun; the plural forms a count takes are left out.
    # A locale with no ``unit1_`` files tells its plural by ``-s`` morphology (``plural_units``).
    year_plural = spec.connectors.get("year_plural", frozenset())
    year_forms = {
        s for s in (set(spec.connectors.get("year_word", ()))
                    | {s for s, k in spec.singular_units.items()
                       if k == "year"})
        if s not in year_plural
        and (spec.singular_units or s not in spec.plural_units)}

    def _words(*names):
        return {word for name in names
                for surface in spec.connectors.get(name, ())
                for word in surface.split()}

    words_before_count = set(spec.directions) | _words("in", "offset_lead")
    words_after_count = words_before_count | _words("after", "before")

    def _written_year(kind, tok, unit_tok):
        # A number in digits beside a year word names that year, not a count: four digits by any year
        # form ("в 1980 году"), three digits by a singular or date form ("в 988 году"), where a count
        # takes the plural ("988 лет"). A language whose year noun has no plural counts with the one form.
        if kind != "year" or tok is None:
            return False
        # the source text, not ``raw``: a spelled number may carry digits
        # in ``raw`` ("mil e quinhentos" -> "1500") and is no written year
        written = tok.raw if tok.char_start is None or tok.char_end is None \
            else text[tok.char_start:tok.char_end]
        if not written.isdigit():
            return False
        if len(written) == 4:
            return True
        return (len(written) == 3 and bool(year_plural)
                and unit_tok.text in year_forms
                and not (unit_tok.text in _count_forms(written)
                         and _by_an_offset_word(tok, unit_tok)))

    def _by_an_offset_word(tok, unit_tok):
        # "года" is also the genitive of the year in a date ("летом 862 года"), so count forms count only
        # next to an ago or in word, or after the unit an after or before word ("101 год назад").
        # Before the number "после" and "до" take the genitive of a year.
        lo, hi = sorted((tok.index, unit_tok.index))
        before = tokens[lo - 1].text if lo > 0 else None
        after = tokens[hi + 1].text if hi + 1 < n else None
        return before in words_before_count or after in words_after_count

    def _count_forms(written):
        # East Slavic counts agree with the last word of the number: one takes the singular,
        # two to four in ru the genitive singular; the teens take the plural.
        last, tens = int(written[-1]), int(written[-2])
        if tens == 1:
            return frozenset()
        if last == 1:
            return spec.connectors.get("year_count_one", frozenset())
        if 2 <= last <= 4:
            return spec.connectors.get("year_count_few", frozenset())
        return frozenset()

    def _weekday_by_a_clock(unit_at, count_at):
        # ro "luni" is "months" and "Monday".  After a clock hour ("la ora 9
        # luni") or before a day part ("luni dimineața") it is the weekday
        if tokens[unit_at].text not in spec.weekdays:
            return False
        after = tokens[unit_at + 1].text if unit_at + 1 < n else None
        return (after in spec.dayparts
                or (count_at > 0 and _unit_of(tokens[count_at - 1]) == "hour"))

    @cache
    def _matches():
        return engine.matcher.match(tokens, None)

    # de "der" is "of the" and "the", and "im" is both "of" and "in": no sign there.
    # da "i" and sv "på" lead a length: "ferie i den uge".
    week_of = parts_words if of_words.isdisjoint(_words("in")) else frozenset()

    def _names_a_week(article_at, unit_at):
        # "what day of the week", "della settimana", "la semana que viene".
        # "the week" and "for the week" are lengths.
        return (tokens[article_at].text in week_of
                or article_at > 0 and tokens[article_at - 1].text in week_of
                or any(m.construction in ("rel_period", "weekday_of_week")
                       and m.span[0] <= article_at and unit_at < m.span[1]
                       for m in _matches()))

    day_parts = set(spec.meridiems) | set(spec.dayparts)
    # ru "два часа утра" is a clock and "два часа утром" a length.  A language with one
    # word for both, as cs "tři hodiny ráno", keeps the length.
    clock_parts = set(spec.meridiems)
    if not _words("clock_of") and (not spec.dayparts or clock_parts & set(spec.dayparts)):
        clock_parts = set()

    def _part_of_day_at(k):
        # "huit heures du matin", "tien uur in de ochtend".  A bare article or
        # "of" leaves a length: "deux heures le matin", "duas horas de manhã".
        # The part of the day holds for both hours of "dix heures et onze heures du matin".
        if (k + 2 < n and tokens[k].text in list_words and tokens[k + 1].is_number
                and _unit_of(tokens[k + 2]) == "hour"):
            k += 3
        words = [t.text for t in tokens[k:k + 3]]
        if words[:1] and words[0] in _words("clock_of"):
            return len(words) > 1 and words[1] in day_parts
        if len(words) == 3 and words[0] in of_words | _words("in") and words[1] in articles:
            return words[2] in day_parts
        return bool(words) and words[0] in clock_parts

    clock_spans = None

    def _clock_reads(count_at, unit_at):
        # a clock whose preposition precedes the count and which ends after
        # the unit noun: "om 8 uur", "à 8 heures"; or a part of the day follows
        nonlocal clock_spans
        if clock_spans is None:
            clock_spans = [
                m.span for m in _matches()
                if m.construction == "clock_time"
                and not ("HOUR" in m.slots and engine.matcher.counts_hours(
                    tokens, m.slots["HOUR"].index))]
        return (engine.matcher.opens_range(tokens, count_at)
                or engine.matcher.closes_range(tokens, count_at)
                or any(start < count_at and unit_at < end
                       or start == count_at and _part_of_day_at(unit_at + 1)
                       for start, end in clock_spans))

    plurals = spec.connectors.get("unit_plural", frozenset())
    minute_nouns = spec.connectors.get("minute_noun", frozenset())
    at_words = _words("at")
    count_and = _words("count_and")
    clock_leads = (at_words | _words("from") | range_ends(spec)) - count_and

    def _day_part_behind(unit_at):
        return (unit_at + 1 < n and tokens[unit_at + 1].text in day_parts
                and not tokens[unit_at + 1].break_before)

    def _after_an_unknown_hour(count_at):
        # kab "ɣef ttmenya u ɛecra n ddqayeq n ṣṣbeḥ" is 8:10, but the number reader does not know "ttmenya".  "u"
        # after a unit adds a length ("yiwet n ssaɛa u 10 n ddqayeq", 1:10).  "ɣir" is also "only" and "d" is also
        # "it is", so they need an "at" or a range word before the hour ("ɣef ttmenya", "ɣef tizi n ttmenya").
        if count_at < 2 or tokens[count_at].break_before or tokens[count_at - 1].break_before:
            return False
        hour, direction = tokens[count_at - 2:count_at]
        if direction.text not in spec.clock_dirs or hour.text[:1].isdigit() \
                or _unit_of(hour) is not None:
            return False
        lead = count_at - (5 if tokens[count_at - 3].text in of_words else 3)
        if lead > 0 and tokens[lead].text in count_and:  # "alamma d ttmenya"
            lead -= 1
        return (spec.clock_dirs[direction.text] > 0 and direction.text not in count_and
                or lead >= 0 and tokens[lead].text in clock_leads)

    def _clock_minutes(count_at, unit_at):
        # kab "lweḥda u xemsa n ddqayeq" is 1:05.  "tlata" is the number 3 and the hour 3, so "tlata u ɛecrin n
        # ddqayeq" is 23 minutes, and 3:20 after an "at" word or before a part of the day.  "d" is "it is" at the
        # start of the text and "and" after a length.  "d ɛecra n ddqayeq" has no hour: "it is ten minutes".
        if _clock_reads(count_at, unit_at) or ends_clock_minutes(tokens, unit_at, spec):
            return True
        count = tokens[count_at]
        if _after_an_unknown_hour(count_at) and _day_part_behind(unit_at):
            return True
        if spec.clock_dirs.keys().isdisjoint(
                text[count.char_start:count.char_end].lower().split()):
            return False
        before = tokens[count_at - 1].text if count_at else None
        return (before in at_words and (count_at == 1 or before not in and_words)
                or _day_part_behind(unit_at))

    def _of_a_clock(fraction_at):
        # "a las cinco y cuarto, tres horas": the quarter belongs to the hour
        # before the direction word, and the count behind it is a new length.
        # "5 y media hora" is a fraction of the unit.
        k = fraction_at - 1
        while k > 0 and tokens[k].text in articles:
            k -= 1
        if k < 1 or fraction_at + 1 == n or tokens[k].text not in spec.clock_dirs:
            return False
        k -= 1
        if k > 0 and _unit_of(tokens[k]) == "hour":
            k -= 1
        after = tokens[fraction_at + 1]
        return tokens[k].is_number and (
            after.is_number or after.text in articles - of_words
            or after.break_before or after.sentence_break_before)

    def _ends_a_clock(hour):
        # "quarter past five"
        return (hour.index > 1 and tokens[hour.index - 1].text in spec.clock_dirs
                and tokens[hour.index - 2].text in spec.clock_fractions)

    # "cuartos" beside the "cuarto" of a clock
    clock_values = {v for word, v in fracs.items() if word in spec.clock_fractions}
    plural_fractions = {word for word, v in fracs.items()
                        if v in clock_values and word not in spec.clock_fractions}

    def _hour_before_fraction(number, fraction):
        # "a las cinco, media hora" and "a las cinco media hora" are half an
        # hour.  With no comma, a plural of the fraction or of its unit makes
        # the number a count ("a tres cuartos de hora", "à trois demi-heures"),
        # and so does a part of the unit ("klockan tre kvart timme").
        unit = tokens[fraction.index + 1].text if fraction.index + 1 < n else None
        return fraction.break_before or (
            fraction.text not in plural_fractions
            and unit not in plurals
            and number.value * fracs[fraction.text] >= 1
            and number.index > 0
            and tokens[number.index - 1].text in at_words)

    list_words = and_words | {"-", "\u2013"} | {
        words[0] for words in _conn_surfaces(spec, "to", _RANGE_TO)
        if len(words) == 1}

    def _closes_a_list(number):
        # "19 и 20 веков", "18-19 веков": the last number of a list or a range
        # of ordinals.
        k = number.index - 1
        if k >= 0 and tokens[k].text in list_words:
            k -= 1
        return k >= 0 and tokens[k].is_number

    def _reads_as_count(number, value, surface):
        # of a century or millennium.  "XXI", "XIXe", "ika-21" and "21." are
        # ordinals.  Above one, only a plural that is no singular form counts:
        # "2 века" and "4 century" are also how an ordinal is written.
        written = text[number.char_start:number.char_end]
        before = text[:number.char_start]
        if (re.fullmatch(_ROMAN_ORDINAL, written)
                # "19/20 веков" is two centuries named, not a fraction of one
                or re.fullmatch(r"\d+/\d+", written) or before.endswith("/")
                or text[number.char_end:][:1] == "/"
                or any(c.isdigit() for c in written)
                and any(c.isalpha() for c in written)
                or before.endswith("-") and before[-2:-1].isalpha()
                or written.endswith(".")
                or text[number.char_end:][:1] == "."):
            return False
        if value <= 1 or not value.is_integer():
            return True
        return surface in plurals and not _closes_a_list(number)

    parts = []
    in_words = _words("in", "offset_lead")
    before_after = _words("before", "after")

    i = 0
    while i < n:
        j = i
        count = None
        count_tok = None
        frac_lead = False
        article_one = None
        # A Semitic dual-noun unit fuses "two" with the unit into one token (Arabic ساعتان, Hebrew שעתיים):
        # handle it up front as 2 x unit; a trailing "... and a half" still attaches.
        dual = spec.dual_units.get(tokens[i].text)
        if dual is not None and dual in _DUR_UNIT_SECONDS:
            count = 2.0
            end = i + 1
            add2, end2 = _read_additive(end)
            if add2 is not None:
                count += add2
                end = end2
            parts.append(_Length(i, end, dual, count))
            consumed.update(range(i, end))
            i = end
            continue
        # A head-initial noun phrase puts the count after its unit (Swahili "siku tano" = five days).
        # Handled up front, gated on the locale convention so a count-first language cannot parse "days 5".
        if spec.conventions.duration_count_follows_unit:
            kind = _unit_of(tokens[i])
            if (kind is not None and i + 1 < n
                    and tokens[i + 1].is_number
                    and tokens[i + 1].value is not None
                    and not (kind in calendar_months
                             and _written_year(kind, tokens[i + 1],
                                               tokens[i]))):
                try:
                    count = float(tokens[i + 1].value)
                except (TypeError, ValueError, OverflowError):
                    count = None
                if count is not None:
                    end = i + 2
                    add2, end2 = _read_additive(end)
                    if add2 is not None:
                        count += add2
                        end = end2
                    parts.append(_Length(i, end, kind, count))
                    consumed.update(range(i, end))
                    i = end
                    continue
        # a unit surface that is also a noun the indefinite article takes
        # ("en timer", the device) is that noun, not a count of one
        if (j + 1 < n
                and text[tokens[j].char_start:tokens[j].char_end].lower()
                in indef
                and tokens[j + 1].text in article_nouns):
            i += 1
            continue
        # A leading article: "a day" -> count 1; "a couple of days" -> skip it. numtag reads no number in a
        # quantifier, so there the quantifier is the count and the article before it skips too.
        # A definite article, "day" and a day number ("no dia 5 de dezembro") name a date, so it skips there.
        if tokens[j].text in articles:
            if j + 1 < n and (tokens[j + 1].is_number
                              or (tokens[j].text not in spec.quantifiers
                                  and j + 2 < n
                                  and _unit_of(tokens[j + 1]) == "day"
                                  and tokens[j + 2].text[:1].isdigit())
                              or tokens[j + 1].text in fracs
                              or (tokens[j + 1].text in spec.quantifiers
                                  and spec.lang in NUMTAG_LANGS)):
                j += 1
            else:
                article_one = tokens[j].text
                count, j = 1.0, j + 1
        if count is None and j < n:
            # a thousand-scale count ("mil e quinhentos dias" = 1500 days) --
            # composed here because the fold withholds the scale word (below).
            scaled = _read_scale(j)
            if scaled is not None:
                count, j = scaled
            elif tokens[j].ordinal:
                # an ordinal names WHICH unit, not how many: "the second
                # week" is one week of a series, never fourteen days.
                j += 1
            elif (_is_military_time(tokens[j])
                  and not (j + 1 < n and (
                      _unit_of(tokens[j + 1]) in ("minute", "second")
                      or _unit_of(tokens[j + 1]) == "hour" and j
                      and tokens[j - 1].text in in_words))):
                # a leading zero marks a clock ("0600 hours", "zero six
                # hundred hours"), never a count of hours
                j += 1
            elif tokens[j].is_number:
                # A digit run hundreds of characters long overflows float(); such a count names no real length,
                # so treat the token as non-numeric and scan on.
                try:
                    count, count_tok = float(tokens[j].value), tokens[j]
                    compound = _spaced_compound(tokens, j, text, spec)
                    j += 1
                    if compound is not None:
                        count, j = float(compound), j + 2
                except OverflowError:
                    count, j = None, i + 1
                # a fraction word right after the count multiplies it: "three
                # quarters (of an hour)", "eine viertel stunde" (a quarter hour)
                if count is not None and j < n and tokens[j].text in fracs:
                    if _hour_before_fraction(count_tok, tokens[j]):
                        i = j
                        continue
                    count, j = count * fracs[tokens[j].text], j + 1
            elif tokens[j].text in fracs:
                if _of_a_clock(j):
                    i = j + 1
                    continue
                count, j, frac_lead = fracs[tokens[j].text], j + 1, True
            elif tokens[j].text in spec.quantifiers:
                article_one = tokens[j].text
                count, j = spec.quantifiers[tokens[j].text], j + 1
            elif (_unit_of(tokens[j]) is not None
                  and _read_additive(j + 1)[0] is not None):
                # A bare unit with no count before the trailing "... and a half" idiom implies a count of one
                # (Czech "hodinu a půl"). Peeked, not assumed; ``j`` stays at the unit for the unit-match branch below.
                count = 1.0
        if count is None:
            i = max(i + 1, j)
            continue
        counted = count
        # "one and a half hours": the fraction precedes the unit.
        add, end = _read_additive(j)
        if add is not None:
            # the number is a clock hour: "halv tre og en halv time"
            if (count_tok is not None and end < n and follows_clock_minutes(
                    tokens, count_tok.index, end, spec.lang)):
                i = j
                continue
            count, j = count + add, end
        adjacent = j
        while j < n and tokens[j].text in filler:
            j += 1
        # The article starts a count of its own: in nb "klokka 17 et kvarter" and "klokka to i et kvarter" the number
        # is the hour, and so in it "alle 17 di un'ora". A fraction of the unit is no hour: "a 5/4 di un'ora".
        between = {t.text for t in tokens[adjacent:j]}
        if (count_tok is not None and not 0 < counted < 1
                and between & indef
                and not (between & parts_words and _is_fraction(
                    text[count_tok.char_start:tokens[adjacent - 1].char_end]))
                and (_ends_a_clock(count_tok)
                     or follows_clock_word(tokens, count_tok.index, spec.lang))):
            i = adjacent
            continue
        # "at 9 the day before": the number is a clock and the rest a day word
        if (count_tok is not None and not frac_lead and j > adjacent
                and tokens[adjacent].text in definite
                and j + 1 < n and _unit_of(tokens[j]) == "day"
                and tokens[j + 1].text in before_after):
            i = j + 1
            continue
        # "half of a hundred days" = 0.5 * 100: a leading fraction may scale an explicit count across the
        # "of a" filler. Guarded so "a hundred days" and "half a day" are untouched.
        if frac_lead and j < n:
            scaled = _read_scale(j)
            if scaled is not None:
                count *= scaled[0]
                j = scaled[1]
                while j < n and tokens[j].text in filler:
                    j += 1
            elif (tokens[j].is_number and tokens[j].value is not None
                  and not (j + 1 < n and tokens[j + 1].text in year_forms
                           and _written_year(_unit_of(tokens[j + 1]),
                                             tokens[j], tokens[j + 1]))):
                try:
                    count *= float(tokens[j].value)
                    j += 1
                except OverflowError:
                    pass
                while j < n and tokens[j].text in filler:
                    j += 1
        if j < n and _unit_of(tokens[j]) is not None:
            unit = _unit_of(tokens[j])
            end = j + 1
            # "an hour and a half": the fraction trails the unit.
            add2, end2 = _read_additive(end)
            if add2 is not None:
                count += add2
                end = end2
            # A calendar unit counts only a plain cardinal right before it: "the month", "o dia 5 do mês",
            # "a third of a year" and "2 hours a month" name a date, a part or a rate. A fraction of a year must be
            # whole months; otherwise the unit stays unread and the text names no length.
            if unit in calendar_months and not (
                    (j == adjacent or frac_lead)
                    and not _written_year(unit, count_tok, tokens[j])
                    and not _weekday_by_a_clock(
                        j, i if count_tok is None else count_tok.index)
                    and (article_one is None
                         or article_one in spec.quantifiers
                         and i - 1 not in consumed
                         and (i == 0 or tokens[i - 1].text not in of_words))
                    and (unit == "month"
                         or float(count * calendar_months[unit]).is_integer())
                    and not (unit in _DUR_ORDINAL_PRONE
                             and (article_one in definite
                                  or count_tok is not None
                                  and not _reads_as_count(
                                      count_tok, counted, tokens[j].text)))):
                i += 1
                continue
            if unit == "hour" and count_tok is not None and _clock_reads(
                    count_tok.index, j):
                clock_read = True
                i = j + 1
                continue
            if tokens[j].text in minute_nouns and _clock_minutes(i, j):
                i += 1
                continue
            if article_one in definite:
                # "the day after tomorrow" names a day
                if not (unit == "day" and end < n
                        and tokens[end].text in before_after
                        or unit == "week" and _names_a_week(i, j)):
                    definite_reads.append(_Length(i, end, unit, count))
            else:
                parts.append(_Length(i, end, unit, count))
                consumed.update(range(i, end))
            i = end
            continue
        i += 1

    if not parts and not clock_read:
        parts = definite_reads
        for part in parts:
            consumed.update(range(part.start, part.end))
    if not parts:
        return None
    # A range whose ends each carry a unit ("8 days to 15 days") reads as its upper bound; the two lengths
    # are not added. Both ends must be fixed or both calendar, joined by one range-``to`` word
    # (or an "and" word behind a one-word "between").
    to_words = {words[0] for words in _conn_surfaces(spec, "to", _RANGE_TO)
                if len(words) == 1}
    between = {words[0] for words in
               _conn_surfaces(spec, "between", _RANGE_BETWEEN)
               if len(words) == 1}
    for k in range(len(parts) - 1):
        first, second = parts[k], parts[k + 1]
        s1, e1, s2, e2 = first.start, first.end, second.start, second.end
        joins = to_words | and_words if s1 > 0 and \
            tokens[s1 - 1].text in between else to_words
        # the word may also open the second length, read as its article
        # (pt "de 6 horas a 8 horas")
        joined = (s2 == e1 + 1 or s2 == e1 and e2 - s2 > 2) \
            and tokens[e1].text in joins
        if not (joined and (first.unit in calendar_months)
                == (second.unit in calendar_months)):
            continue
        low = k if (first.count * _unit_size(first.unit)
                    <= second.count * _unit_size(second.unit)) else k + 1
        parts[k + 1] = second._replace(joined=True)
        parts[low] = parts[low]._replace(count=0.0)
        consumed.add(e1)
    year_cues = set(spec.months) | set(spec.seasons) | year_forms | _words("in")
    before_a_year = (of_words | definite) - year_cues  # it "nel" is an article and an "in" word

    def _year_of_a_date(at):
        # "marzo de 2027 hasta 3000 horas", "en el 2027 hasta 3000 horas"
        at -= 1
        while at >= 0 and tokens[at].text in before_a_year:
            at -= 1
        return at >= 0 and tokens[at].text in year_cues

    # A duration range ("3 to 5 days") reads as its upper bound, since the return type is one
    # ``timedelta``; the lower bound and its separator are folded in, not left in the remainder.
    for k in range(1, n - 1):
        low, high = tokens[k - 1], tokens[k + 1]
        if k - 1 in consumed or not low.is_number or k + 1 not in consumed:
            continue
        if k not in consumed and tokens[k].text in _RANGE_TO:
            consumed.update((k - 1, k))
            parts = [p._replace(start=k - 1) if p.start == k + 1 else p
                     for p in parts]
            continue
        # a lower bound that alone would read as a year; "2027 a las 21 horas" is no range
        led = k > 1 and tokens[k - 2].text in between
        if (tokens[k].text in (to_words | and_words if led else to_words)
                and high.is_number and 1000 <= low.value < high.value
                and not _year_of_a_date(k - 1)):
            first = k - 2 if led else k - 1
            consumed.update(range(first, k + 1))
            # pt "de 2000 a 3000 horas": "a" also opens the second length, as its article
            parts = [p._replace(start=first) if p.start in (k, k + 1) else p
                     for p in parts]
    rate, periods = _rate_parts(tokens, parts, text, spec)
    for k in rate:
        consumed.difference_update(range(parts[k].start, parts[k].end))
    parts = [p for k, p in enumerate(parts) if k not in rate]
    if not parts:
        return None
    # A connective "and" bridging two consumed components ("two hours and fifteen minutes") is folded in.
    for k in range(1, n - 1):
        if (k not in consumed and tokens[k].text in and_words
                and k - 1 in consumed and k + 1 in consumed):
            consumed.add(k)
    # A duration-marking preposition directly before the duration ("for 90 minutes") is glue: fold it in.
    # It reuses the ``recur_for`` vocabulary and must sit immediately before the earliest consumed token
    # ("meet for lunch in 90 minutes" stays in the remainder). "in" is excluded: it marks an offset.
    # nl "voor 7 uur" is also "before 7 o'clock", so its "voor" stays out.
    marked = False
    if consumed:
        start = min(consumed)
        clock = any(tokens[i].text in spec.connectors.get("oclock", ())
                    for i in consumed)
        for words in _conn_surfaces(spec, "recur_for", ("for",)):
            wlen = len(words)
            if clock and words in _conn_surfaces(spec, "before", ()):
                continue
            if wlen and start - wlen >= 0 and [
                    tokens[start - wlen + m].text.lower()
                    for m in range(wlen)] == words:
                consumed.update(range(start - wlen, start))
                marked = True
                break
        # fr "d'une heure": an elided "de" belongs to the length
        if not marked and start and tokens[start - 1].text in of_words \
                and tokens[start - 1].char_end is not None \
                and text[tokens[start - 1].char_end:][:1] in ("'", "\u2019"):
            consumed.add(start - 1)
        # es "reunión de dos horas": the "de" between a noun and its length
        # belongs to the length; left behind it makes "reunión de mañana".
        of_bare = spec.connectors.get("of_bare", ())
        if not marked and start >= 2 and tokens[start - 1].text in of_bare:
            owner = tokens[start - 2]
            if not owner.is_number and owner.text not in spec.directions \
                    and not any(owner.text in spec.connectors.get(name, ())
                                for name in _LENGTH_OWNER_BLOCK):
                consumed.add(start - 1)
    # A stranded calendar-grain unit means the phrase names a length this function cannot express whole,
    # so refuse the entire compound ("3 months and 2 days" -> None), not just its fixed-width part.
    # A unit after a count or an article ("3 days into the month") blocks the reading;
    # "dieses Jahr" beside "acht Tage" does not.
    count_words = articles | fracs.keys() | {
        s for s, v in spec.quantifiers.items() if v == 1.0}
    for tok in tokens:
        if tok.index in consumed or tok.index in periods:
            continue
        kind = spec.units.get(tok.text)
        if kind is not None and kind not in _DUR_UNIT_SECONDS:
            prev = tokens[tok.index - 1] if tok.index else None
            if prev is None or prev.is_number or prev.text in count_words:
                return None
    if _is_bare_century(tokens, parts, consumed, marked, spec, definite, text):
        return None
    return tokens, parts, consumed, marked


def _is_bare_century(tokens, parts, consumed, marked, spec, definite,
                     text) -> bool:
    """"a century egg", "he scored a century": one article and a century or a
    millennium, with other words around and nothing that marks a length. It
    is one with a marker ("for a century", "a century ago"), alone, or with a
    fraction or another length ("half a century").
    """
    if len(parts) != 1 or marked:
        return False
    part = parts[0]
    if part.unit not in _DUR_ORDINAL_PRONE or part.count > 1:
        return False
    # the word as written: the normaliser may turn an article into "1"
    head = tokens[part.start]
    first = text[head.char_start:head.char_end].lower().split()[0]
    articles = spec.connectors.get("indef") or _article_words(spec)
    led_by_definite = first in definite or (
        part.start and tokens[part.start - 1].text in definite)
    if not (led_by_definite or part.count == 1 and first in articles):
        return False
    if all(t.index in consumed or not any(c.isalnum() for c in t.text)
           for t in tokens):
        return False
    words = [t.text for t in tokens]
    # "hace un siglo", "dentro de un siglo", "un século atrás"
    before = part.start - 1
    if before > 0 and words[before] in spec.connectors.get("of", ()):
        before -= 1
    if (before >= 0 and words[before] in spec.directions
            or part.end < len(words) and words[part.end] in spec.directions):
        return False
    for names, at_end in ((("ago", "in", "offset_lead", "since", "during"), False),
                          (("ago", "offset_after"), True)):
        for name in names:
            for marker in _conn_surfaces(spec, name, ()):
                size = len(marker)
                at = part.end if at_end else part.start - size
                if size and at >= 0 and words[at:at + size] == marker:
                    return False
    return True


@dataclass(frozen=True)
class TimeMention:
    """One temporal mention inside a longer text.

    ``span`` and ``token_span`` are half-open.  ``char_span`` is half-open and
    indexes the original text, from the tokenizer's offsets; it is ``None``
    only when every token was engine-synthesised.  ``confidence`` is a
    deterministic score in ``(0, 1]``, not a probability.  ``confidence`` and
    ``reasons`` (the :class:`~chronologia.Reason` values of the readings the
    mention is built from) are left out of equality.
    """
    span: DateSpan
    text: str
    token_span: Tuple[int, int]
    char_span: Optional[Tuple[int, int]] = None
    confidence: float = field(default=1.0, compare=False)
    reasons: frozenset = field(default=frozenset(), compare=False)


def extract_timespans(
        text: str,
        lang: str = "en",
        anchor: Optional[datetime] = None,
        scale: Optional[str] = None,
        *,
        refuse: frozenset = frozenset(),
) -> List[TimeMention]:
    """Every non-overlapping temporal mention in ``text``, in reading order.

    ``refuse``: a set of :class:`~chronologia.Reason`; no mention is read from a
    reading with one of them.  A non-``str`` ``text`` raises :class:`TypeError`;
    text with no mention gives an empty list.
    """
    require_text(text, "extract_timespans")
    lang = resolve_tag(lang)
    token = _refused.set(frozenset(refuse))
    apart = _period_stays_apart.set(True)
    try:
        return _timespans(text, lang, anchor, scale, frozenset(refuse))
    finally:
        _period_stays_apart.reset(apart)
        _refused.reset(token)


def _timespans(text, lang, anchor, scale, refuse) -> List[TimeMention]:
    """The body of :func:`extract_timespans`, with ``refuse`` in force."""
    from chronologia.extract.confidence import score_candidates

    engine = _timespan_engine(lang)
    scale_mode = _resolve_scale_mode(lang, scale)
    anchor = anchor or datetime.now()
    if isinstance(anchor, datetime):
        anchor = anchor.replace(tzinfo=None)
    spec = engine.spec
    raw = pretokens(text, spec)
    tokens = fold_tokens(raw, spec, text)

    counts = ordinal_counts(tokens, spec, anchor)

    def crosses_a_count(match):
        """"the friday after next, monday is off": no "next monday"."""
        return any(count.span[0] < match.span[0] < count.span[1] < match.span[1]
                   for count, _ in counts)

    def veto(match):
        return (crosses_a_count(match)
                or _refused_reason_veto(tokens, match, spec)
                or _greeting_veto(tokens, match, spec)
                or _month_noun_veto(tokens, match, spec)
                or _minute_noun_veto(tokens, match, spec)
                or _relday_daypart_homograph_veto(tokens, match, spec)
                or _bare_part_of_day_veto(
                    tokens, match, spec,
                    ends_clock_range(tokens, match.span[0], spec)))

    scored = list(score_candidates(
        engine.matcher.match(tokens, veto, _reason_flag(tokens, spec)),
        lambda m: engine.resolver.resolve(m, anchor, scale_mode), engine.spec,
        tokens))
    scored.sort(key=lambda sc: sc.match.span[0])
    confidence_of = {id(sc.match): sc.confidence for sc in scored}
    pairs = [(sc.match, sc.resolution) for sc in scored]
    resolved = []
    for match, res in _count_from_dates(tokens, pairs, engine, anchor, text,
                                        scale_mode):
        lo, hi = match.span
        if id(match) in confidence_of or _weekday_after_next(
                tokens[lo:hi], spec, anchor) is None:
            resolved.append((match, res))
        else:
            # "friday after next may work for me": extract_timespan reads it
            resolved += [pair for pair in pairs if lo <= pair[0].span[0] < hi]
    moved = {id(match): match.span for match, _ in resolved
             if id(match) not in confidence_of}
    for key, (lo, hi) in moved.items():
        # a match of more words is as sure as the weakest match in it
        confidence_of[key] = min((sc.confidence for sc in scored
                                  if lo <= sc.match.span[0] < hi), default=1.0)
    if counts:
        counted = {i for match, _ in counts for i in range(*match.span)}
        resolved = [pair for pair in resolved
                    if counted.isdisjoint(range(*pair[0].span))]
        resolved += [pair for pair in counts if pair[1] is not None]
        resolved.sort(key=lambda pair: pair[0].span[0])
        for match, _ in counts:
            # a count is as sure as the weakest match in its words
            confidence_of[id(match)] = min(
                (sc.confidence for sc in scored
                 if match.span[0] <= sc.match.span[0] < match.span[1]),
                default=1.0)

    # Group matches into clusters of mutually adjacent matches, using the adjacency of
    # :func:`~chronologia.extract.timespan._compose`: glue tokens link them, a clause break (comma,
    # "and", "or", "then", an unrelated word) starts a new cluster. Each multi-match cluster goes
    # through :func:`extract_timespan` over its char extent, so composition is identical to the single-span edge.
    def read_cut(cut, start):
        with clock_joins_at(t.char_start - start for t in tokens if t.joins_clock):
            return extract_timespan(cut, lang, anchor, scale=scale,
                                    refuse=refuse)

    def read_span(start, end):
        return read_cut(text[start:end], start)

    clusters, joined_spans = _join_evenings_apart(
        *_join_days_apart(
            _cluster_resolved(resolved, tokens, engine.spec, text, moved),
            tokens, raw, text, engine, anchor, read_span),
        tokens, engine.spec, read_span)

    cues = set().union(*_holiday_cues(engine.spec)[:2])
    out: List[Tuple[Tuple[int, int], DateSpan, float]] = []
    for ci, cluster in enumerate(clusters):
        cluster = without_range_ends(cluster, tokens, engine.spec)
        if len(cluster) == 1:
            match, res = cluster[0]
            res = _lone_spoken_hour(res, match, anchor, engine.spec, tokens,
                                    [m for m, _ in resolved], text)
            span = _since_month(match, res.value, tokens, engine, anchor,
                                scale_mode)
            out.append((match.span, span, confidence_of[id(match)]))
            continue
        lo_tok = min(m.span[0] for m, _ in cluster)
        hi_tok = max(m.span[1] for m, _ in cluster)
        start_char = tokens[lo_tok].char_start
        if (lo_tok and not tokens[lo_tok].break_before
                and any(id(m) in moved for m, _ in cluster)
                and tokens[lo_tok - 1].text in cues):
            # the preposition makes the holiday a date: fr "à noël deux jours avant à midi"
            start_char = tokens[lo_tok - 1].char_start
        elif (engine.spec.homograph_month_no_cues
              and tokens[lo_tok].text in engine.spec.homograph_months):
            # its cue stands in front: ro "luna mai seara", but da "ring til August kl 8"
            start_char = tokens[max(lo_tok - 2, out[-1][0][1] if out else 0)].char_start
        conf = min(confidence_of[id(m)] for m, _ in cluster)
        if ci in joined_spans:
            out.append(((lo_tok, hi_tok), joined_spans[ci], conf))
            continue
        if ci + 1 < len(clusters):
            nxt_lo = min(m.span[0] for m, _ in clusters[ci + 1])
            boundary = tokens[nxt_lo].char_start
        else:
            boundary = None
        if boundary is None:
            boundary = len(text)
        # The last token of the cluster usually carries the char extent; an engine-synthesised token
        # (pt "meio-dia" folding to ``meiodia``) leaves ``char_end`` as None. Walk back to the nearest
        # token that has one; ``boundary`` is the upper bound for the offset-less tail.
        if tokens[hi_tok - 1].char_end is not None:
            end_char = tokens[hi_tok - 1].char_end
        elif any(tokens[idx].char_end is None
                 for idx in range(lo_tok, hi_tok)):
            end_char = boundary
        else:
            end_char = None
            for idx in range(hi_tok - 1, lo_tok - 1, -1):
                if tokens[idx].char_end is not None:
                    end_char = tokens[idx].char_end
                    break
        if start_char is None or end_char is None:
            # no character offsets at all -- fall back to the uncomposed matches
            for m, r in cluster:
                out.append((m.span, r.value, confidence_of[id(m)]))
            continue
        # compose over the cluster's own extent only, so a trailing connector ("then", "and") is not pulled in
        slice_text = text[start_char:end_char]
        behind = tokens[hi_tok] if hi_tok < len(tokens) else None
        words = _postposition_at(tokens, hi_tok, engine.spec)
        if words:  # tr "saat 9'da bu akşam hariç" names no evening of the clock
            slice_text = text[start_char:tokens[hi_tok + words - 1].char_end]
        elif (behind and engine.spec.rel_markers.get(behind.text, 0) < 0
                and not behind.break_before and behind.char_end is not None
                and max(cluster, key=lambda c: c[0].span)[0].construction
                == "daypart_ref"):
            # "last" behind a night gives it a day of its own: ro "la ora 7
            # vineri noaptea trecută"
            slice_text = text[start_char:behind.char_end]
        goes_on = _clause_goes_on.set(
            not _closes_clause(tokens, hi_tok, engine.spec))
        try:
            result = read_cut(slice_text, start_char)
        finally:
            _clause_goes_on.reset(goes_on)
        if result is None:
            # composition declined (e.g. daypart/clock meridiem contradiction): keep the matches uncomposed
            for m, r in cluster:
                out.append((m.span, r.value, confidence_of[id(m)]))
            continue
        consumed_end = max(start_char + len(slice_text) - len(result.remainder),
                            end_char)
        span, consumed_end = _extend_cluster_for_duration(
            result.span, text, consumed_end, boundary, engine)
        hi = hi_tok
        for idx in range(hi_tok, len(tokens)):
            if tokens[idx].char_start is not None and tokens[idx].char_start < consumed_end:
                hi = idx + 1
            else:
                break
        out.append(((lo_tok, hi), span, conf))

    # A list of ordinals sharing one trailing scope ("the 2nd, 4th and 6th of July") names one date per
    # ordinal. The matcher binds only the last, so re-resolve each earlier bare ordinal against the same scope.
    out.extend(_distribute_shared_scope(scored, tokens, engine, anchor))
    out.sort(key=lambda e: e[0][0])

    # A "from A to B" / "between A and B" pair of mentions is one range span: collapse adjacent mentions
    # the single-span range detector accepts ("monday and wednesday" stays two).
    out = _merge_ranges(out, tokens, raw, text, engine, anchor,
                        joined_spans.values())

    # Drop a mention governed by a leading negation or exclusion ("not tomorrow", "any day but Friday");
    # the residue is the text since the previous mention, so a bound ("not before Monday") stays.
    # The word must govern the mention too: "do not forget the meeting tomorrow" names tomorrow.
    kept = []
    prev_end = 0
    for (lo, hi), value, conf in out:
        cs = _char_span(tokens, lo, hi)
        start = cs[0] if cs else None
        if (start is not None
                and _exclusion_vetoes(text[prev_end:start], engine.spec)
                and _exclusion_governing_veto(
                    tokens, set(range(_excluded_start(
                        text, tokens, lo, cs, engine, anchor), hi)),
                    text, engine.spec)):
            if cs:
                prev_end = cs[1]
            continue
        if cs:
            prev_end = cs[1]
        kept.append(((lo, hi), value, conf))

    mentions = []
    for (lo, hi), value, conf in kept:
        cs = _char_span(tokens, lo, hi)
        # a folded number token carries its digits, so the surface comes from
        # the utterance whenever the tokenizer recorded where the words were
        surface = text[cs[0]:cs[1]] if cs else " ".join(t.raw for t in tokens[lo:hi])
        reasons = frozenset().union(*(sc.match.reasons for sc in scored
                                      if lo <= sc.match.span[0]
                                      and sc.match.span[1] <= hi))
        mentions.append(TimeMention(value, surface, (lo, hi), cs, conf,
                                    reasons))
    return mentions


def _excluded_start(text, tokens, lo, extent, engine, anchor):
    """The first token of the range that the mention at ``lo`` ends, or ``lo``:
    "except | between 12 and | 2 pm".  The range opens behind the last
    exclusion word, where a lead such as fr "du" is trusted."""
    spec = engine.spec
    last = max((t.char_start for t in tokens[:lo] if t.char_start is not None
                and t.text in spec.exclusion_triggers), default=-1)
    got = _extract_range(text, tuple(
        t for t in pretokens(text, spec)
        if t.char_start is not None and t.char_end is not None
        and last < t.char_start and t.char_end <= extent[1]), engine, anchor)
    if got is None or not got[2][0] < extent[0] < got[2][1]:
        return lo
    return next(i for i, t in enumerate(tokens)
                if t.char_start is not None and t.char_start >= got[2][0])


def _merge_ranges(out, tokens, raw, text, engine, anchor, joined_spans=()):
    """Collapse each adjacent mention pair the single-span range detector reads as one
    "from A to B" / "between A and B" span into a single range mention.

    A slice the range detector rejects (an "and"/"or" list) leaves both mentions.
    A merged pair consumes both ends, so a range never chains into a third mention.
    ``joined_spans`` are the spans of clocks that already have their day or their
    evening, and a range opens there: fr "à 8 heures au cinéma ce soir et à 9
    heures demain" is no range from 08:00 to 09:00.  ``raw`` are the tokens of
    ``text`` before the number fold.
    """
    if not out:
        return out
    spec = engine.spec
    # leads that open a range, longest first, ``between`` before ``from`` so a
    # between-led "and" is reachable; both are matched as whole token runs.
    leads = (_conn_surfaces(spec, "between", _RANGE_BETWEEN)
             + _conn_surfaces(spec, "from", _RANGE_FROM))

    def _lead_start(a_lo):
        # the token index at which a ``from``/``between`` connector immediately
        # preceding mention ``a_lo`` begins, or ``a_lo`` when there is none.
        for words in leads:
            k = len(words)
            if a_lo - k >= 0 \
                    and [t.text for t in tokens[a_lo - k:a_lo]] == words:
                return a_lo - k
        return a_lo

    def _slice(cs, ce):
        return tuple(t for t in raw
                     if t.char_start is not None and t.char_end is not None
                     and t.char_start >= cs and t.char_end <= ce)

    out, clocks = _clocks_with_day(out, tokens, raw, leads, text, engine,
                                   anchor)
    merged = []
    i = 0
    while i < len(out):
        # a range that has its day is complete; one without a day can take
        # the day before it ("tomorrow i have a meeting from 6 to 8 pm")
        if i + 1 < len(out) and out[i][0] not in clocks \
                and not clocks.get(out[i + 1][0]):
            (a_lo, a_hi), a_span, a_conf = out[i]
            (b_lo, b_hi), _, b_conf = out[i + 1]
            lead_lo = _lead_start(a_lo)
            cs = tokens[lead_lo].char_start
            ce = tokens[b_hi - 1].char_end
            # A sentence-final period between the mentions (dropped from the tokens in ordinal_dot locales like
            # de/ru) means two independent clauses, never a range. See ``_sentence_period_between``.
            boundary = (a_hi > 0 and b_lo < len(tokens)
                        and _sentence_period_between(tokens, a_hi - 1, b_lo, text))
            if cs is not None and ce is not None and not boundary:
                # after "since" the range has begun, as the whole text reads
                # it: "since january until march" said in June is this year's
                since_lo = _since_marker_before(a_lo, tokens, spec)
                since_cs = None if since_lo is None \
                    else tokens[since_lo].char_start
                # "friday evening | to sunday evening | next week"
                whole = None
                week = out[i + 2] if i + 2 < len(out) else None
                # it "da" is "since" and "from"
                if (week and (since_lo is None or lead_lo < a_lo)
                        and week[1].end - week[1].start == timedelta(days=7)
                        and not any(t.break_before
                                    for t in tokens[b_hi:week[0][0] + 1])):
                    week_ce = tokens[week[0][1] - 1].char_end
                    whole = week_ce and _extract_range(
                        text, _slice(cs, week_ce), engine, anchor)
                    if whole and (whole[2][1] != week_ce
                                  or a_span in joined_spans
                                  and whole[0].start != a_span.start):
                        whole = None
                more_words = _more_words_behind.set(
                    b_hi < len(tokens) and not tokens[b_hi].break_before
                    and tokens[b_hi].text not in spec.connectors.get("and", ()))
                try:
                    got = whole or _extract_range(
                        text, _slice(cs if since_cs is None else since_cs, ce),
                        engine, anchor)
                finally:
                    _more_words_behind.reset(more_words)
                if whole:
                    b_hi, i = week[0][1], i + 1
                elif got is not None and since_cs is not None:
                    part = text[since_cs:ce]
                    back = _extract_directional_range(
                        part, engine.tokenize(part), engine, anchor)
                    if back is not None and not back[1]:
                        got = back
                if got is not None and (a_span not in joined_spans
                                        or got[0].start == a_span.start):
                    conf = min(a_conf, b_conf)
                    # "on friday | the shop is open | from 9 am to 6 pm"
                    day_cs = (tokens[merged[-1][0][0]].char_start
                              if merged and _is_sub_day(got[0]) else None)
                    if day_cs is not None:
                        # the words before the day can exclude it
                        front = (tokens[merged[-2][0][1]].char_start or 0
                                 if len(merged) > 1 else 0)
                        dated = _extract_range(text, _slice(front, ce),
                                               engine, anchor)
                        # the same clocks, and not another range of the text
                        # (fr "lundi de 9h à 11h et mardi de 14h à 16h")
                        if (dated is not None and dated[2][0] <= day_cs
                                and dated[2][1] >= got[2][1]
                                and dated[0].end - dated[0].start
                                == got[0].end - got[0].start):
                            got, (lead_lo, _), conf = (
                                dated, merged[-1][0], min(conf, merged[-1][2]))
                            merged.pop()
                    merged.append(((lead_lo, b_hi), got[0], conf))
                    i += 2
                    continue
        merged.append(out[i])
        i += 1
    return merged


def _clocks_with_day(out, tokens, raw, leads, text, engine, anchor):
    """Join each "from 8 to 10" with the mentions that it holds or touches;
    return the mentions, and for the extent of each joined one whether the
    range has a day.

    A bare hour is no mention, so "from 8 to 10 tomorrow" arrives as "tomorrow".
    The range reader gets the words of the clause: the word in front and the
    words behind say whether the numbers count something ("from 10 to 12
    people", es "niños de 3 a 6").

    A range takes a day of its own clause only, and a clause ends at a break or
    an "and" in front of the next range's day.  A mention that is joined
    already, or that is a part of a day, is not free.
    """
    spec = engine.spec
    fill = {w for key in ("at", "article")
            for w in spec.connectors.get(key, ())}
    to = _conn_surfaces(spec, "to", _RANGE_TO)
    ands = _conn_surfaces(spec, "and", _RANGE_AND)
    joined, starts = {}, []
    for at in range(len(tokens)):
        k = _match_conn_at(tokens, at, leads)
        hour = k and next((t for t in tokens[at + k:] if t.text not in fill),
                          None)
        if hour and tokens[at].char_start is not None \
                and hour.char_start is not None \
                and (hour.is_number or hour.text in spec.clock_landmarks):
            starts.append((at, hour))
    written = [t for t in raw if None not in (t.char_start, t.char_end)]
    begins = [t.char_start for t in written]
    out, past = list(out), 0        # ``past``: the mentions before the word
    for n, (at, hour) in enumerate(starts):
        while past < len(out) and out[past][0][1] <= at:
            past += 1
        if past < len(out) and out[past][0][0] < at:
            continue        # the word is inside a mention
        # the mention that touches the range is read with it
        near = out[past - 1] if (past and out[past - 1][0][1] == at
                                 and out[past - 1][0] not in joined) else None
        if not near and past == len(out):
            continue
        before = out[past - 2] if near and past > 1 else None
        joint = [t.text for t in tokens[before[0][1]:near[0][0]]] \
            if before else None
        if joint in to or joint in ands and any(
                _match_conn_at(tokens, before[0][0] - len(w), [w])
                for w in _conn_surfaces(spec, "between", _RANGE_BETWEEN)):
            if not _is_sub_day(near[1]):
                continue    # "from monday to friday from 9 to 5"
            near = None     # "from 9 am to 12 pm on monday, from 2 to 5"
        hi = len(tokens)
        if n + 1 < len(starts):
            hi = starts[n + 1][0]
            # "8 to 10 and friday from 2 to 4": friday goes with the next range
            q = past
            while q < len(out) and out[q][0][1] < hi:
                q += 1
            ahead = out[q][0][0] if q < len(out) and out[q][0][1] == hi else hi
            while tokens[ahead - 1].text in fill:
                ahead -= 1
            if [tokens[ahead - 1].text] in ands:
                hi = ahead - 1
            elif ahead < hi and (near or tokens[ahead].break_before):
                hi = ahead
        begin = near[0][0] if near else at
        if (begin == at > 0 and not tokens[at].break_before
                and [tokens[at - 1].text] not in ands
                and (not past or out[past - 1][0][1] < at)):
            begin -= 1
        cs, ce = tokens[begin].char_start, tokens[hi - 1].char_end
        if cs is None or ce is None:
            continue
        words = tuple(
            t for t in written[bisect_left(begins, cs):bisect_left(begins, ce)]
            if t.char_end <= ce)
        got = _extract_range(text, words, engine, anchor)
        if got is None or not all(_is_sub_day(b.span) for b in got[3:5]) \
                or got[2][0] > hour.char_start:
            continue
        first, last = got[2]
        if first >= tokens[at].char_start:
            if near and _is_sub_day(near[1]):
                continue    # "tonight from 7 to 9 pm" is read as a pair below
            begin = at
        # "12 people tomorrow": the range must hold no unread word but articles
        outside = render_remainder(text, [
            t for t in words if t.char_end <= first or t.char_start >= last])
        if not fill.issuperset(Counter(got[1].lower().split())
                               - Counter(outside.lower().split())):
            continue
        end = hi
        while (tokens[end - 1].char_start or 0) >= last:
            end -= 1
        first_held = past - 1 if near and begin < at else past
        stop = first_held
        while stop < len(out) and out[stop][0][0] < end:
            stop += 1
        held = out[first_held:stop]
        if not held or held[-1][0][1] > end:
            continue
        (to_lo, _), clock, _ = held[-1]
        if begin == at and tokens[to_lo].char_start > hour.char_start and (
                # both hours are mentions: the pair is read as one below
                tokens[held[0][0][0]].char_start <= hour.char_start
                # words before the range give the end hour its half of the day
                or clock.end - clock.start == timedelta(minutes=1)
                and clock.end.time() != got[0].end.time()):
            continue
        joined[begin, end] = not all(_is_sub_day(m[1]) for m in held)
        out[first_held:stop] = [
            ((begin, end), got[0], min(m[2] for m in held))]
        past = first_held
    return out, joined


#: the day/ordinal constructions a shared trailing scope distributes across --
#: "the 2nd, 4th and 6th of July" (calendar_date, DAY+MONTH) and "the 5th and
#: the 3rd of the month" (month_day_ref, ORD + "of the month").  Both name one
#: day-in-a-month whose leading token is the day number, so a preceding bare
#: ordinal composes with the same scope to name another date in the same month.
_SHARED_SCOPE_CONSTRUCTIONS = {"calendar_date", "month_day_ref"}


def _distribute_shared_scope(scored, tokens, engine, anchor):
    """Re-resolve each earlier ordinal in a shared-trailing-scope list.

    English only: the list connectors and articles walked over are English
    surfaces.  A real range ("from the 2nd to the 6th") never reaches here.
    """
    if not engine.spec.lang.split("-")[0].lower() == "en":
        return []
    from chronologia.extract.numfold_engine import reindex

    connectors = {"and", "or"}
    articles = {"the", "a", "an"}
    claimed = {i for sc in scored
               for i in range(sc.match.span[0], sc.match.span[1])}
    extra = []
    for sc in scored:
        match = sc.match
        if match.construction not in _SHARED_SCOPE_CONSTRUCTIONS:
            continue
        lo, hi = match.span
        day_idx = next((i for i in range(lo, hi) if tokens[i].is_number), None)
        if day_idx is None:
            continue
        scope = tokens[day_idx + 1:hi]
        if not scope:
            continue
        # walk left over the bare ordinal list, skipping connectors/articles
        j = lo - 1
        while j >= 0:
            tok = tokens[j]
            if tok.is_number and j not in claimed:
                synth = reindex((tok,) + tuple(scope))
                sm = list(engine.matcher.match(synth))
                got = next((m for m in sm
                            if m.construction == match.construction), None)
                if got is not None:
                    res = engine.resolver.resolve(got, anchor)
                    if res is not None:
                        extra.append(((j, j + 1), res.value, sc.confidence))
            elif tok.text in connectors or tok.text in articles:
                pass
            else:
                break
            j -= 1
    return extra


def _char_span(tokens, lo, hi):
    """The character extent of ``tokens[lo:hi]`` in the original utterance."""
    if lo >= hi:
        return None
    start, end = tokens[lo].char_start, tokens[hi - 1].char_end
    if start is None or end is None:
        return None
    return (start, end)


def _sentence_period_between(tokens, lo_idx, hi_idx, text):
    """Whether a literal sentence-final ``.`` sits in ``text`` between token ``lo_idx``
    and token ``hi_idx`` (``lo_idx < hi_idx``, both valid token indices).

    The tokenizer drops a sentence-final ``.`` and keeps an ordinal or decimal
    dot inside its token, so a ``.`` in the gap between tokens is a clause break
    ("um 14 Uhr. Bitte") and "15. Juni" is not.
    """
    for i in range(lo_idx, hi_idx):
        a, b = tokens[i], tokens[i + 1]
        if a.char_end is None or b.char_start is None:
            continue
        if "." in text[a.char_end:b.char_start]:
            return True
    return False


#: connector keys that join two DISTINCT references rather than gluing one
#: reference's own parts together -- the same split
#: :func:`~chronologia.extract.timespan._compose` uses to decide when a
#: weekday/daypart/clock/date genuinely fuse into one reading.
_CLAUSE_SEP_KEYS = {"and", "or", "to", "from", "between", "until", "since",
                    "with"}


def _clause_glue(spec):
    """Function-word surfaces that legitimately join a date to a time WITHIN one
    reference (at/on/of/the, a daypart preposition, ...) -- every connector surface
    that is not keyed under a pure separator (:data:`_CLAUSE_SEP_KEYS`), mirroring
    the glue set :func:`~chronologia.extract.timespan._compose` computes for its own
    adjacency test.
    """
    return {s for k, vals in spec.connectors.items()
            if k not in _CLAUSE_SEP_KEYS and k != "recur_part_of_day"
            for s in vals}


def _cluster_role(construction):
    """The composition ROLE a construction can fill inside one cluster, mirroring
    :func:`~chronologia.extract.timespan._compose`'s own shape: it fuses at most one
    clock, one daypart, one weekday(-label) and one anchor DATE into a single reading
    -- never two anchor dates.
    """
    if construction == "clock_time":
        return "clock"
    if construction == "daypart_ref":
        return "daypart"
    if construction == "weekday_ref":
        return "weekday"
    return "date"


def _extend_cluster_for_duration(span, text, end_char, boundary, engine):
    """Extend a cluster's composed PINPOINT clock-start span by a trailing bare "for
    <duration>" phrase, bounded to THIS clause's own extent (``end_char`` to
    ``boundary`` -- the next cluster's start, or the end of ``text``) so a duration
    named in a LATER clause is never pulled onto an earlier mention.
    """
    if span.end - span.start != timedelta(minutes=1):
        return span, end_char
    tail = text[end_char:boundary]
    from chronologia.extract.timespan import _for_marker_pattern
    m = _for_marker_pattern(engine.spec).search(tail)
    if m is None:
        return span, end_char
    after = tail[m.end():]
    got = _duration_core(after, engine)
    if got is None:
        return span, end_char
    # ``got.remainder`` is re-rendered text, not a slice of ``after``: locate its first word in ``after`` by
    # whole-word search so the extent stops at the duration phrase ("for 2 hours, then again" keeps "then").
    remainder = got.remainder.strip()
    if remainder:
        first_word = remainder.split()[0]
        wm = re.search(r"\b" + re.escape(first_word) + r"\b", after)
        consumed_in_after = wm.start() if wm else len(after)
    else:
        consumed_in_after = len(after)
    consumed_end = end_char + m.end() + consumed_in_after
    return DateSpan(span.start, span.start + got.duration), consumed_end


def _own_clock_behind(ordered, n, tokens, spec, glue, moved):
    """Whether the clock or range of the day ``ordered[n]`` stands behind it: only glue
    other than "and", a part of the day and the date of a weekday may come between."""
    leads = (_conn_surfaces(spec, "between", _RANGE_BETWEEN)
             + _conn_surfaces(spec, "from", _RANGE_FROM))
    ands = _conn_surfaces(spec, "and", _RANGE_AND)
    joins = _conn_surfaces(spec, "to", _RANGE_TO) + ands
    stop = ordered[n + 5][0].span[0] if n + 5 < len(ordered) else len(tokens)
    behind = {}
    for k, (m, _r) in enumerate(ordered[n + 1:n + 5]):
        role = _cluster_role(m.construction)
        if role == "weekday" or role == "date" and (
                k or id(m) in moved
                or m.construction not in _WEEKDAY_LABELABLE_DATES
                or _cluster_role(ordered[n][0].construction) != "weekday"):
            stop = m.span[0]
            break
        behind[m.span[0]] = role, m.span[1]
    at, role, in_range = ordered[n][0].span[1], None, False
    while at < stop:
        lead = _match_conn_at(tokens, at, leads)
        dated, (role, end) = role == "date", behind.get(
            at, (None, at + (lead or 1)))
        if tokens[at].break_before and not (role == "date" or dated and lead):
            return False
        if role == "clock":
            return True
        if in_range and not role and (
                tokens[at].is_number
                or tokens[at].text in spec.clock_landmarks):
            # "from 2 offices" counts, "from 2 to 4" is a range
            clause = takewhile(lambda k: not tokens[k].break_before,
                               range(end, stop))
            return any(behind.get(k, ("",))[0] == "clock"
                       or _match_conn_at(tokens, k, joins) for k in clause)
        if not (role or lead or tokens[at].text in glue) \
                or not role and _match_conn_at(tokens, at, ands):
            return False
        in_range = in_range or bool(lead)
        at = end
    return False


def _cluster_resolved(resolved, tokens, spec, text=None, moved=frozenset()):
    """Group resolved ``(match, res)`` pairs into clusters of matches the single-span
    composer would fuse into ONE reading.

    Between two matches only claimed tokens or glue words may stand, and no
    punctuation: a comma leaves an empty token gap ("monday at 9, friday at 5").
    ``moved``: the ids of the matches that a length moved to another day, which
    a weekday does not label ("friday two days before christmas").
    """
    if not resolved:
        return []
    glue = _clause_glue(spec)
    ordered = sorted(resolved, key=lambda mr: mr[0].span[0])
    covered = set()
    for m, _r in ordered:
        covered.update(range(*m.span))
    clusters = [[ordered[0]]]
    days = ("weekday", "date")
    day_opens = _cluster_role(ordered[0][0].construction) in days
    for n, (prev, nxt) in enumerate(zip(ordered, ordered[1:]), 1):
        broken = any(t.break_before for t in
                     tokens[prev[0].span[1]:nxt[0].span[0] + 1])
        (lo_span, hi_span) = sorted((prev[0].span, nxt[0].span))
        gap = range(lo_span[1], hi_span[0])
        adjacent = all(i in covered or tokens[i].text in glue for i in gap)
        if adjacent and text is not None and lo_span[1] > 0 and hi_span[0] < len(tokens):
            # A sentence-final period in a dot-folding (ordinal_dot) locale like de/ru leaves an empty token gap that
            # looks adjacent: check the char gap for a literal "." first (see ``_sentence_period_between``).
            if _sentence_period_between(tokens, lo_span[1] - 1, hi_span[0], text):
                adjacent = False
        if opens_after_night(prev[0], nxt[0], tokens, spec):
            adjacent = False
        if adjacent:
            # Cap the cluster to what _compose can fuse: at most one of each role (clock/daypart/weekday/date).
            # Two unrelated date references ("friday next week") would silently lose one, so keep them separate.
            nxt_role = _cluster_role(nxt[0].construction)
            existing = [(m, _cluster_role(m.construction))
                        for m, _r in clusters[-1]]
            existing_roles = {r for _m, r in existing}
            if nxt_role in existing_roles or (
                    # "from 9 to 11 am, tuesday from 2 to 4 pm"; with no break
                    # only where the clause opens with a day
                    nxt_role in days and "clock" in existing_roles
                    and (broken or day_opens)
                    and _own_clock_behind(ordered, n, tokens, spec, glue, moved)):
                adjacent = False
            elif nxt_role == "weekday":
                # a weekday only fuses onto an existing DATE as a LABEL
                # ("Monday, March 2") when that date is one of the LITERAL
                # constructions _compose accepts as labelable; a weekday next
                # to a non-labelable date ("friday" + "next week") is not a
                # composable pair and must stay two mentions.
                other_date = next((m for m, r in existing if r == "date"),
                                   None)
                if other_date is not None and (
                        id(other_date) in moved or other_date.construction
                        not in _WEEKDAY_LABELABLE_DATES):
                    adjacent = False
            elif nxt_role == "date":
                other_weekday = next((m for m, r in existing
                                      if r == "weekday"), None)
                if other_weekday is not None and (
                        id(nxt[0]) in moved or nxt[0].construction
                        not in _WEEKDAY_LABELABLE_DATES):
                    adjacent = False
        if adjacent:
            clusters[-1].append(nxt)
        else:
            clusters.append([nxt])
        if broken:
            day_opens = _cluster_role(nxt[0].construction) in days
    return clusters


def _implies_both(joined, day, clock, says_half):
    """Whether the span ``joined`` says all that the mentions ``day`` and
    ``clock`` say: ``day`` is no longer than one calendar day, and ``joined``
    is ``clock`` moved into it.  The move is by whole days, or by 12 hours for
    a clock that does not say its half of the day: "at 9", and not "at noon".
    "This evening" is over at 21:00, and "at 9" is still in it.

    A zone is of the clock alone ("tomorrow ... at 6 pm EST"), so the wall
    clocks are compared.
    """
    (start, end), (day_start, day_end), (clock_start, clock_end) = (
        (span.start.replace(tzinfo=None), span.end.replace(tzinfo=None))
        for span in (joined, day, clock))
    moved = start - clock_start
    if day_end - day_start == timedelta(days=1):
        # "in two days" starts at this hour; the night of a day ends after it
        day_start = day_start.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(hours=30)
    return (day_end - day_start <= timedelta(hours=30)
            and day_start <= start <= day_end
            and end - clock_end == moved
            and not moved % timedelta(hours=24 if says_half else 12))


def _join_days_apart(clusters, tokens, raw, text, engine, anchor, read_span):
    """Join each day with the clock that closes its clause, as the single-span
    composer does: "tomorrow | i have a meeting | at 6 pm".  They join only
    when the joined span implies both mentions that it replaces.  A clock whose
    part of the day stands alone in front of it is tried with that part first
    ("in the evening | a meeting | at 8"), and then on its own.

    Returns the clusters, and the span of each joined one by its index.
    """
    joined, spans, left, tried = clusters[:1], {}, clusters[:0:-1], None
    while left:
        cluster = left.pop()
        # "tomorrow we have | in the evening | a meeting | at 8"
        apart = (cluster is not tried and len(joined) > 1
                 and cluster[0][0].construction == "clock_time"
                 and [m.construction for m, _r in joined[-1]]
                 == ["daypart_ref"])
        if apart:
            tried, cluster = cluster, joined.pop() + cluster
        # "tomorrow | we meet | in the evening at 8"
        size = 1 + ({m.construction for m, _r in cluster[:2]}
                    == {"daypart_ref", "clock_time"})
        day, said, rest = joined[-1], cluster[:size], cluster[size:]
        clock, res = max(said, key=lambda c: c[0].construction == "clock_time")
        first, last = said[0][0].span[0], said[-1][0].span[1]
        day_end = max(m.span[1] for m, _r in day)
        # the words before the day can exclude it, and "on" makes a holiday
        front = (max(m.span[1] for m, _r in joined[-2])
                 if len(joined) > 1 else 0)
        start = tokens[front].char_start
        end = tokens[last - 1].char_end
        if (clock.construction == "clock_time"
                and start is not None and end is not None
                and _closes_clause_of(tokens, day_end, first, last,
                                      engine.spec)
                # "tomorrow, not at 9 am"
                and not _exclusion_governing_veto(
                    tokens, set(range(*clock.span)), text, engine.spec)
                # "monday to friday the shop opens at 9 am"
                and not (len(joined) > 1 and len(_merge_ranges(
                    [(m.span, r.value, 1.0)
                     for m, r in (joined[-2][-1], day[0])],
                    tokens, raw, text, engine, anchor)) == 1)):
            got = read_span(start, end)
            # "monday, july 3" is two matches and one day
            whole = read_span(
                tokens[min(m.span[0] for m, _r in day)].char_start,
                tokens[day_end - 1].char_end) if len(day) > 1 else None
            day_span = whole.span if whole else day[0][1].value
            # "dentist tomorrow, dinner in the evening at 8" is two mentions
            if got is not None and not any(
                    re.search(rf"\b{re.escape(phrase)}\b", got.remainder)
                    for phrase in (
                        text[tokens[m.span[0]].char_start:
                             tokens[m.span[1] - 1].char_end]
                        for m, _r in day + said)) and _implies_both(
                    got.span, day_span, res.value,
                    any(t.text in engine.spec.clock_landmarks
                        for t in tokens[slice(*clock.span)])):
                spans[len(joined) - 1] = got.span
                joined[-1] = day + said
                cluster = rest
            elif (got is not None and got.span == day_span
                  and len(without_range_ends(day + said, tokens, engine.spec))
                  < len(day + said)):
                # pt "amanhã | trabalho das 9 às 17": the day alone
                cluster = [pair for pair in cluster if pair[0] is not clock]
        if apart and len(cluster) > len(tried):
            joined.append(cluster[:1])
            left.append(tried)
        elif cluster:
            joined.append(cluster)
    return joined, spans


def _join_evenings_apart(clusters, spans, tokens, spec, read_span):
    """Join each clock with the part of the day further on in its clause, as the
    single-span composer does: "at 8 | in the cinema | tonight".  A part of the
    day that has a clock of its own holds it in its cluster, and does not join.

    ``clusters`` and ``spans`` are those of :func:`_join_days_apart`.
    """
    joined, joined_spans, n = [], {}, 0
    while n < len(clusters):
        cluster = clusters[n]
        if n in spans:
            joined_spans[len(joined)] = spans[n]
        elif n + 1 < len(clusters) and [_cluster_role(m.construction)
                                        for m, _r in cluster] == ["clock"]:
            got = _read_evening_of(cluster[0], clusters[n + 1], tokens, spec,
                                   max((m.span[1] for m, _r in clusters[n - 1]),
                                       default=0) if n else 0,
                                   min(m.span[0] for m, _r in clusters[n + 2])
                                   if n + 2 < len(clusters) else len(tokens),
                                   read_span)
            if got is not None:
                joined_spans[len(joined)] = got
                cluster = cluster + clusters[n + 1]
                n += 1
        joined.append(cluster)
        n += 1
    return joined, joined_spans


def _read_evening_of(clock, evening, tokens, spec, start, end, read_span):
    """The span of the match ``clock`` in the part of the day that the cluster
    ``evening`` names, or ``None`` when their clause does not say so.  The clause
    lies in ``tokens[start:end]``."""
    roles = {_cluster_role(m.construction) for m, _r in evening}
    if "daypart" not in roles or "clock" in roles:
        return None
    last = max(m.span[1] for m, _r in evening)
    stops = _separators(spec, _SEPARATOR_KEYS)
    # the words behind the evening can exclude it, or name the zone
    end = next((i for i in range(last, end)
                if tokens[i].break_before or tokens[i].text in stops), end)
    start_char, end_char = tokens[start].char_start, tokens[end - 1].char_end
    if start_char is None or end_char is None:
        return None
    got = read_span(start_char, end_char)
    said = {t.raw for m, _r in evening for t in m.slots.values()}
    value = clock[1].value
    if (got is None or not said.isdisjoint(got.remainder.lower().split())
            or got.span.end - got.span.start != value.end - value.start):
        return None
    moved = (got.span.start.replace(tzinfo=None)
             - value.start.replace(tzinfo=None))
    return None if moved % timedelta(hours=12) else got.span


# --------------------------------------------------------------------------
# Natural-language recurrence -> RFC 5545.
# --------------------------------------------------------------------------
_UNIT_FREQ = {"day": "DAILY", "week": "WEEKLY", "month": "MONTHLY",
              "year": "YEARLY", "fortnight": "WEEKLY"}


class RecurrenceResult(NamedTuple):
    """Return of :func:`extract_recurrence`: a rule and the leftover text.

    A movable feast gives a :class:`~chronologia.recurrence.HolidayRecurrence`
    and a whole jurisdiction a :class:`~chronologia.recurrence.JurisdictionHolidays`;
    both expand to real dates but have no RRULE.
    """
    recurrence: Union[Recurrence, HolidayRecurrence, JurisdictionHolidays]
    remainder: str


@reports_impossible
def extract_recurrence(
        text: str,
        lang: str = "en",
        anchor: Optional[datetime] = None,
) -> Optional[RecurrenceResult]:
    """Map a recurring phrase onto an RFC 5545
    :class:`~chronologia.recurrence.Recurrence`.

    Returns ``(recurrence, remainder)`` or ``None``.  A movable feast gives a
    :class:`~chronologia.recurrence.HolidayRecurrence`, which has no RRULE.
    ``impossible="raise"`` raises :class:`~chronologia.ImpossibleDateError` for a
    date the calendar rejects.  A non-``str`` ``text`` raises :class:`TypeError`.
    ``anchor`` defaults to now, and one with a time zone counts as its wall
    clock, as in :func:`extract_timespan`.
    """
    got = _read_recurrence(text, lang, _naive(anchor or datetime.now()))
    return None if got in (None, _NEVER_OCCURS) else got[0]


#: Returned by :func:`_read_recurrence` for a phrase that names a rule no
#: calendar period ever satisfies ("the sixth monday of every month").  A
#: caller reading a one-off date from the same words must not fall back to the
#: bare weekday: the phrase is claimed and refused.
_NEVER_OCCURS = object()


@reads_spoken_hours
def _read_recurrence(text, lang, anchor):
    """``(result, start, width)`` for :func:`extract_recurrence`, but a rule that never
    occurs returns :data:`_NEVER_OCCURS` where the public function returns ``None``.
    ``width`` is the length of the hours of the rule ("from 7 to 9 pm"), or ``None``.
    """
    require_text(text, "extract_recurrence")
    lang = resolve_tag(lang)
    ctx = _recur_ctx(text, lang, anchor)
    got = (_read_rule_in_a_month(ctx, text, lang, anchor)
           or _read_rule(ctx, text, lang, anchor))
    return got if got is None or got is _NEVER_OCCURS else got[:3]


def _month_phrase(ctx, k):
    """The index of the word that opens the phrase of the month at ``k``: "in june", it
    "a giugno", "in the month of june", fr "au mois de juin".  ``None`` for a month with
    no such word."""
    t = ctx.tokens
    opens = ctx.in_words | ctx.of_words
    noun = k
    while noun and t[noun - 1].text in ctx.of_words:
        noun -= 1
    if noun and ctx.units.get(t[noun - 1].text) == "month":
        lo = noun - 1
        while lo and t[lo - 1].text in opens | ctx.articles:
            lo -= 1
        return lo if lo < noun - 1 else None
    month_in = ctx.spec.connectors.get("month_in", ())
    return k - 1 if k and (t[k - 1].text in opens or t[k - 1].text in month_in) else None


def _read_rule_in_a_month(ctx, text, lang, anchor):
    """The rule of days in one month of the year: "every monday in june at 7".

    The rule is read from the text without the phrase of the month.  The phrase must
    open the text or follow a word of the rule, with no other word behind it: "every day
    in august street" and "study every day for the exam in june" name no month of the
    rule.
    """
    t = ctx.tokens
    months = [tok.index for tok in t if tok.text in ctx.months]
    lo = _month_phrase(ctx, months[0]) if len(months) == 1 else None
    if lo is None:
        return None
    month, begin = t[months[0]], t[lo].char_start
    after = t[month.index + 1] if month.index + 1 < len(t) else None
    if after is not None and after.is_number:
        return None
    # es "del 6 de enero", ca "al 5 de desembre" and "the 4th in july" are one day;
    # es "a las 7 de agosto" and da "kl 7 i august" are an hour
    if lo and t[lo - 1].is_number:
        hour = lo > 1 and t[lo - 2].text in ctx.at_words - ctx.to_words
        if t[lo - 1].ordinal or not hour and t[lo].text in ctx.of_words - ctx.in_words:
            return None
    rest = text[:begin] + text[month.char_end:].lstrip()
    got = _read_rule(_recur_ctx(rest, lang, anchor), rest, lang, anchor)
    if got is None or got is _NEVER_OCCURS:
        return None
    (rec, remainder), start, width, read = got
    # RFC 5545 counts an interval from the first day, so "every other monday in june"
    # would start on a day that the text does not tell
    if (not isinstance(rec, Recurrence) or rec.freq not in ("DAILY", "WEEKLY")
            or rec.interval > 1 or rec.until or rec.count or start is not None):
        return None
    closed = after is None or after.break_before
    joined = after is not None and after.char_start - len(text) + len(rest) in read
    if lo == 0:
        beside = joined
    else:
        # not "a partir de junio todos los días", and not "i run every day. in june, i rest"
        beside = t[lo - 1].char_start in read and (
            joined or closed and not t[lo].break_before)
    if not beside:
        return None
    return RecurrenceResult(replace(rec, bymonth=(ctx.months[month.text],)),
                            remainder), None, width


def _read_rule(ctx, text, lang, anchor):
    """:func:`_read_recurrence` with no month of the rule, and the start of each word that
    the rule reads."""
    tokens = ctx.tokens

    # first match wins; the order of ``_FINDERS`` is load-bearing -- see the
    # constraints recorded where it is defined.
    # first match wins; the order of ``_FINDERS`` is load-bearing -- see the
    # constraints recorded where it is defined.
    for finder in _FINDERS:
        hit = finder(ctx)
        if hit is not None:
            rec, consumed = hit
            if rec is _NEVER_OCCURS:
                return _NEVER_OCCURS
            # a finder may CLAIM its frame yet name no valid recurrence (an
            # impossible recurring date, "every 31st of april"): it returns a
            # None rule so the greedy catch-alls after it do not re-read the
            # same tokens into a wrong rule.  The claim is authoritative -- stop.
            if rec is None or _recurs_on_a_cut_day(rec, consumed, ctx):
                return None
            found = consumed
            part_of_day = (_part_of_every_day(ctx)[2]
                           if finder is _recur_part_of_day else None)
            rec, consumed, width, unsure = _apply_clock_range(
                rec, consumed, ctx, text, lang, anchor, part_of_day)
            hours_in_part = part_of_day in consumed
            # "saat 12 ile 1 arasında", "de midi à 1h", "from 9:00 to 5:00": from
            # the morning or noon past midnight, the end is in the wrong half
            if width is not None and rec.byhour[0] < 13 and width > timedelta(
                    hours=24 - rec.byhour[0], minutes=1 - (rec.byminute or (0,))[0]):
                width = None
            two_windows = consumed != found and _another_window_follows(
                rec, consumed, ctx, text, lang, anchor)
            range_words, left, span = _range_words(rec, consumed, ctx, text,
                                                   lang, anchor)
            rec, consumed, until_day = _apply_bounds(
                rec, consumed, ctx, lang, anchor, range_words)
            rec, consumed, start = _apply_range_bound(rec, consumed, ctx, lang,
                                                      anchor, range_words)
            if rec is _NEVER_OCCURS:
                return _NEVER_OCCURS
            # a range bound may CLAIM its clause yet name no valid recurrence
            # (a weekday range that shares no day with an already-set BYDAY
            # base, e.g. "every weekday from saturday to sunday"): declining
            # outright is correct here for the same reason it is in the
            # finder loop above -- a rule that matched nothing (or, worse,
            # everything) would be a silent wrong answer, not a decline.
            if rec is None:
                return None
            if range_words - consumed:
                rec, consumed, read_start = _apply_range_reading(
                    rec, consumed, ctx, lang, anchor, range_words, left, span)
                start = start or read_start
            if range_words - consumed:
                # no date grounds the range: its clauses read as they do
                # when an until bound fails
                rec, consumed, bound_start = _apply_range_bound(
                    rec, consumed, ctx, lang, anchor, frozenset())
                start = start or bound_start
                if rec is _NEVER_OCCURS:
                    return _NEVER_OCCURS
                if rec is None:
                    return None
            rec, consumed = _apply_year_scope(rec, consumed, ctx, lang, anchor)
            # a trailing year scope on a rule with no start field
            # (JurisdictionHolidays, HolidayRecurrence) cannot be honestly
            # expressed -- see _apply_year_scope -- so it declines the same
            # way the two cases above do.
            if rec is None:
                return None
            # "every night until tonight at 8": the part of the day is in a bound
            if part_of_day in consumed and not hours_in_part:
                return None
            # a rule has one window: the words of a second one stay unread
            if not two_windows:
                rec, consumed = _apply_clock(rec, consumed, ctx, text, lang, anchor,
                                             until_day, part_of_day, unsure)
            # a BYHOUR list whose items disagree on the minute cannot be
            # honestly folded onto one RRULE's single BYMINUTE -- see
            # _apply_clock -- so it declines the same way the steps above do.
            if rec is None:
                return None
            # RFC 5545 §3.3.10 includes the last occurrence. Only a whole
            # day inherits the rule's last clock, never an explicit midnight.
            if until_day and isinstance(rec, Recurrence) and rec.byhour and rec.until:
                last = rec.until.replace(hour=max(rec.byhour),
                                         minute=max(rec.byminute, default=0))
                rec = replace(rec, until=last)
            # "every morning" with no clock in the morning has no hour to give
            if part_of_day is not None and not (
                    rec.byhour and part_of_day in consumed):
                return None
            # "every morning from 7 to 9 people come"
            if unsure and unsure <= consumed and len(consumed) < len(tokens):
                return None
            if _unread_date_never_occurs(rec, consumed, ctx):
                return _NEVER_OCCURS
            # RFC 5545 has no part for a count per period ("twice a month"), so a rule
            # that such a count governs is refused.  "twice a week on mondays" names
            # the days that it counts.
            # "four-weekly on mondays" is not every Monday either
            counts = (_runs(ctx, "freq_count") + ctx.unread_freq
                      if finder in _WEEKDAY_FINDERS
                      else [(tok.char_start, tok.char_end) for tok in tokens
                            if tok.text in ctx.rate_words])
            if _count_governs(ctx, counts, found, consumed):
                return None
            from chronologia.extract.pipeline import render_remainder
            remainder = render_remainder(text, [t for t in tokens
                                                if t.index not in consumed])
            read = {tokens[k].char_start for k in consumed}
            return RecurrenceResult(rec, remainder), start, width, read
    return None


#: The period a monthly or yearly rule counts weekdays in.
_RULE_PERIODS = {"MONTHLY": "month", "YEARLY": "year"}


def _unread_date_never_occurs(rec, consumed, ctx):
    """Whether a date part left unread beside ``rec`` is one the rule's period never
    holds ("the sixth monday of every other month", "the 30th of february every
    year"), so that ``rec`` would be a broader rule than the phrase.
    """
    t = ctx.tokens
    business = ctx.weekday_word | set(ctx.spec.connectors.get("business", ()))
    quarterly = any(tok.text in ctx.quarter_word for tok in t)
    per = _RULE_PERIODS.get(
        rec.freq if isinstance(rec, Recurrence) and not quarterly else None)
    for i in range(len(t) - 1):
        nxt = t[i + 1]
        if not t[i].ordinal or nxt.index in consumed or nxt.break_before:
            continue
        n = int(t[i].value)
        reason = None
        if nxt.text in ctx.weekdays:
            if per:
                reason = ordinal_cap(n, ctx.weekdays[nxt.text], per=per)
        elif nxt.text in business:
            if per:
                reason = ordinal_cap(n, "business day", per=per)
        elif (nxt.text in ctx.of_words and i + 2 < len(t)
              and t[i + 2].text in ctx.months):
            if n > 31:
                return True     # often no day: refused, but no reason is reported
            reason = bad_day(None, ctx.months[t[i + 2].text], n)
        if reason is not None:
            decline(reason)
            return True
    return False


#: The readings that name a time of the day and no day.
_CLOCKS = ("clock_time", "military_time")
#: The words of the longest spoken clock: es "las siete y media de la mañana".
_LONGEST_CLOCK = 7


def _another_window_follows(rec, consumed, ctx, text, lang, anchor):
    """Whether "and from 2 to 6" stands behind the hours that ``rec`` has."""
    second = _apply_clock_range(rec, consumed, ctx, text, lang, anchor)[1] - consumed
    if not second:
        return False
    k = min(second) - 1
    while k >= 0 and k not in consumed and ctx.tokens[k].text in ctx.and_words:
        k -= 1
    return k in consumed


def _names_no_day(got, spec):
    """Whether the reading ``got`` is a time of any day: "7 pm", "the evening", but not
    "tonight", "this evening" or "the next morning".
    """
    return got.construction in _CLOCKS or (
        got.construction == "daypart_ref"
        and not _names_part_of_today(got.tokens, spec)
        and not any(t.text in spec.rel_markers for t in got.tokens))


def _spoken_clock(tokens, lang, anchor, at=""):
    """The hour and the minute when ``tokens`` are a clock and no more: "ten in the
    evening", nl "zeven uur 's ochtends". ``at`` goes before them.
    """
    with _as_text(tokens, at) as said:
        got = reading.read(said, lang, anchor, first=True, endpoint=True)
    if not got or got[0].construction not in _CLOCKS or got[0].remainder:
        return None
    c = got[0].span.start
    return c.hour, c.minute


def _clock_of_day(ctx, consumed, words, lang, anchor):
    """The hour, the minute and the days after the named day when ``words``, a part of the
    day and a clock, are read with a weekday: "monday night at 2" is 2:00, one day after
    monday (ruling 40 in ``docs/rulings.md``).

    The weekday is the one of the rule, or any other when the rule has none.
    """
    own = [t for t in ctx.tokens if t.index in consumed and t.text in ctx.weekdays]
    night = any(t.text in ctx.spec.night_meridiems for t in words)
    others = sorted(ctx.weekdays, key=lambda name: (ctx.weekdays[name], -len(name), name))
    for name, day in (*((t.raw, ctx.weekdays[t.text]) for t in own[-1:]),
                      (others[0], ctx.weekdays[others[0]])):
        with _as_text(words, name) as said:
            got = reading.read(said, lang, anchor, first=True)
        if not got or got[0].remainder:
            continue
        span = got[0].span
        if span.end - span.start == timedelta(minutes=1):
            # ca "dilluns nit a les 2" reads as 14:00, and no night has that hour
            if night and 13 <= span.start.hour <= 17:
                return None
            return span.start.hour, span.start.minute, (span.start.weekday() - day) % 7
    return None


def _on_later_days(rec, days, until_day):
    """``rec`` with its weekdays ``days`` later, or None where no rule says it.  The
    night of the day that ``until_day`` says is its bound is in the rule too: "every
    monday night at 2 until june 22" ends on the 23rd."""
    if not any(days) or rec.freq in ("DAILY", "WEEKLY") and not rec.byday:
        return rec
    if (rec.freq != "WEEKLY" or rec.interval != 1 or len(set(days)) > 1
            or any(ordn is not None for ordn, _day in rec.byday)):
        return None
    if until_day:
        rec = replace(rec, until=rec.until + timedelta(days=days[0]))
    return replace(rec, byday=tuple(sorted(
        (None, (day + days[0]) % 7) for _ordn, day in rec.byday)))


#: The hours that a speaker says for the second half of the day in a range in each part
#: of the day: "every afternoon from 2", "every evening from 7", "every night from 10".
#: "every afternoon from 11 to 1" keeps the hour.
_SECOND_HALF = {"afternoon": range(1, 9), "evening": range(4, 12), "night": range(6, 12)}


def _hours_in_part(rec, ctx, text, consumed, part, words, end_words, clock, width,
                   lang, anchor):
    """``(hour, days, width)`` of the range of hours ``clock`` with the length ``width``
    in the part of the day at the index ``part``, with the days after the named day.
    ``None`` when the range is in another part of the day.

    The hours are those of the event that :func:`extract_timespan` gives.  Only an event
    in the first half of the day moves, when the part is in the second:
    "every evening from 10 to 2" is 22:00.  The small hours need a sign of their own, "am"
    or a leading zero: an alarm at 01:00 for "rate your pain every morning from 1 to 10" is
    worse than no answer.
    """
    said = _singular_parts(ctx)[part]
    band = DAY_PARTS[_part_keys(ctx.spec)[said.text]]
    start, end = band.start.hour, band.end.hour or 24
    # pt "noite" and es "noche" run to midnight, as nl "avond" does from 18:00
    kind = ("night" if start == 0 and end <= 6 or end < start or start > 18 and end == 24
            else "morning" if end <= 14 and start < 11
            else "afternoon" if start < 16 else "evening")
    hour, minute = clock
    half, day = timedelta(hours=12), timedelta(days=1)
    event = extract_timespan(text, lang, anchor=anchor)
    if event is not None:
        at, length = event.span.start, event.span.end - event.span.start
        if (length < day and (at.hour - hour) % 12 == 0 and at.minute == minute
                and not (length - width) % half):
            # "every evening at 7:30 to 9:00" ends at 21:00, not on the next day
            hour, width = at.hour, min(width, length)
    spec = ctx.spec
    own, own_end = (any(t.text in spec.meridiems or t.text in spec.dayparts for t in side)
                    for side in (words, end_words))
    own = own or words[0].text in spec.clock_landmarks
    # es "madrugada" names the small hours, "noche" and en "night" do not
    small_hours = (own or own_end or re.match(r"0\d", words[0].raw)
                   or kind == "night" and spec.meridiems.get(said.text) == 0)
    if kind == "morning":
        # the event of "every morning from midnight to 6" opens at noon
        hour = 0 if clock[0] == 0 else hour
        return (hour, 0, width) if (0 if small_hours else 4) <= hour < 12 else None
    if kind == "evening" and clock[0] == 12 and not own:
        return None             # noon or midnight
    if kind == "afternoon" and hour == 0:
        hour = 12               # es "todas las tardes de 12 a 2"
    elif not own and (hour == 12 and kind != "afternoon" or hour in _SECOND_HALF[kind]):
        # the end is the next such hour: "every evening from 8 to 21:00", "from 6 to 6"
        last_minute = timedelta(minutes=1)
        short = ((width - last_minute) % half or half) + last_minute
        # "every afternoon from 8 to 5" is 08:00
        if (kind != "afternoon" or hour < 7
                or timedelta(hours=hour, minutes=minute) + short <= half + last_minute):
            hour, width = (hour + 12) % 24, short
    last = (timedelta(hours=hour, minutes=minute) + width) % day
    if kind == "afternoon":
        if timedelta(hours=hour, minutes=minute) + width <= half:
            return None         # "from 9 to 11"
        # "every afternoon from 11:30 to 1:30" ends in the afternoon
        if not own_end and width > half and last < half:
            width -= half
    elif (5 if kind == "night" and small_hours else 0) < hour < 16:
        return None
    # the small hours of a night are the next day (ruling 40)
    days = 0
    if hour < 6 and rec.byday:
        clock = next((c for at in ("", *spec.connectors.get("at", ()))
                      if (c := _clock_of_day(
                          ctx, consumed, [replace(said, raw=f"{said.raw} {at}"), *words],
                          lang, anchor))), None)
        days = clock[2] if clock and clock[0] == hour else 0
    return hour, days, width


def _apply_clock_range(rec, consumed, ctx, text, lang, anchor, part_of_day=None):
    """Fold a "from H to H2" / "from Ham to H2pm" clause into a within-day clock WINDOW:
    ``BYHOUR`` (and ``BYMINUTE``) is set to the window's **start** only.

    RFC 5545 has no window-end part, so only the start is pinned, and the width of the
    window is returned beside the rule.  Both ends must
    read as pure clock times; a date range ("from june to august") is left for
    :func:`_apply_range_bound`, and "9 to 5" is never the "N minutes to H" idiom.
    ``part_of_day`` is the index that :func:`_part_of_every_day` found.  The hours go in
    that part and consume it, also with no "from": "every evening 19:00-21:00".

    Returns the rule, the consumed words, the width, and the words where no clock is read:
    those of an unsure range, one that is no hours or that is hours only when the rule leaves
    no word of the text, or all behind a range with no "from".
    """
    from dataclasses import replace as _replace
    unread = rec, consumed, None, frozenset()
    if isinstance(rec, (HolidayRecurrence, JurisdictionHolidays)) or rec.until is not None:
        return unread

    tokens = ctx.tokens
    spec = ctx.spec
    n = len(tokens)
    if part_of_day is not None:
        consumed = consumed | {part_of_day}
    day_parts = set(spec.meridiems) | set(spec.dayparts)
    leads = _conn_surfaces(spec, "between", _RANGE_BETWEEN) \
        + _conn_surfaces(spec, "from", _RANGE_FROM)
    # pt "das 7 às 9"
    to_words = (_conn_surfaces(spec, "to_clock", ())
                + _conn_surfaces(spec, "to", _RANGE_TO))
    to_clock = spec.connectors.get("to_clock", ())
    # es "de 7 a 9 horas" is a length, nl "van 7 tot 9 uur" more often a clock
    lengths = {w for w, unit in ctx.units.items() if unit == "hour"}
    clock_words = {*day_parts, *spec.clock_landmarks,
                   *(set(spec.connectors.get("oclock", ())) - lengths),
                   *spec.connectors.get("oclock_sure", ())}
    mids = to_words + _conn_surfaces(spec, "and", ("and",))

    def _match(i, words):
        k = len(words)
        if not words or i + k > n or any((i + x) in consumed for x in range(k)):
            return None
        return i + k if [tokens[i + x].text for x in range(k)] == words else None

    ats = (*spec.connectors.get("at", ()), "at")

    def _is_day_number(end):
        # "5 december", "5 de desembre"
        while end < n and tokens[end].text in ctx.of_words:
            end += 1
        return end < n and tokens[end].text in ctx.months

    def _clock_span(start, lengths=(2, 1)):
        # a clock endpoint is 1 token ("5") or 2 ("9", "am") -- try the
        # longer reading first so a trailing am/pm word is captured, unless
        # its second token opens the range's "to" word (de "9 bis").
        for length in lengths:
            end = start + length
            if end > n or any(x in consumed for x in range(start, end)):
                continue
            # and fr "à 17 h du lundi au vendredi" opens the next range
            if length == 2 and any(_match(start + 1, words) is not None
                                   for words in (*mids, *leads)):
                continue
            # a day number or a repeat count ("5 10 times") is no clock endpoint
            if _is_day_number(end) or end < n and (
                    length == 2 and tokens[start + 1].is_number
                    and tokens[end].text in ctx.count_words):
                continue
            words = " ".join(t.raw for t in tokens[start:end])
            for at in ("", *ats):
                got = extract_timespan(f"{at} {words}".strip(), lang, anchor=anchor)
                if (got is None or got[1] != ""
                        or got[0].end - got[0].start != timedelta(minutes=1)):
                    continue
                c = got[0].start
                return end, c.hour, c.minute
        return None

    def _long_clock(words):
        # "10 at night" needs an "at" before it
        return next((c for at in ("", *ats)
                     if (c := _spoken_clock(words, lang, anchor, at))), None)

    def _long_end(start, short):
        # de "10 Uhr zwei Tabletten": "zwei" is no minute, so only a part of the day
        # makes a short clock longer
        for end in range(min(n, start + _LONGEST_CLOCK), start + 2, -1):
            if ((not short or tokens[end - 1].text in day_parts)
                    and consumed.isdisjoint(range(start, end))
                    and tokens[end - 1].text not in ctx.of_words
                    and not _is_day_number(end)
                    and (clock := _long_clock(tokens[start:end]))):
                return end, *clock
        return None

    def _has_clock_sign(lo, k, hi):
        """Whether the range at ``lo`` to ``hi`` beside "every morning" has a sign of a
        clock: "pm", "o'clock", "noon" or the article of an hour (es "de las 7 a las 9",
        pt "das 7 às 9"), and "7:00" or "7h".  ``None`` when it can be no hours: "bus 7-9",
        "john 3:16-3:18", "from $7 to $9".

        With no "from", the sign is on the second clock, at ``k``: "at 7 pm - 2 pills" is
        one clock.
        """
        led = any(_match(lo, lead) is not None for lead in leads)
        whole = all(lo <= m < hi or m in consumed for m in range(n))
        words = tokens[lo if led or whole else k:hi]
        if any(t.text in clock_words or t.text in to_clock
               or not (t.is_number or t.text in lengths)
               and t.text.endswith(tuple(spec.hour_articles))
               for t in words):
            return True
        written = text[tokens[lo].char_start:tokens[hi - 1].char_end]
        timed = re.search(r"\d(:\d\d|\s?h(?![^\W\d_]))", written, re.I) is not None
        if timed and led:
            return True
        # "open every morning 7:00-9:00"
        if not led and len(re.findall(r"\d:[0-5][05]\b", written)) == 2:
            return True
        if (not led and not whole or any(t.text in lengths for t in words)
                # "4-5-6" is no range of hours
                or sum(_dash_before(m) for m in range(lo + 1, hi)) > 1
                # "from $7 to $9", de "von 7. bis 9.", "from 7th to 9th"
                or re.search(r"[^\w\s:.,;!?()\u2013\u2014-]|\d\.\s+\S", text)
                or not timed and re.search(r"\d[^\W\d_]|\d[.,]\d", written)):
            return None
        return timed

    def _in_part(words, hour, minute, width, end):
        """The rule with the hours that start with ``words``, in the part of the day."""
        days, unsure = 0, frozenset()
        if part_of_day is not None:
            lo, hi = min(end), max(end) + 1
            signed = _has_clock_sign(lo, words[-1].index + 1, hi)
            placed = signed is not None and _hours_in_part(
                rec, ctx, text, consumed, part_of_day, words,
                tokens[words[-1].index + 1:hi], (hour, minute), width, lang, anchor)
            if not placed:
                # fr "de 1 à 10 tous les soirs" has no clock, "every morning at 8:00 to 2
                # friends" has one
                led = any(_match(lo, lead) is not None for lead in leads)
                bare_number = len(words) == 1 and (words[0].spelled or words[0].raw.isdigit())
                return *unread[:3], frozenset(end if led and bare_number else ())
            hour, days, width = placed
            unsure = unsure if signed else frozenset(end)
        moved = _on_later_days(rec, [days], False)
        if moved is None:
            return unread
        return (_replace(moved, byhour=(hour,), byminute=((minute,) if minute else ())),
                consumed | end, width, unsure)

    def _dash_before(k):
        return any(c in text[tokens[k - 1].char_end:tokens[k].char_start]
                   for c in "-\u2013\u2014")

    for i in range(n):
        if i in consumed:
            continue
        j = next((m for lead in leads if (m := _match(i, lead)) is not None), None)
        bare = j is None
        unled = bare and part_of_day is None
        if bare:
            j = i
            while j < n and tokens[j].text in ctx.at_words and j not in consumed:
                j += 1
        # it "tra le 9 e le 11": the article is no part of the clock
        j += j < n and tokens[j].text in spec.hour_articles
        # the first joining word with a clock on both sides: es "las siete y media
        # de la tarde a nueve" does not end at "siete"
        right = None
        for k in range(j + 1, min(n, j + _LONGEST_CLOCK + 1)):
            dash = bare and _dash_before(k)
            # "at 8 5-10 minutes", "from june 5 7 to 9 pm": the first hour is not "8 5"
            if (dash or unled and not tokens[k - 1].spelled) and k - j > 1 \
                    and tokens[k - 2].is_number and tokens[k - 1].is_number:
                continue
            m_end = k if dash else next(
                (r for mid in (to_words if bare else mids)
                 if (r := _match(k, mid)) is not None), None)
            if (m_end is None or not consumed.isdisjoint(range(j, k))
                    # pt "da manhã, ao meio-dia e às seis" is a list
                    or any(t.break_before
                           for t in tokens[j + 1:k + (unled and not dash)])):
                continue
            # "at 10 to 7" is ten minutes before 7
            if part_of_day is not None and bare and not dash and not _spoken_clock(
                    tokens[j:k], lang, anchor):
                continue
            m_end += m_end < n and tokens[m_end].text in spec.hour_articles
            # not "until 5 june 6:30 to 8 pm"
            short = (not unled and k - j <= 2) and _clock_span(j, (k - j,))
            # es "por la noche | 9:30 a 11:00", and not "to call bob"
            if unled and (any(t.text in day_parts for t in tokens[j:k - 1]) or not any(
                    t.is_number or t.raw[:1].isdigit() or t.text in clock_words
                    for t in tokens[m_end:m_end + 3])):
                continue
            number = k - j == 1 and (tokens[j].spelled or tokens[j].raw.isdigit())
            # es "a las", fr "à" is "at" too: "mesa para 4 a las 21:00" is no range,
            # "a las 8:00 a las 14:00" is a list
            if unled and not dash and tokens[k].text in ctx.at_words and (
                    number or j and tokens[j - 1].text in ctx.at_words):
                continue
            left = short[1:] if short else _long_clock(tokens[j:k])
            right = left and _clock_span(m_end)
            late = left and _long_end(m_end, right)
            right = right or late
            if right:
                break
        if not right:
            continue
        hour, minute = left
        end = right[0]
        # "7 in the morning to 9 in the evening": each end has its own part of the day
        # ("every friday morning from 6:30 to 8 pm" too)
        before = tokens[i - 1].text if i else ""
        # "am" beside "a.m." in the locale can be a usual word: "i am from 6 to 8 pm"
        own = hour > 12 or tokens[k - 1].text in day_parts or (
            spec.meridiems.get(before) == 0 and before not in spec.named_days
            and ".".join(before) + "." not in spec.meridiems)
        # "7 to 9 pm", "7 to 9 in the evening": the first hour takes its half
        # of the day from the end.  Read from midnight, no hour is past.
        midnight, width = anchor.replace(hour=0, minute=0), None

        def hours(stop, *lead):
            if not unled:
                return _as_cut(text, tokens[i:stop], " ".join(lead))
            # each language reads the english word too
            return _as_cut(text, tokens[j:stop], " ".join((*lead, _RANGE_FROM[0])))

        for stop in range(min(n, end + 3), end - 1, -1):
            if stop > end and (tokens[stop - 1].text not in day_parts
                               or not consumed.isdisjoint(range(end, stop))):
                continue
            with hours(stop) as said:
                got = extract_timespan(said, lang, anchor=midnight)
            if got is None or got.remainder != "":
                continue
            # nl "van 9 tot 6 uur 's avonds" reads from 21:00 to the next day:
            # a start that moves needs an end on its own day
            if got.span.start.hour == hour \
                    or not own and got.span.start.day == got.span.end.day:
                hour, minute = got.span.start.hour, got.span.start.minute
                width = got.span.end - got.span.start
                end = stop
            break
        # a start with no part of the day is in the last half of the day before the end:
        # "8 to 10 at night" is 20:00, "9 to 6 in the evening" is 9:00
        last = late if late and late[0] >= end and (own or late[1] > hour) else None
        if last and not own and (hour + 12, minute) < last[1:]:
            hour += 12
        if width is None and (own or part_of_day is not None):
            last = last or right
        if last:
            end = last[0]
            width = timedelta(minutes=1 + (
                60 * (last[1] - hour) + last[2] - minute) % 1440)
        said = set()
        if part_of_day is None:
            beside = _beside_weekday(ctx, consumed, i, end, partial(hours, end), (hour, width),
                                     lang, anchor)
            hour, width, said = beside or (hour, width, said)
        if unled:
            # "every monday 6:30 to 8 kids": the second clock is a clock on its own
            sure = beside and width and _spoken_clock(tokens[m_end:end], lang, anchor)
            # "at 10 to 7 pm" and "ten to seven pm" are ten minutes before 7, and an alarm
            # rings once: "wake me up every weekday 5 to 7 am"
            one = (tokens[j].spelled or j and tokens[j - 1].text in ctx.at_words
                   or number and not dash and left[0] % 5 == 0
                   and not spec.rings_once.isdisjoint(_phrases(tokens))) \
                and _apply_clock(rec, set(range(n)) - set(range(j, end)), ctx, text,
                                 lang, anchor)[0]
            minutes = one and one.byminute and one.byminute != (minute,)
            # "10 to 7 am" would end on the next day, "8 to 8 am" where it starts, and "20"
            # with "9 pm" is no way to write two clocks
            past = (number and width
                    and spec.clock_dirs.get(tokens[k].text) == -1
                    and (left[0] > 12 and tokens[end - 1].text in {
                             *day_parts, *spec.clock_landmarks}
                         or not timedelta(minutes=1) < width
                         <= timedelta(days=1, minutes=1) - timedelta(hours=hour)))
            # a bare number is an hour only with nothing unread directly in front of it:
            # "take 2 until 9 pm", "bus #7 until 9 pm"
            front = text[tokens[i - 1].char_end if i else 0:tokens[i].char_start]
            labelled = number and (re.search(r"[^\s.,:;()\u2013\u2014-]", front)
                                   or i and "," not in front
                                   and i - 1 not in consumed | said)
            # the first clock of the text is the clock of the rule
            if not sure or minutes or past or labelled or _apply_clock(
                    rec, consumed | set(range(i, n)), ctx, text, lang, anchor)[0] is not rec:
                continue
        found = _in_part(tokens[j:k], hour, minute, width, said | set(range(i, end)))
        # "every friday 6:30 to 8 pm, remind me at 5": the 5 is no clock of the rule
        return (*found[:3], frozenset(range(n))) if unled else found

    # -- H <and> H2 <between> (postposed) -----------------------------------
    # Turkish, Hungarian and Finnish put "between" after the pair ("9 ile 17 arasında"), as
    # :func:`~chronologia.extract.timespan._extract_range` reads via ``marker_between_post.voc``.
    # Without this branch the clock list reader pins BYHOUR to the wrong endpoint. BYHOUR pins to the left endpoint.
    between_post = _conn_surfaces(spec, "between_post", ())
    if between_post:
        # The left endpoint of a postposed range may write its hour bare ("9 és 17 óra között"). Hand the whole
        # clause to :func:`extract_timespan` and accept it only when nothing remains, as :func:`_extract_range` does.
        for p in range(n):
            if p in consumed:
                continue
            mk = next((k for mid in mids if (k := _match(p, mid)) is not None), None)
            if mk is None:
                continue
            marker_end = None
            for q in range(mk, n):
                m2 = next((r for post in between_post
                           if (r := _match(q, post)) is not None), None)
                if m2 is not None:
                    marker_end = m2
                    break
            if marker_end is None:
                continue
            # the left endpoint's start: try the shortest window first (the
            # single token immediately before the "and" connector, the
            # common bare-number case) and only widen leftward when that
            # fails to parse cleanly -- never crossing an already-consumed
            # token, which marks where an earlier finder's own frame ends.
            lo_bound = max((c + 1 for c in consumed if c < p), default=0)
            hit = None
            for i in range(p - 1, lo_bound - 1, -1):
                if i in consumed:
                    break
                clause = " ".join(t.raw for t in tokens[i:marker_end])
                got = extract_timespan(clause, lang, anchor=anchor)
                if got is not None and got[1] == "":
                    hit = (i, got.span)
                    break
            if hit is None:
                continue
            i, span = hit
            c = span.start
            first = i
            if i > lo_bound and tokens[i - 1].text in ats:
                i -= 1              # tr "saat 9 ile 17 arasında"
            return _in_part(tokens[first:p], c.hour, c.minute, span.end - c,
                            set(range(i, marker_end)))
    return unread


def _beside_weekday(ctx, consumed, lo, hi, hours, clock, lang, anchor):
    """The hour and the length of the range of clocks ``hours``, the words ``lo`` to ``hi``
    behind a lead,
    in the part of the day beside it, and the words of that part: "friday evening from 7 to
    9", "7:00 to 8:30 every tuesday evening".

    With no such part, the hour and the length are those of ``clock``.  ``None`` when the
    range is not in that part of the weekday.
    """
    t = _singular_parts(ctx)
    parts, small = _part_keys(ctx.spec), {*ctx.in_words, *ctx.articles}
    before = [k for k in range(lo) if k not in consumed][-3:]
    after = [k for k in range(hi, len(t)) if k not in consumed][:3]
    if before and t[before[-1]].text in parts:
        # es "por la noche", the longest first
        phrases = [before[k:] for k in range(len(before))
                   if before[-1] - before[k] == len(before) - 1 - k
                   and not any(t[x].break_before for x in before[k + 1:])]
        between = range(before[-1] + 1, lo + 1)
    else:
        last = next((k for k in after if t[k].text in parts), hi - 1)
        phrases = [[k for k in after if k <= last]]
        between = range(hi, last + 1)
        # "8:00 to 9:00 night shift"
        if last + 1 in after and not t[last + 1].break_before:
            return *clock, set()
    if not between or any(t[k].break_before for k in between):
        return *clock, set()
    monday = min((w for w, day in ctx.weekdays.items() if day == 0),
                 key=lambda w: (-len(w), w))
    for phrase in phrases:
        said = " ".join(t[k].raw for k in phrase)
        with hours(f"{monday} {said}") as whole:
            got = extract_timespan(whole, lang, anchor=anchor.replace(hour=0, minute=0))
        # "in" of "in the evening" can stay unread
        if (got and small.issuperset(got.remainder.lower().split())
                and got.span.start.weekday() == 0):
            return got.span.start.hour, got.span.end - got.span.start, set(phrase)
    return None


def _counts_no_hour(ctx, lo, hi):
    """Whether the clock that spans ``lo`` to ``hi`` is an amount: a bare number before
    a unit (ru "раз в две | недели", "во второй | половине дня"), or hours that an
    "every" word counts ("каждые | два часа").
    """
    t = ctx.tokens
    last = t[hi - 1]
    if last.is_number and hi < len(t):
        after = t[hi].text
        return (ctx.units.get(after, "hour") != "hour"
                or last.ordinal and ctx.spec.clock_fractions.get(after) == 30)
    return last.text in ctx.units and lo > 0 and t[lo - 1].text in ctx.every


def _part_keys(spec):
    """The key in :data:`DAY_PARTS` of each part of the day, also by its last word alone:
    de "am Morgen" by "morgen"."""
    return {**{part.split()[-1]: key for part, key in spec.dayparts.items()},
            **spec.dayparts}


def _singular_parts(ctx):
    """The tokens with a plural part of the day as its singular: fr "soirs" as
    "soir"."""
    parts = _part_keys(ctx.spec)
    return [replace(t, text=t.text[:-1], raw=t.raw[:-1])
            if t.text not in parts and t.text.endswith("s") and t.text[:-1] in parts
            else t for t in ctx.tokens]


def _is_no_sure_clock(ctx, text, clock):
    """Whether ``clock`` beside "every evening" can be a count, a length or a range of
    hours.  Only an hour with "at", a clock word of its own or the ending of an hour (tr
    "yedide") is sure, and none behind a comma is."""
    t = ctx.tokens
    lo, hi = clock.span
    # da "kl. 8" has a full stop in its "at" word
    if any(tok.break_before and t[tok.index - 1].text not in ctx.at_words
           for tok in t[lo + 1:hi]):
        return True
    slots = clock.slots
    direction = slots.get("CLOCKDIR")
    if direction is not None:
        # "every morning 9 to 11"; "ten to seven" in words is 6:50
        return ([direction.text] in _conn_surfaces(ctx.spec, "to", _RANGE_TO)
                and "MINUTE" in slots and "HOUR" in slots
                and not slots["MINUTE"].spelled and not slots["HOUR"].spelled)
    number = slots.get("HOUR") or slots.get("CLOCK")
    if number is None:
        return False
    said = text[number.char_start:number.char_end]
    # fr "19h-21h" is one token, 19:21
    if "CLOCK" in slots and re.search(r"h\s*[^\w\s]", said, re.I):
        return True
    if any(tok.text in ctx.at_words for tok in t[max(0, lo - 1):number.index]):
        return False
    # tr "her akşam bir film" is "one film every evening"
    if (set(slots) == {"MERIDIEM", "HOUR"} and hi - lo == 2 and number.index == hi - 1
            and not number.spelled.endswith(tuple(ctx.spec.hour_endings))
            and (number.spelled or re.match(r"\s+\w", text[number.char_end:]))):
        return True
    # nl "elke nacht 8 uur slapen", fr "tous les soirs 1h30 de sport"; nobody sleeps
    # "20 uur" or "20h30" each night
    behind = number.index + 1
    counts = re.fullmatch(r"(\d+)\s*(?:h\s*\d*)?", said, re.I)
    if counts and int(counts[1]) > 12 or not counts and "CLOCK" in slots:
        return False
    return (behind < len(t) and ctx.units.get(t[behind].text) == "hour"
            or "CLOCK" in slots)


def _starts_range_of_hours(unread, text, lang, anchor, hour):
    """Whether :func:`extract_timespan` reads the ``unread`` tokens as a range of clocks
    from ``hour``: "19:00 to 21:00", "at 7-9"."""
    from chronologia.extract.pipeline import render_remainder
    rest = render_remainder(text, unread)
    got = extract_timespan(rest, lang, anchor=anchor)
    if got is None or (got.span.start.hour - hour) % 12:
        return False
    width = got.span.end - got.span.start
    if not timedelta(minutes=1) < width < timedelta(days=1):
        return False
    # "at 8 for 2 hours" is a clock and a length
    length = extract_duration(rest, lang)
    return length is None or length.duration != width


def _apply_clock(rec, consumed, ctx, text, lang, anchor, until_day=False,
                 part_of_day=None, unsure=frozenset()):
    """Fold a trailing clock ("at 9", "at 9:30", "at noon") -- or a
    comma/"and"-separated LIST of them ("at 9am and 5pm", "at 9am, 12pm and 5pm") --
    onto ``rec`` as a ``BYHOUR``/``BYMINUTE`` pin, extending ``consumed`` over the
    clock(s) (and a leading ``at`` marker, repeated before each list item: "a las 9am
    y a las 5pm").  ``part_of_day`` is the index that :func:`_part_of_every_day` found, and
    ``unsure`` the words of the unsure range of :func:`_apply_clock_range`.
    """
    from dataclasses import replace as _replace
    if isinstance(rec, (HolidayRecurrence, JurisdictionHolidays)):
        return rec, consumed
    engine = _timespan_engine(lang)
    tokens = ctx.tokens
    n = len(tokens)
    matches = sorted(
        (m for m in engine.matcher.match(
            tokens, lambda m: _minute_noun_veto(tokens, m, ctx.spec))
         if m.construction in ("clock_time", "military_time")
         and not any(i in consumed or i in unsure for i in range(*m.span))
         and not _counts_no_hour(ctx, *m.span)
         # ru "каждую неделю по 2 дня" is two days each week
         and not _bare_part_of_day_veto(tokens, m, ctx.spec, False)),
        key=lambda m: m.span[0])
    if part_of_day is not None:
        matches = [m for m in matches if not _is_no_sure_clock(ctx, text, m)]
    if matches and rec.byhour:
        return None, consumed
    dayparts = _part_keys(ctx.spec)

    def clock(m):
        """``(hour, minute, end)`` of the clock ``m`` with the part of the day behind
        it: "at 11 at night", de "um sieben Uhr am Abend"."""
        lo, hi = m.span
        for end in range(min(n, lo + _LONGEST_CLOCK), hi, -1):
            if tokens[end - 1].text not in dayparts or any(
                    k in consumed or tokens[k].break_before
                    # "at 9 before the morning meeting"
                    or tokens[k].text in ctx.before_words for k in range(hi, end)) \
                    or _postposition_at(tokens, end, ctx.spec):
                continue
            # "at 7 night shift": the part of the day belongs to the next word
            if (end == hi + 1 and end < n and end not in consumed
                    and not tokens[end].break_before):
                continue
            spoken = _spoken_clock(tokens[lo:end], lang, anchor)
            if spoken is not None:
                return *spoken, end
        res = engine.resolver.resolve(m, anchor)
        return res and (res.value.start.hour, res.value.start.minute, hi)

    greeted = {k for run in _marker_runs(
        tokens, ctx.spec.connectors.get("greeting", ()), consumed) for k in range(*run)}
    singular = _singular_parts(ctx)

    today = ctx.spec.daypart_today_words
    this = {word for word, shift in ctx.rel_markers.items() if shift == 0}
    openers = {*this, *ctx.articles, *ctx.in_words, *ctx.of_words, *ctx.at_words}

    def place(said, m):
        """The clock ``m`` in the part of the day ``said``, as :func:`_clock_of_day`
        gives it."""
        clocked = tokens[slice(*m.span)]
        placed = _clock_of_day(ctx, consumed, [*said, *clocked], lang, anchor)
        if said[0].index != part_of_day:
            return placed
        days = placed[2] if placed else 0
        # es "domingo noche a las 10" keeps the hour as it is said, and "a las 10
        # noche" gives 22:00
        if placed is None or placed[:2] == clock(m)[:2]:
            placed = (_spoken_clock([*said, *clocked], lang, anchor)
                      or _spoken_clock([*clocked, said[0]], lang, anchor))
        if placed is None:
            # es "mañana a las 7" is tomorrow, and "cada mañana a las 7" is 7:00
            placed = clock(m)
            band = DAY_PARTS[dayparts[said[0].text]]
            if not (placed[0] < 12 and band.start.hour < band.end.hour <= 12):
                return None
        # the small hours of a night are the next day (ruling 40)
        if placed[0] < 6 and said[0].text in ctx.spec.night_meridiems:
            days = 1
        return *placed[:2], days

    def part_before(m):
        """The first token before the clock ``m`` that says its part of the day, the words
        up to the clock, and the clock as :func:`_clock_of_day` gives it: "monday
        evening at 8", es "lunes por la noche a las 8".  "tonight" names today, and is no
        part of the day of the rule."""
        stop, hi = m.span
        # nl "'s avonds om 12 uur" is one clock with its part of the day
        half = m.slots.get("MERIDIEM")
        if half is not None and any(t.is_number for t in tokens[half.index + 1:hi]):
            stop = half.index + 1
        elif half is not None:
            return None
        lo = stop
        while lo and tokens[lo - 1].text in ctx.at_words:
            lo -= 1
        if (not lo or lo - 1 in consumed or tokens[lo].break_before
                or singular[lo - 1].text not in dayparts or lo - 1 in greeted
                or "LANDMARK" in m.slots):
            return None
        if part_of_day is not None:
            said = singular[lo - 1:stop]
            return (lo - 1, said, place(said, m)) if lo - 1 == part_of_day else None
        for start in range(max(0, lo - 3), lo):
            if any(k in consumed or tokens[k].text in today or tokens[k].text in this
                   or k > start and tokens[k].break_before for k in range(start, lo)):
                continue
            # a word that opens the part of the day is read with it, or nothing is
            if start and start - 1 not in consumed and tokens[start - 1].text in openers:
                continue
            said = (tokens if half else singular)[start:stop]
            placed = (_clock_of_day(ctx, consumed, [*said, *tokens[stop:hi]], lang, anchor)
                      if half else place(said, m))
            if placed is not None:
                return start, said, placed
        return None

    def part_of_every(m, hi):
        """The same as :func:`part_before` for the part of the day behind an "every" word
        that follows the clocks which end at ``hi``: "at 8 every evening"."""
        k = hi
        while k < n and k in consumed:
            k += 1
        if not hi < k == part_of_day:
            return None
        lo = m.span[0]
        while lo and tokens[lo - 1].text in ctx.at_words:
            lo -= 1
        said = [singular[k], *tokens[lo:m.span[0]]]
        return k, said, place(said, m)

    for idx, m in enumerate(matches):
        first = clock(m)
        if first is None:
            continue
        hour, minute, hi = first
        lo = m.span[0]
        hours = [hour]
        minutes = [minute]
        clocks = [m]
        for nxt in matches[idx + 1:]:
            if nxt.span[0] < hi or not all(
                    tokens[k].text in ctx.and_words
                    or tokens[k].text in ctx.at_words
                    for k in range(hi, nxt.span[0])):
                break
            # "19:00-21:00", "19:00 – 21:00", fr "à 19h à 21h"
            if part_of_day is not None and nxt.span[0] == hi and (
                    not tokens[hi].break_before or re.search(
                        "[-\u2013\u2014]",
                        text[tokens[hi - 1].char_end:tokens[hi].char_start])):
                return None, consumed
            following = clock(nxt)
            if following is None:
                break
            hour, minute, hi = following
            hours.append(hour)
            minutes.append(minute)
            clocks.append(nxt)
        part = None
        if hi == clocks[-1].span[1]:
            part = part_before(m) or part_of_every(m, hi)
        if part_of_day is not None and _starts_range_of_hours(
                [t for t in tokens if t.index not in consumed
                 and t.index != part_of_day], text, lang, anchor, hours[0]):
            return None, consumed
        if part:
            start, said, placed = part
            placed = [placed, *(place(said, c) for c in clocks[1:])]
            moved = None if None in placed else _on_later_days(
                rec, [days for _hour, _minute, days in placed], until_day)
            if moved is not None:
                rec, lo = moved, min(lo, start)
                consumed = consumed | {start}
                hours = [hour for hour, _minute, _days in placed]
        if len(set(minutes)) > 1:
            return None, consumed
        rec = _replace(rec, byhour=tuple(hours),
                       byminute=((minutes[0],) if minutes[0] else ()))
        while lo - 1 >= 0 and tokens[lo - 1].text in ctx.at_words \
                and (lo - 1) not in consumed:
            lo -= 1
        # An "of" between the clock and the recurrence head belongs to
        # neither.  Where the locale joins them with it ("às dez de cada
        # sábado") the "of" goes whatever follows; elsewhere ("remind me at 9
        # of every monday meeting") it stays unless the head ends the text.
        if (hi + 1 in consumed
                and tokens[hi].text in ctx.of_words
                and hi not in consumed
                and (ctx.spec.conventions.clock_of_recurrence
                     or all(k in consumed for k in range(hi + 1, n)))
                and "MERIDIEM" not in m.slots):
            hi += 1
        return rec, consumed | set(range(lo, hi))
    return rec, consumed


def _marker_runs(tokens, surfaces, consumed):
    """Every ``(i, j)`` token span (unconsumed, contiguous) whose words are a marker
    ``surface``, the longest first and then in the order of the text.
    """
    n = len(tokens)
    runs = []
    for surf in surfaces:
        words = surf.lower().split()
        k = len(words)
        if not k:
            continue
        for i in range(n - k + 1):
            span = range(i, i + k)
            if any(x in consumed for x in span):
                continue
            if [tokens[x].text for x in span] == words:
                runs.append((i, i + k))
    return sorted(runs, key=lambda run: (run[0] - run[1], run[0]))


def _bound_payload(consumed, tokens, marker, grounder):
    """Ground a bound whose ``marker`` (a ``(i, j)`` token span) sits either *before*
    its payload (a leading marker: "until <date>", "timp de <duration>") or *after*
    it (a postposed marker: Estonian "<duration> jooksul", Frisian "<duration>
    lang").
    """
    i, j = marker
    n = len(tokens)

    # leading: payload is the unconsumed run to the right of the marker
    lo, hi = j, n
    while lo < hi and lo in consumed:
        lo += 1
    with _as_text([t for t in tokens[lo:hi] if t.index not in consumed]) as tail:
        hit = grounder(tail) if tail else None
    if hit is not None:
        bound, rest = hit
        # the words after the bound are not part of it: "for two weeks twice a day"
        rest, unread = rest.split(), set()
        for t in reversed(tokens[lo:hi]):
            if t.index in consumed:
                continue
            words = t.raw.split()
            if rest[-len(words):] != words:
                break
            del rest[-len(words):]
            unread.add(t.index)
        return bound, set(range(i, n)) - unread

    # postposed: payload is the unconsumed run to the left of the marker
    hi2 = i
    lo2 = hi2
    while lo2 - 1 >= 0 and (lo2 - 1) not in consumed:
        lo2 -= 1
    with _as_text([t for t in tokens[lo2:hi2] if t.index not in consumed]) as head:
        hit = grounder(head) if head else None
    if hit is not None:
        return hit[0], set(range(lo2, j))
    return None


def _range_words(rec, consumed, ctx, text, lang, anchor):
    """The tokens of the unconsumed "until" words that join the two bounds of a range,
    the tokens of its left bound with its lead word, and the span reading of the
    range.

    In "every friday until june" the until word has no left bound, so it bounds the rule.
    """
    tokens = ctx.tokens
    runs = _marker_runs(tokens, ctx.until_words, consumed)
    last = max((i for i, _ in runs), default=0)
    # a left bound needs a word of its own before the until word
    if all(k in consumed for k in range(last)):
        return frozenset(), frozenset(), None
    _, held = _apply_clock(rec, consumed, ctx, text, lang, anchor)
    if all(k in held for k in range(last)):
        return frozenset(), frozenset(), None
    rest = list(text)
    for t in tokens:
        if t.index in held:
            rest[t.char_start:t.char_end] = " " * (t.char_end - t.char_start)
    rest = "".join(rest)
    got = read(rest, lang, anchor, first=True)
    if not got or got[0].kind != "span" or None in (got[0].left, got[0].right):
        return frozenset(), frozenset(), None
    span = got[0]
    first = next(t.index for t in tokens if t.char_start >= span.chars[0])
    for lead in _conn_surfaces(ctx.spec, "between", _RANGE_BETWEEN) \
            + _conn_surfaces(ctx.spec, "from", _RANGE_FROM):
        at = first - len(lead)
        if (at >= 0 and [t.text for t in tokens[at:first]] == lead
                and not held.intersection(range(at, first))):
            first = at
            break
    # da "fra 13 til 15": a bound that is only a clock has no place of its own
    if None in (span.left.chars, span.right.chars):
        return frozenset(), frozenset(), None
    # "before christmas" names no day a range starts on
    if any(j == first for _, j in _marker_runs(tokens, ctx.before_words, held)):
        return frozenset(), frozenset(), None
    # the until word joins the range when the words between its bounds are
    # that word, or a "to" word of the locale that starts with it
    lo, hi = span.left.chars[1], span.right.chars[0]
    gap = [t.index for t in tokens if t.index not in held
           and lo <= t.char_start and t.char_end <= hi]
    if not gap or all(i != gap[0] for i, _ in runs):
        return frozenset(), frozenset(), None
    joints = [[t.text for t in tokens[i:j]] for i, j in runs]
    if ([tokens[k].text for k in gap]
            not in joints + _conn_surfaces(ctx.spec, "to", _RANGE_TO)):
        return frozenset(), frozenset(), None
    return frozenset(gap), frozenset(
        k for k in range(first, gap[0]) if k not in held), span


def _ground_until(text, ctx, lang, anchor):
    """The span named by the bound and the words it leaves, or ``None``."""
    # An "until" payload may carry a leading "before" ("until before christmas"), which extract_timespan reads
    # as an open range and so would emit UNTIL=anchor. Strip the before-word so it equals "until christmas".
    stripped = text
    low = text.lower().split()
    for words in sorted((surf.lower().split() for surf in ctx.before_words),
                        key=len, reverse=True):
        k = len(words)
        if k and low[:k] == words:
            stripped = " ".join(text.split()[k:])
            break
    # the until word is the cue that keeps a homograph date word ("bis August")
    readings = reading.read(stripped, lang, anchor, first=True, endpoint=True)
    if not readings:
        return None
    got = readings[0]
    if got.kind == "span":
        span, rem = got.span, got.remainder
    else:
        res = _point_result(stripped, got.tokens, got.span, got.claimed,
                            got.match, _timespan_engine(lang), anchor)
        if res is None:
            return None
        # a time with no day recurs with the rule and does not end it
        # ("every monday before 9 am", "every day until the evening")
        if _names_no_day(got, ctx.spec):
            return None
        span, rem = res
    if rem and _is_whole_duration(stripped, lang):
        return None
    left = f" {rem.lower()} "
    if stripped != text or any(f" {w.lower()} " in left for w in ctx.before_words):
        # "until before june 26", "until just before june 26" leave that day out
        span = DateSpan(span.start, span.start)
    return span, rem


def _has_fraction(token):
    return token.is_number and _whole(token) is None


def _day_leads(ctx):
    """The words that name a day before its number: "on", "day"."""
    return ctx.on_words | {w for w, unit in ctx.units.items() if unit == "day"}


def _day_is_cut(ctx, end):
    """Whether the day slot after ``end`` holds a number with a fraction: "on the
    5.5", "may 2.5".  In "on the 2.5 hour call" and "january 1.5 mile run" the
    number counts the word after it."""
    t = ctx.tokens
    leads = _day_leads(ctx)
    gap = leads | ctx.articles | ctx.in_words | set(ctx.months)
    k = end
    while k < len(t) and t[k].text in gap:
        k += 1
    if k == len(t) or not _has_fraction(t[k]):
        return False
    follow = t[k + 1].text if k + 1 < len(t) else None
    return follow not in ctx.units and (
        follow is None or follow in ctx.months or follow in ctx.of_words
        or any(tok.text in leads for tok in t[end:k])
        or k == end > 1 and t[k - 1].text in ctx.months
        and t[k - 2].text in leads)


def _recurs_on_a_cut_day(rec, consumed, ctx):
    """Whether a monthly or yearly rule that names no day stands beside a day slot
    with a fraction: "every month on the 5.5", "the 5.5 of every month"."""
    if (not isinstance(rec, Recurrence)
            or rec.freq not in ("MONTHLY", "YEARLY")
            or rec.bymonthday or rec.byday):
        return False
    t = ctx.tokens
    k = start = min(consumed)
    while k and (t[k - 1].text in ctx.of_words or t[k - 1].text in ctx.articles
                 or t[k - 1].text in ctx.months):
        k -= 1
    if k and _has_fraction(t[k - 1]):
        if k < start and (t[k].text in ctx.of_words
                          or t[k].text in ctx.months):
            return True  # "the 5.5 of", "2.5 may"
        lead = k - 2
        leads = _day_leads(ctx) | set(ctx.months)
        while lead > 0 and t[lead].text in ctx.articles - leads:
            lead -= 1
        if lead >= 0 and t[lead].text in leads:
            return True  # "on the 5.5 every month"
    return _day_is_cut(ctx, max(consumed) + 1)


def _apply_bounds(rec, consumed, ctx, lang, anchor, range_words):
    """Fold a trailing ``until <date>`` (-> UNTIL) or ``for <duration>`` (-> COUNT)
    bound onto ``rec``, extending ``consumed`` over the words it reads. The
    third result records whether "until" named a single day without a time.

    A bound the engine cannot ground stays in the remainder.  Markers may be
    multi-word ("timp de") and postposed (fi "asti"); the leading reading is tried first.
    """
    from dataclasses import replace as _replace
    tokens = ctx.tokens
    ground_until = partial(_ground_until, ctx=ctx, lang=lang, anchor=anchor)

    def _calendar(text):
        # a length with a month or a year counts only from an anchor
        return extract_duration(text, lang) is None

    def _another_start(text):
        # a day other than the anchor's ("starting march 1"), from which a
        # calendar length would count to a different number of days; a clock
        # time ("at 9 am") names when in the day, not the start
        got = extract_timespan(text, lang, anchor=anchor) if text else None
        if got is None:
            return False
        start, end = got.span.start, got.span.end
        return (end - start >= timedelta(days=1)
                and (start.year, start.month, start.day)
                != (anchor.year, anchor.month, anchor.day))

    def _ground_count(text):
        # UNTIL wins over a later COUNT: RFC 5545 allows one of the two
        if rec.until is not None:
            return None
        dur = extract_duration(text, lang, anchor=anchor)
        if dur is None or (dur.remainder and _calendar(text)
                           and _another_start(dur.remainder)):
            return None
        if not isinstance(rec, Recurrence):
            # a holiday stream has no COUNT: the length ends at an UNTIL
            return _replace(rec, until=anchor + dur[0]), dur.remainder
        count = _count_from_duration(rec.freq, dur[0], rec.interval)
        if count is None:
            return None
        return _replace(rec, count=count), dur.remainder

    until_day = False
    groups = ((ctx.until_words, ground_until),
              (ctx.before_words, ground_until),
              (ctx.for_words, _ground_count))
    for surfaces, grounder in groups[:1] if range_words else groups:
        for marker in _marker_runs(tokens, surfaces, consumed):
            if surfaces is ctx.until_words and marker[0] in range_words:
                continue
            # nb "for å høre" is "in order to hear", not "before"
            if (surfaces is ctx.before_words and marker[1] < len(tokens)
                    and tokens[marker[1]].text in ctx.infinitive_words):
                continue
            got = _bound_payload(consumed, tokens, marker, grounder)
            if got is not None:
                bound, extra = got
                if grounder is ground_until:
                    until, day = bound.start, timedelta(days=1)
                    # "until the end of june" is until the last day of june
                    if bound.end - until > day and any(
                            ctx.spec.period_parts.get(tokens[k].text) == "late"
                            for k in extra - consumed - set(range(*marker))):
                        until = bound.end - day
                    rec = _replace(rec, until=until)
                    until_day = (surfaces is ctx.until_words
                                 and bound.end - until == day)
                    consumed = consumed | extra
                    break
                rest = " ".join(t.raw for t in tokens
                                if t.index not in consumed | extra)
                length = " ".join(tokens[k].raw for k in sorted(extra - consumed))
                if _calendar(length) and _another_start(rest):
                    # the calendar length counted from the anchor, but the
                    # text names another start, so the bound stays unread
                    break
                rec, consumed = bound, consumed | extra
                break

    # A trailing "<N> times" on a complete rule is a total COUNT ("every day 3 times" -> COUNT=3), unlike a rate
    # ("3 times a day"), which is refused upstream. The number sits right before the count word and no
    # temporal word follows; "0 times" is declined.
    n = len(tokens)
    # COUNT and UNTIL are mutually exclusive in RFC 5545: if an explicit bound
    # already set UNTIL ("every day 5 times until March"), do NOT also add the
    # trailing count -- that would build an invalid rule and raise out of the
    # public extractor.  UNTIL wins; the "N times" stays in the remainder.
    if (ctx.count_words and isinstance(rec, Recurrence)
            and rec.count is None and rec.until is None and not range_words):
        for i in range(n):
            if i in consumed or tokens[i].text not in ctx.count_words:
                continue
            p = i - 1
            if p < 0 or p in consumed or not tokens[p].is_number:
                continue
            if any(k not in consumed for k in range(i + 1, n)):
                continue  # "<N> times a day": a per-period rate, not a total
            cnt = _whole(tokens[p])
            if cnt is None or cnt < 1:
                break  # "0 times", "2.5 times": no COUNT
            rec = _replace(rec, count=cnt)
            consumed = consumed | {p, i}
            break

    return rec, consumed, until_day


@contextmanager
def _as_text(words, lead=""):
    """``words`` as a text of their own, with ``lead`` before them.  A "d" that
    joins a clock in the whole text keeps that mark: kab "lxemsa d ɛecra n
    ddqayeq ar lexmis"."""
    at, marks = len(lead) + bool(lead), []
    for t in words:
        if t.joins_clock:
            marks.append(at)
        at += len(t.raw) + 1
    with clock_joins_at(marks):
        yield " ".join([*filter(None, [lead]), *(t.raw for t in words)])


@contextmanager
def _as_cut(text, words, lead=""):
    """The part of ``text`` from the first to the last of ``words``, as in
    :func:`_as_text`."""
    start = words[0].char_start
    at = len(lead) + bool(lead) - start
    with clock_joins_at(t.char_start + at for t in words if t.joins_clock):
        yield " ".join([*filter(None, [lead]), text[start:words[-1].char_end]])


def _apply_range_bound(rec, consumed, ctx, lang, anchor, range_words):
    """Fold a stranded "from A to B" / "between A and B" range clause onto ``rec``,
    extending ``consumed`` over the words it reads.

    A weekday range folds into BYDAY (inclusive, wraps: friday..monday); any
    other range sets UNTIL from its right end and clears COUNT (RFC 5545 allows
    one of them).  R94: a sentence may hold more than one range clause, so this
    loops until a scan claims nothing.  A bare-number range ("from 1 to 2") never
    grounds a date; :func:`_apply_clock` may read it later.
    """
    from dataclasses import replace as _replace
    if isinstance(rec, (HolidayRecurrence, JurisdictionHolidays)):
        return rec, consumed, None
    bounded = rec.until is not None
    if bounded and not range_words - consumed:
        return rec, consumed, None
    start = None

    tokens = ctx.tokens
    spec = ctx.spec
    n = len(tokens)
    leads = _conn_surfaces(spec, "between", _RANGE_BETWEEN) \
        + _conn_surfaces(spec, "from", _RANGE_FROM)
    mids = _conn_surfaces(spec, "to", _RANGE_TO) \
        + _conn_surfaces(spec, "and", ("and",))
    own_to = _conn_surfaces(spec, "to", ())

    def _match(i, words):
        k = len(words)
        if not words or i + k > n or any((i + x) in consumed for x in range(k)):
            return None
        return i + k if [tokens[i + x].text for x in range(k)] == words else None

    # Lead positions are tried rightmost first. With two "from A to B" clauses ("every monday from 9 to 5 from
    # june to august"), leftmost-first swallows the second clause's endpoint and grounds UNTIL off the clock
    # clause. The date clause is the last one, so it grounds first and the clock clause is left for
    # :func:`_apply_clock`. The scan re-runs after every successful claim.
    while True:
        claimed = False
        for i in reversed(range(n)):
            if i in consumed:
                continue
            j = next((m for lead in leads
                      if (m := _match(i, lead)) is not None), None)
            if j is None:
                continue
            for k in range(j, n):
                if k in consumed:
                    continue
                m = next((r for mid in mids
                          if (r := _match(k, mid)) is not None), None)
                if m is None:
                    continue
                left = [t for x, t in enumerate(tokens[j:k])
                        if (j + x) not in consumed]
                # the right endpoint's span stops at the next unclaimed
                # lead ("from"/"between") if there is one -- otherwise a
                # further stranded clause further right in the sentence
                # ("... from june to august from 1 to 2") gets swallowed
                # into THIS clause's payload text and corrupts the date it
                # grounds (R94).
                right_end = next(
                    (p for p in range(m, n)
                     if p not in consumed
                     and any(_match(p, lead) is not None for lead in leads)),
                    n)
                right = [t for x, t in enumerate(tokens[m:right_end])
                         if (m + x) not in consumed]
                if not left or not right:
                    continue
                # a "to" word after a range word ("de junio hasta agosto a
                # las 9") starts the clock, not the right bound of the range
                if range_words.intersection(range(j, k)):
                    continue

                if (len(left) == 1 and len(right) == 1
                        and left[0].text in ctx.weekdays
                        and right[0].text in ctx.weekdays):
                    if k in range_words:
                        if rec.byday and not any(_match(k, w) for w in own_to):
                            continue
                    elif bounded:
                        continue
                    start_wd = ctx.weekdays[left[0].text]
                    end_wd = ctx.weekdays[right[0].text]
                    days = []
                    d = start_wd
                    while True:
                        days.append(d)
                        if d == end_wd:
                            break
                        d = (d + 1) % 7
                    existing = {wd for _, wd in rec.byday}
                    if existing:
                        # A weekday-set base ("every weekday" = MO-FR) must INTERSECT with a from/to weekday range, not union
                        # onto it ("every weekday from friday to monday" must not grow to 7 days). An empty intersection
                        # ("from saturday to sunday") can never fire, so decline.
                        keep = [wd for wd in days if wd in existing]
                        if not keep:
                            decline("the range from "
                                    f"{_WEEKDAY_NAMES_FULL[start_wd]} to "
                                    f"{_WEEKDAY_NAMES_FULL[end_wd]} holds no day the rule allows")
                            return (_NEVER_OCCURS, consumed | set(range(i, n)),
                                    None)
                        rec = _replace(rec, byday=tuple((None, wd) for wd in keep))
                    else:
                        added = tuple((None, wd) for wd in days)
                        rec = _replace(rec, byday=rec.byday + added)
                    consumed = consumed | set(range(i, n))
                    claimed = True
                    break

                if bounded or k in range_words:
                    continue

                # A bare-number range ("from 1 to 2") has no calendar meaning and looks like a stray clock clause.
                # Decline it (left for :func:`_apply_clock`) and keep scanning leftward for a real date candidate.
                if all(t.is_number for t in left) and all(t.is_number for t in right):
                    continue

                token = _period_stays_apart.set(True)
                try:
                    with _as_text(right) as right_text:
                        got = extract_timespan(right_text, lang, anchor=anchor)
                finally:
                    _period_stays_apart.reset(token)
                # ru "с десяти и до одиннадцати": "до" opens a range at the anchor
                if got is None or got.span.start == anchor:
                    continue
                # a time of the day recurs with the rule and does not end it:
                # "from ten in the evening to seven in the morning"
                sides = []
                for words in (left, right):
                    with _as_text(words) as side_text:
                        sides.append(reading.read(
                            side_text, lang, anchor, first=True, endpoint=True))
                opens, ends = (any(_names_no_day(side, spec) for side in side_reads or ())
                               for side_reads in sides)
                if ends:
                    continue
                # UNTIL ends with the right bound, at the end of the span
                # that the whole clause reads; a right bound with a clock
                # keeps the start of its date
                clause = None
                u = got.span.start
                if not any((u.hour, u.minute, u.second, u.microsecond)):
                    clause = extract_timespan(
                        " ".join(t.raw for x, t in enumerate(tokens[i:right_end])
                                 if (i + x) not in consumed),
                        lang, anchor=anchor)

                # R98: a second genuine date-range candidate claiming UNTIL for the same rule ("every day from june to
                # august from september to october") is ambiguous and nothing prefers either bound, so decline the
                # whole extraction (as the empty-intersection decline above).
                if rec.until is not None:
                    return None, consumed | set(range(i, n)), None

                if clause is None or clause.remainder:
                    rec = _replace(rec, until=got.span.start, count=None)
                else:
                    rec = _replace(rec, until=clause.span.end, count=None)
                    start = clause.span.start
                # "from 9 am to friday": the hour is left for :func:`_apply_clock`
                consumed = consumed | set(range(k if opens else i, n))
                claimed = True
                break
            if claimed:
                break
        if not claimed:
            break
    return rec, consumed, start


def _apply_range_reading(rec, consumed, ctx, lang, anchor, range_words, left,
                         span):
    """Ground the range words that no weekday range read as a date range."""
    if (isinstance(rec, (HolidayRecurrence, JurisdictionHolidays))
            or rec.until is not None):
        return rec, consumed, None
    from dataclasses import replace as _replace
    tokens = ctx.tokens
    ground_until = partial(_ground_until, ctx=ctx, lang=lang, anchor=anchor)
    for marker in _marker_runs(tokens, ctx.until_words, consumed):
        if marker[0] not in range_words:
            continue
        got = _bound_payload(consumed, tokens, marker, ground_until)
        if got is None:
            continue
        bound, extra = got
        if bound.start != span.right.span.start:
            return _replace(rec, until=bound.start), consumed | extra | left, None
        return (_replace(rec, until=span.span.end), consumed | extra | left,
                span.span.start)
    return rec, consumed, None


def _apply_year_scope(rec, consumed, ctx, lang, anchor):
    """Fold a trailing whole-YEAR scope ("next year", "this year", "in 2027", a bare
    "2028") onto ``rec`` as ``UNTIL``, extending ``consumed`` over the words it
    reads, instead of stranding it in the remainder.

    UNTIL is the span's end, so "next year" and "until 2028" give the same
    instant.  Recurrence has no DTSTART, so only the upper edge is kept.  An existing
    UNTIL/COUNT wins; on a holiday rule the extraction refuses.
    """
    from dataclasses import replace as _replace
    tokens = ctx.tokens
    n = len(tokens)
    hi = n
    lo = hi
    while lo - 1 >= 0 and (lo - 1) not in consumed:
        lo -= 1
    if lo >= hi:
        return rec, consumed
    tail = " ".join(t.raw for t in tokens[lo:hi] if t.index not in consumed)
    if not tail.strip():
        return rec, consumed
    got = extract_timespan(tail.strip(), lang, anchor=anchor)
    if got is None or got[1] != "":
        return rec, consumed
    span = got[0]
    start, end = span.start, span.end
    if not (start.month == 1 and start.day == 1
            and end.month == 1 and end.day == 1
            and end.year == start.year + 1):
        return rec, consumed
    if isinstance(rec, (HolidayRecurrence, JurisdictionHolidays)):
        return None, consumed | set(range(lo, hi))
    if rec.until is not None or rec.count is not None:
        return rec, consumed
    if len(rec.bymonth) == 1 and len(rec.byday) == 1 and rec.byday[0][0]:
        (n, weekday), month = rec.byday[0], rec.bymonth[0]
        if _month_weekday(start.year, month, weekday, n) is None:
            decline(ordinal_cap(n, weekday, month, start.year))
    rec = _replace(rec, until=end)
    return rec, consumed | set(range(lo, hi))


def _count_from_duration(freq, td, interval=1):
    """Occurrence count a duration spans at ``freq`` and ``interval``.

    DAILY counts day 0, so ``ceil(d / interval)``: "every 2 days for a year" is
    183.  MONTHLY/YEARLY give ``None``: a length in days is no count of months.
    """
    if freq == "DAILY":
        return -(-td.days // interval) or None
    if freq == "WEEKLY":
        return -(-(td.days // 7) // interval) or None
    return None


@dataclass(frozen=True)
class _RecurCtx:
    tokens: tuple
    every: set
    other: set
    weekday_word: set
    #: the same class nouns as word lists, for the ones of several words (es
    #: "día laborable", fr "jour de semaine")
    weekday_surfaces: list
    weekday_count_word: set
    business: set
    articles: set
    of_words: set
    freq: dict
    units: dict
    weekdays: dict
    months: dict
    rel_markers: dict
    until_words: set = frozenset()
    #: "before" reads the SAME as "until" in a recurrence tail -- "every
    #: monday before christmas" binds UNTIL exactly like "every monday until
    #: christmas" does (mirrors the bare-timespan side, where "before
    #: <holiday>" is also an open range ending at the holiday).  See
    #: :func:`_apply_bounds`.
    before_words: set = frozenset()
    infinitive_words: set = frozenset()
    for_words: set = frozenset()
    at_words: set = frozenset()
    weekend_word: set = frozenset()
    on_weekend_word: set = frozenset()
    weekend_start: int = 5
    on_words: set = frozenset()
    once_words: set = frozenset()
    per_words: set = frozenset()
    habitual_words: set = frozenset()
    and_words: set = frozenset()
    rate_words: set = frozenset()
    count_words: set = frozenset()
    quarter_word: set = frozenset()
    holidays: dict = None
    jurisdictions: dict = None
    #: the "to" of the "<ordinal> to last" / "next to last" idiom ("the
    #: second-to-last friday of every month").
    to_words: set = frozenset()
    #: "to" words that join two weekdays into a range (see
    #: :func:`_weekday_range_surfaces`).
    to_surfaces: tuple = ()
    #: "penultimate" -- a single-word synonym for "second-to-last".
    penult_words: set = frozenset()
    #: a SINGULAR trailing day-word ("günü" -- tr's "on <weekday>-day", one
    #: specific date) that, sitting right after a weekday already collected
    #: inside an explicitly-marked recurrence frame ("her cuma günü" --
    #: "every friday"), is pure filler and must be swallowed rather than
    #: stranded.  See ``_collect_weekdays``.
    day_word: set = frozenset()
    #: the PLURAL of ``day_word`` ("günleri") -- unlike the singular, this
    #: surface is itself the ONLY marker of a bare postposed recurring
    #: weekday ("cuma günleri" -- "on Fridays"), with no leading "her"/"on".
    #: See ``_recur_weekday_dayword_bare``.
    recur_day_word: set = frozenset()
    #: the leading word of the "next to last" idiom ("next" -- distinct from
    #: the REL_MARKER "next" which shifts a whole scope by +1).
    ntolast_next_words: set = frozenset()
    holiday_words: set = frozenset()
    holiday_qualifiers: set = frozenset()
    holiday_all_words: set = frozenset()
    in_words: set = frozenset()
    #: a leading word of the "om de <unit>" interval idiom (nl) -- a
    #: same-meaning ALTERNATE to ``every`` that, unlike it, requires the
    #: article directly after it (matched positionally in ``_recur_every``,
    #: not folded into ``every`` itself, so it never swallows the
    #: unrelated "at" sense the same surface also carries, e.g. nl "om 3
    #: uur"/"at 3 o'clock").
    om_de_words: set = frozenset()
    #: the "from" lead already used to open a bounded/open range ("de"/"desde"
    #: pt/es, "de"/"depuis" fr) -- reused, not new vocabulary, to read the
    #: repeated-numeral interval idiom "de N em N <unit>" ("de quinze em
    #: quinze dias"). See :func:`_recur_repeated_numeral`.
    from_words: set = frozenset()
    #: the character spans of the frequency words with a number or a prefix written onto them whose
    #: rhythm the locale does not give ("2- bis 3-täglich"); see :func:`_join_freq_words`.
    unread_freq: list = field(default_factory=list)
    lang: str = "en"
    anchor: Optional[datetime] = None
    #: the *pre-fold* token stream (numbers not yet merged across ``and``).
    #: A finder that must see an ordinal *list* -- "first and third monday" --
    #: reads this, because the number fold collapses that run to a single token
    #: before any folded-stream finder sees it (the same reason range detection
    #: reads the pre-fold stream).
    pretokens: tuple = ()
    #: the spec, kept so a pre-fold finder can fold a lone ordinal on its own.
    spec: object = None


def _weekday_range_surfaces(spec):
    """The "to" words that join two weekdays into a range."""
    until_heads = {w[0] for w in _conn_surfaces(spec, "until", ("until", "till"))}
    and_words = _and_words(spec)
    return tuple(w for w in _conn_surfaces(spec, "to", _RANGE_TO)
                 if w[0] not in until_heads
                 or (len(w) == 1 and w[0] in and_words))


def _recur_ctx(text, lang, anchor):
    """Build the recurrence context for ``text`` -- the shared input every finder reads."""
    engine = _timespan_engine(lang)
    spec = engine.spec
    C = spec.connectors
    tokens, freq, unread_freq = _join_freq_words(engine.tokenize(text), text,
                                                 _freq_map(C), engine)
    ctx = _RecurCtx(
        tokens=tokens,
        every=set(C.get("every", ())),
        other=set(C.get("recur_other", ())),
        weekday_word=set(C.get("weekday", ())),
        weekday_surfaces=_conn_surfaces(spec, "weekday", ()),
        weekday_count_word=set(C.get("weekday_count", ())),
        business=set(C.get("business", ())),
        articles=_article_words(spec),
        of_words=set(C.get("of", ())),
        freq=freq,
        unread_freq=unread_freq,
        units=spec.units,
        weekdays=spec.weekdays,
        months=spec.months,
        rel_markers=spec.rel_markers,
        until_words=set(C.get("until", ())),
        before_words=set(C.get("before", ())),
        infinitive_words=spec.infinitive_words,
        for_words=set(C.get("recur_for", ())),
        at_words=set(C.get("at", ())),
        weekend_word=set(C.get("weekend", ())),
        on_weekend_word=set(C.get("on_weekend", ())),
        weekend_start=spec.conventions.weekend_start,
        on_words=set(C.get("on", ())),
        once_words=set(C.get("recur_once", ())),
        per_words=set(C.get("recur_per", ())),
        habitual_words=set(C.get("recur_habitual", ())),
        and_words=set(C.get("and", ())),
        rate_words=set(C.get("recur_rate", ())),
        count_words=set(C.get("recur_count", ())),
        quarter_word=set(C.get("quarter_word", ())),
        holidays=dict(spec.holidays),
        jurisdictions=dict(spec.jurisdictions),
        holiday_words=set(C.get("holiday_word", ())),
        holiday_qualifiers=set(C.get("holiday_qualifier", ())),
        holiday_all_words=set(C.get("recur_holiday_all", ())),
        in_words=set(C.get("in", ())),
        om_de_words=set(C.get("recur_om_de", ())),
        from_words=set(C.get("from", ())),
        to_words=set(w for words in _conn_surfaces(spec, "to", _RANGE_TO)
                     for w in words if len(words) == 1),
        to_surfaces=_weekday_range_surfaces(spec),
        penult_words=set(C.get("penult", ())),
        ntolast_next_words=set(C.get("ntolast_next", ())),
        day_word=set(C.get("weekday_word", ())),
        recur_day_word=set(C.get("recur_weekday_word", ())),
        lang=lang,
        anchor=anchor,
        pretokens=pretokens(text, spec),
        spec=spec,
    )
    return ctx


#: the hyphens that join two parts of one word
_HYPHENS = ("-", "\u2010", "\u2011")


def _freq_map(connectors):
    """Lone frequency adverbs -> ``(FREQ, interval)``.

    "biweekly" is every two weeks, the more common sense in Merriam-Webster's
    usage note; the "twice a week" sense is not read (it needs a count per
    period, which RRULE has no part for).  "quarterly" is every three months.
    """
    out = {}
    for key, freq in (("freq_daily", "DAILY"), ("freq_weekly", "WEEKLY"),
                      ("freq_monthly", "MONTHLY"), ("freq_yearly", "YEARLY")):
        for s in connectors.get(key, ()):
            out[s] = (freq, 1)
    for s in connectors.get("freq_biweekly", ()):
        out[s] = ("WEEKLY", 2)
    for s in connectors.get("freq_quarterly", ()):
        out[s] = ("MONTHLY", 3)
    return out


def _join_freq_words(tokens, text, freq, engine):
    """``(tokens, freq, unread)`` with a frequency word and the number or prefix written
    onto it as one token: de "14-täglich", "2-wöchentlich", en "bi-weekly".

    The number counts the periods when the locale lists the word in ``freq_joined``, as
    it does in one word: de "dreimonatlich", nl "driemaandelijks".  ``unread`` has the
    character spans of the other joined words, because "2- bis 3-täglich" and
    "semi-weekly" are not every day or every week.
    """
    from chronologia.extract.numfold_engine import reindex
    joined = engine.spec.connectors.get("freq_joined", ())
    prefixes = engine.spec.connectors.get("freq_prefix", ())
    # "3 bis 4-wöchentlich", "2 oder 3-wöchentlich"
    joints = (_conn_surfaces(engine.spec, "to", ())
              + [[word] for word in engine.spec.alarm_joiners])
    freq, unread, out = dict(freq), [], []

    def gap(a, b):
        return text[a.char_end:b.char_start]

    def count_in(word):
        """The whole number that ``word`` spells, or ``None``."""
        read = engine.tokenize(word)
        if len(read) == 1 and read[0].is_number and not read[0].ordinal:
            return _whole(read[0])
        return None

    def add(word, count, ending):
        """Put ``word`` in the stream, with its rhythm."""
        before = out[-1] if out else None
        # the first number of "1-2-täglich", "2- bis 3-täglich"
        if before is not None and gap(before, word).strip() \
                and " " not in gap(before, word):
            low = before
        elif len(out) > 1 and gap(out[-2], before).startswith("- "):
            low = out[-2]
        else:
            low = next((out[-len(words) - 1] for words in joints
                        if len(out) > len(words) and out[-len(words) - 1].is_number
                        and [t.text for t in out[-len(words):]] == words), None)
        if word.text not in freq or low is not None:
            if count and ending in joined and low is None:
                unit = freq[ending][0]
                freq[word.text] = (("WEEKLY", count // 7)
                                   if unit == "DAILY" and count % 7 == 0
                                   else (unit, count))
            else:
                freq.pop(word.text, None)
                unread.append(((low or word).char_start, word.char_end))
        out.append(word)

    for t in tokens:
        ending = next((w for w in joined
                       if t.text.endswith(w) and t.text != w), None)
        if ending is not None and t.text not in freq \
                and (count := count_in(t.text[:-len(ending)])):
            add(t, count, ending)
            continue
        first = out[-1] if t.text in freq and out else None
        if first is not None and (gap(first, t) in _HYPHENS
                                  or joined and first.is_number and not gap(first, t)):
            count = _whole(first) if first.is_number else count_in(first.text)
            if first.is_number or count or first.text in prefixes:
                out.pop()
                add(replace(first, text=f"{first.text}-{t.text}",
                            raw=text[first.char_start:t.char_end], is_number=False,
                            value=None, char_end=t.char_end,
                            trailing_hyphen=t.trailing_hyphen), count, t.text)
                continue
        out.append(t)
    return reindex(out), freq, unread


def _weekend_byday(ctx):
    """The locale's weekend as a ``BYDAY`` tuple.

    The two days from the locale's ``weekend_start``.
    """
    s = ctx.weekend_start
    return ((None, s % 7), (None, (s + 1) % 7))


def _weekday_here(ctx, tok, plural_ok):
    """The weekday a token names, optionally allowing a derived ``-s`` plural.

    Plurals are licensed only by position (an ``every`` frame with an ordinal or
    "last"): pt "domingos" is also a surname, so it is not global vocabulary.
    """
    wd = ctx.weekdays.get(tok.text)
    if wd is not None or not plural_ok:
        return wd
    s = tok.text
    return ctx.weekdays.get(s[:-1]) if s.endswith("s") else None


def _ntolast_ordn(ctx, t, li):
    """Whether the "last" token at ``t[li]`` is really the tail of an "<ordinal> to
    last" / "next to last" idiom -- "the second-to-last friday of every month" (-2),
    "the third-to-last ..." (-3), "the next-to-last ..." (-2, same idiom as "second-
    to-last").
    """
    if li - 1 < 0 or t[li - 1].text not in ctx.to_words:
        return None
    k = li - 2
    if k < 0:
        return None
    if t[k].is_number:
        v = int(t[k].value)
        return (-v, k) if 2 <= v <= 4 else None
    if t[k].text in ctx.ntolast_next_words:
        return -2, k
    return None


def _workweek(spec):
    """The locale's business weekdays as a ``BYDAY`` set: the week without its two
    weekend days.
    """
    ws = spec.conventions.weekend_start
    return tuple((None, k) for k in range(7) if k not in (ws, (ws + 1) % 7))


def _recur_scoped_ordinal(ctx):
    """A ``scoped_ordinal`` match read as a rule: "the last friday of every month", "the
    sixth monday of every month", "the last business day of every month", "der dritte
    Werktag jedes Monats", "every 2nd last friday of the year", "the first and third
    monday of every month".
    """
    hit = _ordinal_list(ctx)
    if hit is not None:
        return hit
    t = ctx.tokens
    if not any(tok.text in ctx.every or tok.text in ctx.business
               or tok.text in ctx.weekday_word
               or tok.text in ctx.weekdays for tok in t):
        return None
    for m in _timespan_engine(ctx.lang).matcher.match(t):
        slots = m.slots
        if m.construction != "scoped_ordinal" or not (
                "WEEKDAY" in slots or "BDAY" in slots):
            continue
        scope_tok = slots.get("SCOPE_UNIT")
        scope = ctx.units.get(scope_tok.text) if scope_tok is not None else None
        start = m.span[0]
        while start > 0 and (t[start - 1].text in ctx.articles
                             or t[start - 1].text in ctx.every):
            start -= 1
        lead = t[start - 1] if start > 0 else None
        ord_tok = slots.get("ORD")
        if (("EVERY" in slots or "BDAY" in slots) and scope in (None, "month")
                and not (lead is not None and (
                    lead.is_number or lead.text in ctx.to_words))):
            got = _every_month_rule(ctx, m, set(range(start, m.span[1])))
            if got is not None:
                return got
            continue
        got = _scoped_rule(ctx, m, scope, start)
        if got is not None:
            return got
    return _token_ordinal(ctx)


def _token_ordinal(ctx):
    """"<n|last> <weekday|class noun> of [the|a|every] (month|<month>|year)" in a shape
    no ``scoped_ordinal`` order matches: "the 0th monday of the month", "the 25th
    weekday of a month", fy "de lêste freed fan de moanne".
    """
    t = ctx.tokens
    for w in range(1, len(t) - 2):
        lead = t[w - 1]
        if lead.is_number and lead.value == int(lead.value):
            n = int(lead.value)
        elif ctx.rel_markers.get(lead.text) == -1:
            n = -1
        else:
            continue
        business = t[w].text in ctx.weekday_word
        unit = "business day" if business else ctx.weekdays.get(t[w].text)
        if (unit is None or t[w].text in ctx.weekday_count_word
                or t[w + 1].text not in ctx.of_words):
            continue
        r = w + 2
        while r < len(t) and (t[r].text in ctx.every or t[r].text in ctx.articles
                              or ctx.rel_markers.get(t[r].text, 1) == 0):
            r += 1
        if r == len(t):
            continue
        month = ctx.months.get(t[r].text)
        scope = ctx.units.get(t[r].text)
        if month is not None or scope == "month":
            reason = ordinal_cap(n, unit, month, zero=True)
        elif scope == "year":
            reason = ordinal_cap(n, unit, per="year", zero=True)
        else:
            continue
        start = w - 1
        while start > 0 and (t[start - 1].text in ctx.articles
                             or t[start - 1].text in ctx.every):
            start -= 1
        if reason:
            decline(reason)
            return _NEVER_OCCURS, frozenset(range(start, r + 1))
        if business:
            continue
        if scope == "year":
            return _nth_weekday_of_year(n, unit), set(range(start, r + 1))
        return _nth_weekday_of_month(n, unit, month=month), set(range(start, r + 1))
    return None


def _every_month_rule(ctx, m, consumed):
    """The rule of an n-th weekday or business day of every month or of a named month,
    or ``None`` when the match names none.
    """
    slots = m.slots
    n = scoped_ordinal_n(m)
    if n is None and scoped_ordinal_split(m):
        return None
    ord_tok = slots.get("ORD")
    if n is None or "REL_MARKER" in slots or "YEAR" in slots or (
            ord_tok is not None and not ord_tok.ordinal and "BDAY" in slots):
        # one period ("of next month", "of march 2027") or a count ("5
        # business days of the month") is no rule
        return None, consumed
    month = ctx.months[slots["MONTH"].text] if "MONTH" in slots else None
    unit = ("business day" if "BDAY" in slots
            else ctx.weekdays[slots["WEEKDAY"].text])
    reason = ordinal_cap(n, unit, month, zero=True)
    if reason:
        decline(reason)
        return _NEVER_OCCURS, consumed
    if "BDAY" in slots:
        kw = {"byday": _workweek(ctx.spec), "bysetpos": (n,)}
        if month is None:
            return _build_every("monthly", **kw), consumed
        return _build_every("yearly", bymonth=month, **kw), consumed
    return _nth_weekday_of_month(n, unit, month=month), consumed


def _scoped_rule(ctx, m, scope, start):
    """The rule of "<ordinal|last> <weekday> of [every] (month|<month>|year)" with "of"
    after the weekday, or ``None`` when the match names none.
    """
    t = ctx.tokens
    slots = m.slots
    head = slots.get("WEEKDAY") or slots["BDAY"]
    business = "BDAY" in slots
    if business and ("DAYUNIT" in slots or head.text not in ctx.weekday_word
                     or head.text in ctx.weekday_count_word):
        return None
    of = head.index + 1
    if of >= len(t) or t[of].text not in ctx.of_words:
        return None
    scope_tok = slots.get("SCOPE_UNIT")
    if scope_tok is not None and scope_tok.index < head.index:
        return None     # "every year on the last sunday of october"
    month = ctx.months.get(slots["MONTH"].text) if "MONTH" in slots else None
    if month is None and scope not in ("month", "year", "week"):
        return None
    if "NTOLAST" in slots and scoped_ordinal_n(m) is None:
        return None, frozenset()     # "fifth-to-last": past the idiom's -4
    n = scoped_ordinal_n(m)
    if n is None:
        return None
    bare_last = not ({"ORD", "NTOLAST", "PENULT"} & slots.keys())
    if bare_last and ctx.rel_markers.get(t[head.index - 1].text) != -1:
        return None     # an "ordlast" surface that is no "last" marker
    if bare_last and head.index >= 2 and t[head.index - 2].text in ctx.to_words:
        found = _ntolast_ordn(ctx, t, head.index - 1)
        if found is None:
            return None, frozenset()
        n, start = found
        bare_last = False
        while start > 0 and (t[start - 1].text in ctx.articles
                             or t[start - 1].text in ctx.every):
            start -= 1
    lead = t[start - 1] if start > 0 else None
    if lead is not None and _has_fraction(lead):
        lead = None  # no interval and no occurrence number
    numeric_last = (int(lead.value) if bare_last and lead is not None
                    and lead.is_number and lead.index == head.index - 2
                    else None)
    interval = 1
    if lead is not None and lead.text in ctx.other:
        interval = 2
        start -= 1
    elif lead is not None and lead.is_number:
        interval = int(lead.value)
        start -= 1
    if interval != 1:
        while start > 0 and (t[start - 1].text in ctx.articles
                             or t[start - 1].text in ctx.every):
            start -= 1
    rel = slots.get("REL_MARKER")
    if month is None:
        end = slots["SCOPE_UNIT"].index + 1
        if scope == "week" or (rel is not None and rel.index < end
                               and ctx.rel_markers[rel.text] != 0):
            # one period ("of next year") or a week, which holds each weekday
            # once, is no rule
            return None, frozenset(range(start, end))
    else:
        end = slots["MONTH"].index + 1
    unit = "business day" if business else ctx.weekdays[head.text]
    if scope == "year":
        reason = ordinal_cap(n, unit, per="year", zero=True)
        if reason:
            decline(reason)
            return _NEVER_OCCURS, frozenset(range(start, end))
        if business:
            return (_business_day_of_year(n, ctx.spec, interval),
                    set(range(start, end)))
        return _nth_weekday_of_year(n, unit, interval), set(range(start, end))
    if numeric_last is not None:
        if numeric_last == 2:
            n = -1
        elif 3 <= numeric_last <= 4:
            n = -numeric_last
        else:
            return None, frozenset()
    reason = ordinal_cap(n, unit, month, zero=True)
    if reason:
        decline(reason)
        return _NEVER_OCCURS, frozenset(range(start, end))
    if business:
        return None
    return _nth_weekday_of_month(n, unit, month=month), set(range(start, end))


def _nth_weekday_of_year(ordn, wd, interval=1):
    """The ``ordn``-th ``wd`` of the whole calendar year.

    RFC 5545: a signed BYDAY under ``FREQ=YEARLY`` ("last monday of the year" ->
    ``BYDAY=-1MO``); ``interval`` gives ``INTERVAL=N``.
    """
    kw = {"interval": interval} if interval != 1 else {}
    return _build_every("yearly", byday=((ordn, wd),), **kw)


def _business_day_of_year(ordn, spec, interval=1):
    """The ``ordn``-th business day of the whole calendar year."""
    kw = {"interval": interval} if interval != 1 else {}
    return _build_every("yearly", byday=_workweek(spec), bysetpos=(ordn,),
                        **kw)


def _fold_group_value(ctx, group):
    """The integer a pre-fold ordinal group folds to, or ``None``."""
    if not group:
        return None
    raw = " ".join(t.raw for t in group)
    folded = fold_tokens(tuple(group), ctx.spec, raw)
    if len(folded) != 1 or not folded[0].is_number:
        return None
    val = folded[0].value
    return int(val) if float(val) == int(val) and int(val) > 0 else None


#: tokens that bound the ordinal region to the left of the weekday -- the frame
#: words that can never be part of an ordinal ("of the month", a determiner,
#: another weekday, a unit or month name).
def _list_region_stop(ctx, tok):
    # the second is the one unit whose word is also an ordinal ("second and
    # fourth tuesday"), so it stays inside the ordinal region
    return (tok.text in ctx.articles or tok.text in ctx.every
            or tok.text in ctx.of_words or tok.text in ctx.on_words
            or tok.text in ctx.weekdays
            or (tok.text in ctx.units and ctx.units[tok.text] != "second")
            or tok.text in ctx.months)


def _ordinal_list(ctx):
    """``<ord> and <ord> [and <ord>...] <weekday> [of [every] month]``.

    "the first and third monday" is one BYDAY list (RFC 5545 3.3.10:
    ``BYDAY=1MO,3MO``).  The number fold merges "first and third" into one
    token, so this finder reads ``ctx.pretokens`` and folds each group alone.
    A list cannot be an INTERVAL, so the "of the month" tail is optional.
    """
    p = ctx.pretokens
    n = len(p)
    for w in range(1, n):
        wd = ctx.weekdays.get(p[w].text)
        if wd is None:
            continue
        # the ordinal region is the block of tokens just left of the weekday,
        # bounded by the frame words that can never be part of an ordinal.
        lo = w
        while lo > 0 and not _list_region_stop(ctx, p[lo - 1]):
            lo -= 1
        block = p[lo:w]
        if not block:
            continue
        # split the block on ``and`` into list elements, folding each group.
        groups, cur = [], []
        for tok in block:
            if tok.text in ctx.and_words:
                groups.append(cur)
                cur = []
            else:
                cur.append(tok)
        groups.append(cur)
        vals = [_fold_group_value(ctx, g) for g in groups]
        if len(vals) < 2 or any(v is None for v in vals):
            continue
        # a determiner/article run may lead into the first ordinal.
        start = lo
        while start > 0 and (p[start - 1].text in ctx.articles
                             or p[start - 1].text in ctx.every):
            start -= 1
        # optional "of [the|every] month" tail after the weekday.
        end = w
        year_end = None
        r = w + 1
        if r < n and p[r].text in ctx.of_words:
            m = r + 1
            while m < n and (p[m].text in ctx.every
                             or p[m].text in ctx.articles):
                m += 1
            if m < n and p[m].text in ctx.units \
                    and ctx.units[p[m].text] == "month":
                end = m
            elif m < n and (p[m].is_number
                            or ctx.units.get(p[m].text) == "year"):
                year_end = m
        cs = p[start].char_start
        ce = p[end].char_end
        if cs is None or ce is None:
            continue
        byday = tuple((v, wd) for v in vals)
        consumed = {tok.index for tok in ctx.tokens
                    if tok.char_start is not None and tok.char_end is not None
                    and tok.char_start >= cs and tok.char_end <= ce}
        reason = next(filter(None, (ordinal_cap(v, wd) for v in vals)), None)
        if reason:
            if year_end is not None:
                ye = p[year_end].char_end
                return None, {tok.index for tok in ctx.tokens
                              if tok.char_start is not None and tok.char_end is not None
                              and tok.char_start >= cs and tok.char_end <= ye}
            decline(reason)
            return _NEVER_OCCURS, consumed
        return _build_every("monthly", byday=byday), consumed
    return None


def _of_month_tail(ctx, r):
    """End index after an optional ``of [the|every] month`` tail at ``r``."""
    t = ctx.tokens
    n = len(t)
    if r < n and t[r].text in ctx.of_words:
        k = r + 1
        while k < n and (t[k].text in ctx.articles or t[k].text in ctx.every):
            k += 1
        if k < n and t[k].text in ctx.units and ctx.units[t[k].text] == "month":
            return k + 1
    return r


def _of_month_name_tail(ctx, r):
    """``of <month name>`` at ``r`` -> ``(month, end)``, or ``None`` when there is no
    such tail.
    """
    t = ctx.tokens
    n = len(t)
    if r < n and t[r].text in ctx.of_words:
        k = r + 1
        while k < n and t[k].text in ctx.articles:
            k += 1
        if k < n and t[k].text in ctx.months:
            return ctx.months[t[k].text], k + 1
    return None


def _recur_once(ctx):
    """``[one] once a <unit> [on <weekday>]`` -> the plain per-period frequency.

    Only a count of one maps: "uma vez" reads, "duas vezes por semana" does not,
    because a count per period needs an RRULE part that does not exist.
    """
    t = ctx.tokens
    n = len(t)
    for i, j in sorted(_marker_runs(t, ctx.once_words, set())):
        if i - 1 >= 0 and t[i - 1].is_number:
            if float(t[i - 1].value) != 1.0:
                continue  # "duas vezes por semana": a per-period *count*
            i -= 1
        while j < n and (t[j].text in ctx.articles or t[j].text in ctx.per_words):
            j += 1
        if not (j < n and t[j].text in ctx.units):
            continue
        unit = ctx.units[t[j].text]
        kw = {}
        if unit == "fortnight":
            freq, kw = "WEEKLY", {"interval": 2}
        else:
            freq = _UNIT_FREQ.get(unit)
        if freq is None:
            continue
        end = j + 1
        # optional "on <weekday>": "once a week on monday".
        if (end + 1 < n and t[end].text in ctx.on_words
                and t[end + 1].text in ctx.weekdays):
            kw["byday"] = ((None, ctx.weekdays[t[end + 1].text]),)
            end += 2
        return _build_every(freq, **kw), set(range(i, end))
    return None


def _collect_weekdays(ctx, start, plural_ok, extra_skip=frozenset()):
    """Read a run of weekday names beginning at ``start`` -> ``(days, end)``."""
    t = ctx.tokens
    n = len(t)
    wd = _weekday_here(ctx, t[start], plural_ok) if start < n else None
    if wd is None:
        return None
    days = [wd]
    end = start + 1
    while True:
        # tried before the "and" skip: de "bis" and nl "tot" are "and" words too
        hit = None
        for w in ctx.to_surfaces:
            far = end + len(w)
            if far >= n or [y.text for y in t[end:far]] != list(w):
                continue
            last = _weekday_here(ctx, t[far], plural_ok)
            # a number or month after the far weekday makes it part of an
            # until date ("tot en met vrijdag 4 december")
            dated = far + 1 < n and (t[far + 1].is_number
                                     or t[far + 1].text in ctx.months)
            if last is not None and not dated:
                hit = (len(w) + 1, last)
                break
        if hit is not None:
            width, last = hit
            while days[-1] != last:
                days.append((days[-1] + 1) % 7)
            end += width
            continue
        k = end
        while k < n and (t[k].text in ctx.and_words or t[k].text in extra_skip):
            k += 1
        nxt = _weekday_here(ctx, t[k], plural_ok) if k < n else None
        if nxt is None:
            break
        days.append(nxt)
        end = k + 1
    # A trailing day-word (tr "günü"/"günleri") is filler once the weekday is read, so swallow it. Both
    # numbers are skipped here; only the plural licenses the bare postposed reading
    # (``_recur_weekday_dayword_bare``).
    if end < n and (t[end].text in ctx.day_word or t[end].text in ctx.recur_day_word):
        end += 1
    return days, end


def _leading_rate_span(ctx, on_idx):
    """Token span of a redundant "<N> times a week" rate leading into an ``on
    <weekdays>`` placement, or the empty set when there is none.
    """
    t = ctx.tokens
    if on_idx <= 0:
        return set()
    seg = range(0, on_idx)
    has_count = any(t[k].is_number or t[k].text in ctx.rate_words for k in seg)
    has_unit = any(ctx.units.get(t[k].text) == "week" for k in seg)
    benign = all(
        t[k].is_number or t[k].text in ctx.rate_words
        or t[k].text in ctx.articles or t[k].text in ctx.per_words
        or t[k].text in ctx.units
        or not (t[k].text in ctx.weekdays or t[k].text in ctx.every
                or t[k].text in ctx.months or t[k].text in ctx.freq)
        for k in seg)
    if has_count and has_unit and benign:
        return set(seg)
    return set()


def _recur_on_weekdays(ctx):
    """``on <weekday>[, <weekday> ...]`` -> ``WEEKLY;BYDAY=<days>``."""
    t = ctx.tokens
    n = len(t)
    for i in range(n):
        if t[i].text not in ctx.on_words:
            continue
        got = _collect_weekdays(ctx, i + 1, True)
        if got is None:
            continue
        days, end = got
        singular_first = t[i + 1].text in ctx.weekdays
        if len(days) < 2 and singular_first and not _leading_rate_span(ctx, i):
            continue  # "on monday": a single coming date, not a rule
        if _runs(ctx, "freq_interval"):
            return None
        byday = tuple((None, wd) for wd in days)
        consumed = set(range(i, end)) | _leading_rate_span(ctx, i)
        # A bare WEEKLY adverb directly leading into the placement ("weekly
        # on mondays") is redundant with the named days, exactly like the
        # "<N> times a week" rate above -- swallow it too instead of
        # stranding it in the remainder.  Gated to unit interval 1: "every 2
        # weeks on monday" is a DIFFERENT finder's own reading and never
        # reaches here as a bare freq word.
        if i > 0 and t[i - 1].text in ctx.freq and ctx.freq[t[i - 1].text] == ("WEEKLY", 1):
            consumed.add(i - 1)
        interval, words = _weeks_apart(ctx, set(range(i, end)))
        return _build_every("weekly", interval=interval, byday=byday), consumed | words
    return None


def _whole(token):
    """The value of a number token as an ``int``, or ``None`` when it is not whole.

    RFC 5545 section 3.3.10 has only whole intervals and counts, so "every two and a
    half days" is no rule.
    """
    return int(token.value) if token.value == int(token.value) else None


def _preposed_monthday(ctx, t, i):
    """A preposed day-of-month sitting just before ``every`` at index ``i`` -- "the <N>
    of every 2 months", "the 15th of every quarter", "the last [day] of every
    quarter".
    """
    k = i - 1
    while k >= 0 and (t[k].text in ctx.of_words or t[k].text in ctx.articles
                      or (t[k].text in ctx.units
                          and ctx.units[t[k].text] == "day")):
        k -= 1
    day_val = None
    if k >= 0 and t[k].is_number and t[k].value in _MONTH_DAYS:
        day_val = int(t[k].value)
    elif (k >= 0 and t[k].text in ctx.rel_markers
          and ctx.rel_markers[t[k].text] == -1):
        day_val = -1
    if day_val is None:
        return None, i
    start = k
    while start - 1 >= 0 and (
            t[start - 1].text in ctx.articles
            or (t[start - 1].text in ctx.units
                and ctx.units[t[start - 1].text] == "day")):
        start -= 1
    return day_val, start


def _recur_repeated_numeral(ctx):
    """``<from> N <in> N <unit>`` -> ``FREQ=<unit>;INTERVAL=N``.

    pt "de quinze em quinze dias", es "de quince en quince días".  The two
    numerals must match; "de dois em três dias" refuses.
    """
    if not ctx.from_words or not ctx.in_words:
        return None
    t = ctx.tokens
    n = len(t)
    for i in range(n):
        if t[i].text not in ctx.from_words:
            continue
        if (i + 4 < n and t[i + 1].is_number and t[i + 2].text in ctx.in_words
                and t[i + 3].is_number and t[i + 4].text in ctx.units):
            v1, v2 = _whole(t[i + 1]), _whole(t[i + 3])
            unit = ctx.units[t[i + 4].text]
            freq = _UNIT_FREQ.get(unit)
            if freq is None:
                continue
            if v1 is None or v1 != v2 or v1 < 1:
                return None
            iv = {"interval": v1} if v1 != 1 else {}
            if unit == "fortnight":
                iv = {"interval": v1 * 2}
                freq = "WEEKLY"
            return _build_every(freq, **iv), set(range(i, i + 5))
    return None


#: The day numbers of a month; "5.5" is none of them.
_MONTH_DAYS = range(1, 32)


def _part_of_every_day(ctx):
    """Every day at the clock that stands with the part of the day: "every morning at
    7", "at 8 every evening", and the adverbs of ``marker_recur_part_of_day.voc``
    ("mornings at 8", "weekday mornings at 8").

    Returns the rule, the words that it consumes, and the index of the part of the day,
    which stays unread for :func:`_apply_clock`.
    """
    t = ctx.tokens
    singular = _singular_parts(ctx)
    parts = _part_keys(ctx.spec)
    adverbs = ctx.spec.connectors.get("recur_part_of_day", ())
    weekdays = sum(_weekday_here(ctx, tok, True) is not None for tok in t)
    for i, tok in enumerate(t):
        # ru "каждое утро" is one token
        if tok.text in ctx.spec.dayparts and tok.text.split()[0] in ctx.every:
            return Recurrence(freq="DAILY"), set(), i
        if tok.text in adverbs and not tok.break_before:
            if not i:
                return Recurrence(freq="DAILY"), set(), i
            weekday = _weekday_here(ctx, t[i - 1], True)
            # "tuesday and thursday evenings" is no rule of one day
            if weekday is not None and weekdays == 1:
                return (Recurrence(freq="WEEKLY", byday=((None, weekday),)),
                        {i - 1}, i)
            if t[i - 1].text in ctx.weekday_word:
                return Recurrence(freq="WEEKLY", byday=_workweek(ctx.spec)), {i - 1}, i
        if tok.text not in ctx.every:
            continue
        k = i + 1
        while k < len(t) and t[k].text in ctx.articles:
            k += 1
        if (k < len(t) and singular[k].text in parts
                and not any(t[x].break_before for x in range(i + 1, k + 1))
                # "every morning and evening at 8" has two hours
                and not (k + 1 < len(t) and t[k + 1].text in ctx.and_words)):
            return Recurrence(freq="DAILY"), set(range(i, k)), k
    return None


def _recur_part_of_day(ctx):
    """The rule of :func:`_part_of_every_day`.  :func:`_read_recurrence` drops it when no
    clock is in that part of the day."""
    got = _part_of_every_day(ctx)
    return got and got[:2]


def _recur_every(ctx):
    """``every [other|N] (<weekday> | <unit> | weekday-word)``, plus the **elliptical**
    nth-weekday / day-of-month readings that drop the "of the month" tail ("every
    last friday", "every 1st").

    The ellipsis needs an explicit ``every``: a bare "last friday" is one date.
    nl "om de" with no numeral means every other unit ("om de week"), interval 2.
    """
    t = ctx.tokens
    n = len(t)
    for i in range(n):
        is_om_de = (t[i].text in ctx.om_de_words and i + 1 < n
                    and t[i + 1].text in ctx.articles)
        if t[i].text not in ctx.every and not is_om_de:
            continue
        j = i + 1
        interval = 1
        num_val = num_idx = None
        saw_article = False
        # an article, an "other" marker and an explicit count may appear in any
        # order before the target noun ("every other week", "toutes les deux
        # semaines", "cada dos semanas").
        while j < n:
            # fr "du", it "del" and de "des" are "of the" too: "tous les 24 du mois"
            if num_val is not None and _of_month_tail(ctx, j) > j:
                break
            if t[j].text in ctx.articles:
                saw_article, j = True, j + 1
            elif t[j].text in ctx.other:
                interval, j = 2, j + 1
            elif t[j].is_number:
                if _whole(t[j]) is None:
                    break
                interval = num_val = _whole(t[j])
                num_idx, j = j, j + 1
            else:
                break

        # the bare "om de <unit>" form (no explicit numeral, no "other"
        # word -- nl has none) is itself the every-OTHER-unit idiom; see the
        # docstring above.
        if is_om_de and num_val is None and interval == 1:
            interval = 2

        # "every 0 <unit>" names no valid recurrence: an interval must be >= 1.
        # Report it as None (the honest "this expresses no recurrence") rather
        # than letting the 0 reach Recurrence's validator and raise -- extract_*
        # never raises on user text.
        if num_val is not None and num_val < 1:
            return None

        # -- ellipsis: "every last <weekday>" --------------------------------
        # a "last" relative marker (never a count, so `interval` is untouched)
        # directly before a weekday is the -1st weekday of the month, exactly
        # as "the last friday of every month" already reads.
        if (num_val is None and j + 1 < n
                and t[j].text in ctx.rel_markers
                and ctx.rel_markers[t[j].text] == -1
                and _weekday_here(ctx, t[j + 1], True) is not None):
            wd = _weekday_here(ctx, t[j + 1], True)
            return (_nth_weekday_of_month(-1, wd),
                    set(range(i, _of_month_tail(ctx, j + 2))))

        # -- ellipsis: "every <N> last <weekday>" (bare, no scope tail) ------
        # A leading count before the bare "last <weekday>" reads as the monthly last-weekday rule, else it would fall
        # through to the day-of-month ellipsis ("every 2nd" -> BYMONTHDAY=2).
        #
        # N=2 is ambiguous with "second/last Friday" (documented convention: -1) and must not change.
        # For N>=3 no "third/last Friday" reading exists, so N counts back from month end (BYDAY=-N),
        # bounded at -4 like :func:`_ntolast_ordn`; N>=5 refuses.
        if (num_val is not None and j + 1 < n
                and t[j].text in ctx.rel_markers
                and ctx.rel_markers[t[j].text] == -1
                and _weekday_here(ctx, t[j + 1], True) is not None):
            if num_val == 2:
                ordn = -1
            elif 3 <= num_val <= 4:
                ordn = -num_val
            else:
                return None, frozenset()
            wd = _weekday_here(ctx, t[j + 1], True)
            return (_nth_weekday_of_month(ordn, wd),
                    set(range(i, _of_month_tail(ctx, j + 2))))

        # -- ellipsis: "every [<N>] last day [of the month]" -> BYMONTHDAY ---
        # Mirrors the last-weekday ellipsis for the day of month: RFC 5545 allows a negative BYMONTHDAY, so N maps
        # to -N, in the usual 1..31 range. No competing "second/last day" reading exists, so no N=2 special case.
        if (j + 1 < n and t[j].text in ctx.rel_markers
                and ctx.rel_markers[t[j].text] == -1
                and t[j + 1].text in ctx.units
                and ctx.units[t[j + 1].text] == "day"):
            if num_val is None:
                day_ordn = -1
            elif 1 <= num_val <= 31:
                day_ordn = -num_val
            else:
                # out of RRULE's -31..-1 BYMONTHDAY range -- decline the
                # whole reading rather than clamp or silently fall back.
                return None, frozenset()
            # A named month in the tail ("every last day of june") scopes the rule to that month: a YEARLY rule.
            # Checked before the generic "of [the] month" tail so the name wins when present.
            named = _of_month_name_tail(ctx, j + 2)
            if named is not None:
                month, end = named
                return (_build_every("yearly", bymonth=month,
                                      bymonthday=day_ordn),
                        set(range(i, end)))
            end = _of_month_tail(ctx, j + 2)
            return (_build_every("monthly", bymonthday=day_ordn),
                    set(range(i, end)))

        # -- ellipsis: "every <ordinal> <weekday>" ---------------------------
        # "every first friday" is the 1st friday of the month: an interval of one would be plain "every friday".
        # From two up the readings compete ("every third tuesday" is a 3-week interval or the month's third),
        # so the monthly reading needs the explicit "of the month" tail; otherwise the interval reading below applies.
        if num_val is not None and j < n:
            wd = _weekday_here(ctx, t[j], True)
            end = _of_month_tail(ctx, j + 1)
            if wd is not None and (num_val == 1 or end > j + 1):
                return _nth_weekday_of_month(num_val, wd), set(range(i, end))

        # -- ellipsis: "every <ordinal> [of the month]" -> BYMONTHDAY --------
        # A count followed by a unit is an interval ("every 2 weeks"), never read here. Otherwise the count is a
        # day of the month only on positive evidence: an "of the month" tail or an ordinal surface ("1st"); a bare
        # cardinal ("every 2") stays unread. A count followed by a weekday ("every 3rd tuesday") is never a day of
        # the month, so both spellings fall through to the interval reading.
        if (num_val is not None and 1 <= num_val <= 31
                and not (j < n and t[j].text in ctx.units)
                and not (j < n and _weekday_here(ctx, t[j], True) is not None)):
            end = _of_month_tail(ctx, j)
            if end > j or _is_ordinal_surface(t[num_idx]):
                return (_build_every("monthly", bymonthday=num_val),
                        set(range(i, end)))

        # -- "every the days <N> [of the month]" -> BYMONTHDAY ---------------
        # A day unit with a trailing day number is a day-of-month rule ("todos os dias 1"), unlike "todos os dias"
        # (every day). The determiner is required: European Portuguese rejects "todo dia 1" for this sense.
        # English never writes an article after "every", so this is unreachable there.
        if (saw_article and num_val is None
                and j + 1 < n and t[j].text in ctx.units
                and ctx.units[t[j].text] == "day"
                and t[j + 1].is_number and t[j + 1].value in _MONTH_DAYS):
            return (_build_every("monthly", bymonthday=int(t[j + 1].value)),
                    set(range(i, _of_month_tail(ctx, j + 2))))

        if j >= n:
            continue
        iv = {"interval": interval} if interval != 1 else {}
        width = _match_conn_at(t, j, ctx.weekday_surfaces)
        # a comma makes the adjective an aside: "todos los días, laborables y
        # festivos" is every day
        if width and not any(w.break_before for w in t[j + 1:j + width]):
            # pt "todo o dia útil" is the whole of one day
            if saw_article and t[i].text in ctx.spec.season_quantifiers:
                continue
            # A count of a multi-word working-day noun steps over the
            # weekend, which no RRULE says, and an ordinal with no period
            # names no rule.  The pre-existing one-word class noun keeps its
            # interval reading ("every other weekday").
            if width > 1 and (interval != 1 or num_val is not None):
                return None, frozenset()
            return (_build_every("weekly", byday=_workweek(ctx.spec), **iv),
                    set(range(i, j + width)))
        # the sibling class noun: "every weekend" is the very same determiner
        # plus class-noun frame as "every weekday", and reads the same way.
        # The days come from the locale's own weekend convention, not from a
        # hardcoded SA+SU.
        if t[j].text in ctx.weekend_word:
            # pt "todo o fim de semana" is the whole of one weekend;
            # "todos os fins de semana" is every weekend.
            if saw_article and t[i].text in ctx.spec.season_quantifiers:
                continue
            # "every first weekend of the month" is one weekend a month. No
            # RRULE says it exactly (a month that starts on a Sunday has a
            # one-day first weekend), so decline rather than read it weekly.
            if (interval != 1 or num_val is not None) and (
                    _of_month_tail(ctx, j + 1) > j + 1
                    or (num_val == 1 and (t[num_idx].ordinal
                                          or _is_ordinal_surface(t[num_idx])))):
                return None, frozenset()
            return (_build_every("weekly", byday=_weekend_byday(ctx), **iv),
                    set(range(i, j + 1)))
        # "every quarter" is MONTHLY;INTERVAL=3 (as the lone "quarterly" adverb in _freq_map); "every other quarter"
        # doubles it. The quarter noun is read only under "every": a bare "quarter" is a duration or clock fraction.
        if t[j].text in ctx.quarter_word:
            kw = {"interval": interval * 3}
            start, end = i, j + 1
            # a placement qualifier pins the day-of-month, like the "every N
            # months" case: postposed "every quarter on [the] <Nth>" or preposed
            # "the <Nth> of every quarter".
            if j + 1 < n and t[j + 1].text in ctx.on_words:
                k = j + 2
                while k < n and t[k].text in ctx.articles:
                    k += 1
                if k < n and t[k].is_number and t[k].value in _MONTH_DAYS:
                    kw["bymonthday"] = int(t[k].value)
                    end = _of_month_tail(ctx, k + 1)
            if "bymonthday" not in kw:
                pre_day, pre_start = _preposed_monthday(ctx, t, i)
                if pre_day is not None:
                    kw["bymonthday"], start = pre_day, pre_start
            return _build_every("monthly", **kw), set(range(start, end))
        # A derived weekday plural ("tous les lundis", "todas as segundas") is licensed here via _weekday_here, which
        # strips the -s. It is licensed only for the plain "every <weekday>" frame: an ordinal plus a plural weekday
        # ("todos os terceiros domingos") stays ambiguous per #217 and falls through to None.
        allow_plural = num_val is None
        # ro "luni" (Monday) is homographic with the plural of "lună" (month): with a leading count it names months,
        # so skip the direct weekday match and let the month-interval branch below read it.
        is_month_word = t[j].text in ctx.units and ctx.units[t[j].text] == "month"
        if ((t[j].text in ctx.weekdays and not (num_val is not None and is_month_word))
                or (allow_plural and _weekday_here(ctx, t[j], True) is not None)):
            days, end = _collect_weekdays(ctx, j, allow_plural)
            byday = tuple((None, wd) for wd in days)
            # A preposition ahead of the "every" marker (ro "in fiecare luni") is the idiomatic "every monday" and is
            # absorbed. Scoped to the plain "<in> every <weekday>" frame, so "in fiecare zi de luni" is untouched.
            start = i - 1 if i > 0 and t[i - 1].text in ctx.in_words else i
            return (_build_every("weekly", byday=byday, **iv),
                    set(range(start, end)))
        if t[j].text in ctx.units:
            unit = ctx.units[t[j].text]
            if unit == "fortnight":
                interval *= 2
                unit = "week"
                iv = {"interval": interval}
            freq = _UNIT_FREQ.get(unit)
            if freq is not None:
                # An "every N <unit>" interval may carry a placement qualifier: "on <weekday(s)>" -> BYDAY ("every 2 weeks on
                # tuesday"), "on [the] <Nth>" -> BYMONTHDAY ("every 3 months on the 5th"). Without it occurrences() falls back
                # to the anchor's own weekday/day.
                #
                # Only locales that ship an "on" connector (marker_on.voc -> ``spec.connectors["on"]``) or a habitual
                # preposition with weekday forms capture it; locales that fuse the weekday into a case ending
                # (fi "tiistaina") leave it in the remainder.
                nxt = j + 1
                if freq == "WEEKLY":
                    got = _weekly_byday_qualifier(ctx, nxt)
                    if got is not None:
                        byday, wend = got
                        return (_build_every("weekly", byday=byday, **iv),
                                set(range(i, wend)))
                elif freq == "MONTHLY":
                    got = _monthly_bymonthday_qualifier(ctx, nxt)
                    if got is not None:
                        day, mend = got
                        return (_build_every("monthly", bymonthday=day, **iv),
                                set(range(i, mend)))
                # a preposed day-of-month ("the 15th of every 2 months") is the
                # placement qualifier for an interval-months rule that no
                # postposed "on the Nth" carried.  Guarded to interval != 1 so
                # it never overlaps the INTERVAL=1 "N of every month" finder.
                if freq == "MONTHLY" and interval != 1:
                    pre_day, pre_start = _preposed_monthday(ctx, t, i)
                    if pre_day is not None:
                        return (_build_every("monthly", bymonthday=pre_day, **iv),
                                set(range(pre_start, j + 1)))
                return _build_every(freq, **iv), set(range(i, j + 1))
    return None


def _weekly_byday_qualifier(ctx, idx):
    """``on <weekday(s)>`` starting right at token *idx* -> ``(byday, end)`` or
    ``None``; also a habitual preposition with its weekday form (ru "по вторникам")
    and a word that alone names every such weekday (de "dienstags").
    """
    t = ctx.tokens
    n = len(t)
    if idx < n and t[idx].text in ctx.spec.freq_weekdays:
        ctx = replace(ctx, weekdays=ctx.spec.freq_weekdays)
        idx -= 1
    elif (idx < n and t[idx].text in ctx.habitual_words
            and ctx.spec.habitual_weekdays):
        ctx = replace(ctx, weekdays=ctx.spec.habitual_weekdays)
    elif not (idx < n and t[idx].text in ctx.on_words):
        return None
    got = _collect_weekdays(ctx, idx + 1, True)
    if got is None:
        return None
    days, end = got
    return tuple((None, wd) for wd in days), end


def _weekly_byday_qualifier_loose(ctx, idx):
    """Like :func:`_weekly_byday_qualifier`, plus two markers that the ``every``-gated
    reading never needs because ``every`` already supplies a determiner: a bare
    leading article ("semanalmente **los** lunes") or no marker at all (German's
    fused habitual plural, "woechentlich montags").
    """
    got = _weekly_byday_qualifier(ctx, idx)
    if got is not None:
        return got
    t = ctx.tokens
    n = len(t)
    k = idx
    while k < n and t[k].text in ctx.articles:
        k += 1
    got = _collect_weekdays(ctx, k, True)
    if got is None:
        return None
    days, end = got
    return tuple((None, wd) for wd in days), end


def _monthly_bymonthday_qualifier(ctx, idx):
    """``on [the] <Nth>`` starting right at token *idx* -> ``(day, end)`` or ``None``."""
    t = ctx.tokens
    n = len(t)
    if not (idx < n and t[idx].text in ctx.on_words):
        return None
    k = idx + 1
    while k < n and t[k].text in ctx.articles:
        k += 1
    if k < n and t[k].is_number and t[k].value in _MONTH_DAYS:
        return int(t[k].value), _of_month_tail(ctx, k + 1)
    return None


def _month_day_from_date_match(engine, m):
    """Read ``(month, day)`` off a ``calendar_date`` match's MONTH/DAY slots; the
    day is ``None`` when the match names a month only ("in june").
    """
    month_tok = m.slots.get("MONTH")
    if month_tok is None or month_tok.text not in engine.spec.months:
        return None
    month = engine.spec.months[month_tok.text]
    day_tok = m.slots.get("DAY")
    day = int(day_tok.value) if day_tok else None
    return month, day


def _yearly_bymonth_qualifier(ctx, engine, date_matches, idx):
    """The first ``calendar_date`` match at or after token *idx* reachable across a
    short ``in``-word/article gap ("annually **in** june") -> ``(month, day, end)``
    or ``None``.
    """
    t = ctx.tokens
    for m in date_matches:
        if m.span[0] < idx:
            continue
        gap = t[idx:m.span[0]]
        if len(gap) > 2 or not all(
                g.text in ctx.in_words or g.text in ctx.articles
                for g in gap):
            continue
        md = _month_day_from_date_match(engine, m)
        if md is None:
            continue
        return md[0], md[1], m.span[1]
    return None


def _yearly_recur_qualifiers(ctx, engine, date_matches, idx):
    """Scan a ``YEARLY`` adverb's tail for a month qualifier ("in <month>") and a day
    qualifier ("on [the] <Nth>") in either order, folding both when the month is
    present.

    A day with no month ("annually on the 1st") gives ``None``; a month with no
    day defaults to day 1.
    """
    day = None
    month = None
    day_default = None
    pos = idx
    end = idx
    for _ in range(2):
        if month is None:
            got = _yearly_bymonth_qualifier(ctx, engine, date_matches, pos)
            if got is not None:
                month, day_default, pos = got
                end = pos
                continue
        if day is None:
            got = _monthly_bymonthday_qualifier(ctx, pos)
            if got is not None:
                day, pos = got
                end = pos
                continue
        break
    if month is None:
        return None
    if day is None:
        day = day_default
    if day is None:
        if _day_is_cut(ctx, end):
            return None
        day = 1
    return month, day, end


def _skip_clock_at(ctx, lang, idx):
    """The end index just past a clock ("at 9"/"at 9:30") construction anchored EXACTLY
    at token *idx*, or ``None`` when none sits there.

    The clock tokens stay unconsumed, so :func:`_apply_clock` reads the hour later.
    """
    t = ctx.tokens
    if not (idx < len(t) and t[idx].text in ctx.at_words):
        return None
    engine = _timespan_engine(lang)
    for m in engine.matcher.match(t):
        if m.construction not in ("clock_time", "military_time"):
            continue
        lo = m.span[0]
        # the clock construction itself may start past a MULTI-token "at"
        # marker its own grammar does not swallow (Spanish "a las 9" tags
        # the clock match from "las", not "a") -- exactly the same gap
        # :func:`_apply_clock` bridges backwards when it extends its own
        # consumed span over a leading "at" marker.
        if lo >= idx and all(t[k].text in ctx.at_words for k in range(idx, lo)):
            return m.span[1]
    return None


def _freq_days_at(ctx, i):
    """``(byday, end)`` of the word or phrase at ``i`` that alone names every working
    day, every weekend or every such weekday, or ``None``.
    """
    t = ctx.tokens
    # a noun after the weekend is the head of another phrase: ru "по выходным
    # данным", from the output data
    other_noun = ctx.spec.connectors.get("no_weekend_noun", ())
    for name, byday in (("freq_workdays", _workweek(ctx.spec)),
                        ("freq_weekends", _weekend_byday(ctx))):
        end = i + _match_conn_at(t, i, _conn_surfaces(ctx.spec, name, ()))
        if end > i and not (end < len(t) and t[end].text in other_noun):
            return byday, end
    got = _collect_weekdays(replace(ctx, weekdays=ctx.spec.freq_weekdays), i, False)
    if got is None:
        return None
    days, end = got
    return tuple((None, wd) for wd in days), end


def _runs(ctx, name):
    """The character spans of the words of the connector ``name`` in the text."""
    # the words before the number fold, because the number reader folds et "kuus" to 6
    words = ctx.pretokens
    surfaces = _conn_surfaces(ctx.spec, name, ())
    return [(words[k].char_start, words[k + width - 1].char_end)
            for k in range(len(words))
            if (width := _match_conn_at(words, k, surfaces))]


def _count_governs(ctx, counts, found, read):
    """Whether one of ``counts``, spans of characters, governs the rule in the tokens
    ``found``.  ``read`` also has the clock, the range and the bound of the rule.

    A count before the rule governs its clause: de "einmal im Monat gehe ich montags
    schwimmen".  A count after it does so only next to it or to its time: "on mondays
    in the evening twice a month", but "on mondays i pay the rent twice a month" is
    every Monday.
    """
    if not counts:
        return False
    t = ctx.tokens
    time = read | {k for m in _timespan_engine(ctx.lang).matcher.match(t)
                   for k in range(*m.span)}
    filler = (ctx.at_words | ctx.on_words | ctx.in_words | ctx.articles
              | ctx.per_words | set(ctx.units))
    first, last = t[min(found)].char_start, t[max(found)].char_end
    for lo, hi in counts:
        # from the first of the two to the first word of the second
        reach = [k for k in range(len(t)) if hi <= t[k].char_start <= first
                 or last <= t[k].char_start <= lo]
        if any(t[k].sentence_break_before for k in reach):
            continue
        clause = hi <= first and not any(
            t[k].break_before or t[k].text in ctx.and_words for k in reach)
        if clause or all(k in time or t[k].is_number or t[k].text in filler
                         for k in reach if t[k].char_start not in (first, lo)):
            return True
    return False


def _weeks_apart(ctx, found):
    """``(interval, words)`` of the word that puts more than one week between the
    weekdays in the tokens ``found``: en "fortnightly on tuesdays", de "dienstags
    14-täglich".  ``(1, set())`` when there is none.
    """
    for k, tok in enumerate(ctx.tokens):
        freq, interval = ctx.freq.get(tok.text, (None, 1))
        if freq == "WEEKLY" and interval > 1 and _count_governs(
                ctx, [(tok.char_start, tok.char_end)], found, found):
            return interval, {k}
    return 1, set()


def _recur_freq_days(ctx):
    """A word or phrase that alone names every working day, every weekend or every
    such weekday: ru "по будням", "по выходным", uk "щовівторка і щочетверга".

    It names no rule after "next" or "last" ("Ende nächsten Montags", hu "a
    következő munkanapokon"), after an exclusion (de "außer sonntags") and after a
    genitive article, which makes it a noun ("des nächsten Werktags").
    """
    t = ctx.tokens
    genitive = ctx.spec.connectors.get("genitive_article", ())
    # from the words of the text, because the number reader folds "eines" to 1
    words = ctx.pretokens
    nouns = {word.char_start for k, word in enumerate(words)
             if any(w.text in genitive for w in words[max(0, k - 2):k])}
    excepts = _conn_surfaces(ctx.spec, "freq_except",
                             ctx.spec.exclusion_triggers)
    excluded = {k + width for k in range(len(t))
                if (width := _match_conn_at(t, k, excepts))}
    closed = _conn_surfaces(ctx.spec, "freq_closed", ())
    freq_at = next((k for k, tok in enumerate(t) if tok.text in ctx.freq), None)
    i = 0
    while i < len(t):
        # "wöchentlich montags": the weekly word takes the day after it
        if i == freq_at and ctx.freq[t[i].text][0] == "WEEKLY":
            hit = _recur_freq_word(ctx)
            if hit is not None and hit[0].byday:
                return hit
        got = _freq_days_at(ctx, i)
        if got is None:
            i += 1
            continue
        byday, end = got
        if (t[i].char_start in nouns or i in excluded
                or i and t[i - 1].text in ctx.rel_markers):
            i = end
            continue
        if _runs(ctx, "freq_interval"):
            return None
        # beside another frequency word only the working days or the weekend next to
        # "daily" narrow it: ru "ежедневно, по выходным".  "täglich, sonntags um 10
        # Uhr" and "täglich um 9 Uhr, werktags um 8 Uhr" are two rules
        if freq_at is not None and ctx.freq[t[freq_at].text][0] != "WEEKLY":
            after = _skip_clock_at(ctx, ctx.lang, freq_at + 1) or freq_at + 1
            beside = (i == freq_at + 1 or end == freq_at
                      or i == after and not t[i].break_before)
            # "täglich, an Wochenenden geschlossen" is a daily rule with an exception
            group = (byday in (_workweek(ctx.spec), _weekend_byday(ctx))
                     and not _match_conn_at(t, end, closed))
            if ctx.freq[t[freq_at].text][0] != "DAILY" or not (beside and group):
                return None
        interval, words = _weeks_apart(ctx, set(range(i, end)))
        return (_build_every("weekly", interval=interval, byday=byday),
                set(range(i, end)) | words)
    return None


def _recur_freq_word(ctx):
    """A lone ``daily`` / ``weekly`` / ``monthly`` / ``yearly`` / ``quarterly`` /
    ``biweekly`` / ``fortnightly`` word, or ``[on] weekdays`` / ``[on] weekends``.
    """
    t = ctx.tokens
    n = len(t)
    for i, tok in enumerate(t):
        if tok.text in ctx.freq:
            freq, interval = ctx.freq[tok.text]
            kw = {"interval": interval} if interval != 1 else {}
            end = i + 1
            nxt = i + 1
            consumed = None
            if freq == "WEEKLY":
                got = _weekly_byday_qualifier_loose(ctx, nxt)
                if got is not None:
                    kw["byday"], end = got
                else:
                    skip = _skip_clock_at(ctx, ctx.lang, nxt)
                    if skip is not None:
                        got = _weekly_byday_qualifier_loose(ctx, skip)
                        if got is not None:
                            kw["byday"], byday_end = got
                            return (_build_every(freq, **kw),
                                    {i} | set(range(skip, byday_end)))
            elif freq == "MONTHLY":
                got = _monthly_bymonthday_qualifier(ctx, nxt)
                if got is not None:
                    kw["bymonthday"], end = got
                else:
                    skip = _skip_clock_at(ctx, ctx.lang, nxt)
                    if skip is not None:
                        got = _monthly_bymonthday_qualifier(ctx, skip)
                        if got is not None:
                            kw["bymonthday"], day_end = got
                            return (_build_every(freq, **kw),
                                    {i} | set(range(skip, day_end)))
            elif freq == "YEARLY":
                engine = _timespan_engine(ctx.lang)
                date_matches = [m for m in engine.matcher.match(t)
                                 if m.construction == "calendar_date"]
                got = _yearly_recur_qualifiers(ctx, engine, date_matches, nxt)
                if got is not None:
                    kw["bymonth"], kw["bymonthday"], end = got
                else:
                    skip = _skip_clock_at(ctx, ctx.lang, nxt)
                    if skip is not None:
                        got = _yearly_recur_qualifiers(ctx, engine,
                                                        date_matches, skip)
                        if got is not None:
                            kw["bymonth"], kw["bymonthday"], y_end = got
                            consumed = {i} | set(range(skip, y_end))
            if consumed is None:
                consumed = set(range(i, end))
            try:
                return _build_every(freq, **kw), consumed
            except ValueError:
                # the named date recurs in no year ("annually on the 30th of
                # february"): the frame is claimed and refused, as in
                # _recur_date_anchored
                decline(bad_day(None, kw["bymonth"], kw["bymonthday"]))
                return None, consumed
    for i, tok in enumerate(t):
        # "on" is *required* here (not merely swallowed if present): a bare
        # "weekday"/"weekend" names a single day ("it's a weekday", "the
        # weekend was fun"), not a recurrence -- only the explicit "on
        # weekdays"/"on weekends" adverbial reads as one.
        if i - 1 < 0 or t[i - 1].text not in ctx.on_words:
            continue
        byday = None
        if tok.text in ctx.weekday_word:
            byday = _workweek(ctx.spec)
        # The on-word of de, fr, es and pt holds the singular article ("am",
        # "le", "el"), so "el fin de semana" names one weekend, as nl
        # "op weekend" does.
        elif tok.text in ctx.on_weekend_word:
            byday = _weekend_byday(ctx)
        if byday is None:
            continue
        return _build_every("weekly", byday=byday), {i - 1, i}
    return None


def _recur_weekday_dayword_bare(ctx):
    """``<weekday[, weekday ...]> <PLURAL day-word>`` -> WEEKLY;BYDAY=<days>.

    Turkish: only the plural day-word ("cuma günleri") marks the recurrence;
    the singular "cuma günü" names one date and stays unread.
    """
    if not ctx.recur_day_word:
        return None
    t = ctx.tokens
    n = len(t)
    for i in range(n):
        got = _collect_weekdays(ctx, i, False)
        if got is None:
            continue
        days, end = got
        # the last weekday's own surface is never a day-word (disjoint
        # vocabularies), so this membership check alone tells apart "a
        # plural day-word was swallowed" from "nothing trailed the weekday
        # at all" / "a singular day-word trailed it" -- no separate
        # bookkeeping of what ``_collect_weekdays`` swallowed is needed.
        if end == 0 or t[end - 1].text not in ctx.recur_day_word:
            continue
        if _runs(ctx, "freq_interval"):
            return None
        byday = tuple((None, wd) for wd in days)
        return _build_every("weekly", byday=byday), set(range(i, end))
    return None


def _recur_habitual_weekday(ctx):
    """``<habitual preposition> <weekday>`` -> ``WEEKLY;BYDAY=<weekday>``.

    A locale with ``habitual_weekday_<n>.voc`` reads only those forms (ru "по
    вторникам", da "om mandagen").  Under ``habitual_weekday_ambiguous`` the rule
    needs a clock in the text or a phrase that is the whole text: "om mandagen,
    da ..." is one certain Monday in a story.

    Source: Ciberduvidas da Lingua Portuguesa, «A(s) segunda(s)-feira(s)», Eunice Marta, 1 June 2012,
    https://ciberduvidas.iscte-iul.pt/consultorio/perguntas/as-segundas-feiras/31385
    """
    if not ctx.habitual_words:
        return None
    t = ctx.tokens
    n = len(t)
    definite = ctx.spec.habitual_weekdays
    if definite:
        ctx = replace(ctx, weekdays=definite)
    needs_clock = (ctx.spec.conventions.habitual_weekday_ambiguous
                   and not any(m.construction == "clock_time" for m in
                               _timespan_engine(ctx.lang).matcher.match(t)))
    for i in range(n - 1):
        if t[i].text not in ctx.habitual_words:
            continue
        got = _collect_weekdays(ctx, i + 1, not definite,
                                extra_skip=ctx.habitual_words)
        if got is None:
            continue
        days, end = got
        if needs_clock and end - i < n:
            continue
        if _runs(ctx, "freq_interval"):
            return None
        byday = tuple((None, wd) for wd in days)
        return _build_every("weekly", byday=byday), set(range(i, end))
    return None


def _recur_holiday(ctx):
    """``every <holiday>`` -> the holiday's yearly recurrence.

    A movable feast (Easter, the eids) has no RRULE and gives a
    :class:`~chronologia.recurrence.HolidayRecurrence`.  A "year" unit and an "on"
    filler may stand before the holiday word ("every year on christmas").
    """
    if not ctx.holidays:
        return None
    from chronologia.civil_holidays import (FixedRule, NthWeekdayRule,
                                            WELL_KNOWN_BY_KEY)
    t = ctx.tokens
    n = len(t)
    for i in range(n):
        if t[i].text not in ctx.every:
            continue
        j = i + 1
        while j < n and t[j].text in ctx.articles:
            j += 1
        # tolerate an explicit interval count before the year unit -- "every
        # 2 YEARS on christmas" -- the same way "every 2 weeks" reads INTERVAL=2
        # for a plain period.  Only consumed as an interval when a year unit
        # immediately follows; otherwise this is some unrelated number and the
        # holiday lookup below (which will fail on a bare digit) declines as
        # before.
        interval = None
        if (j < n and t[j].is_number and j + 1 < n
                and t[j + 1].text in ctx.units
                and ctx.units[t[j + 1].text] == "year"):
            interval = _whole(t[j])
            if interval is None:
                continue
            j += 1
        # "other" is a word-form interval count, same INTERVAL=2 the bare
        # "every other year" reading already gives -- accepted through the
        # SAME ``ctx.other`` vocabulary that reading uses (marker_recur_other,
        # "every other week"), not a hardcoded English word, so any locale
        # that ships that voc file gets this for free.
        elif (j < n and t[j].text in ctx.other and j + 1 < n
              and t[j + 1].text in ctx.units
              and ctx.units[t[j + 1].text] == "year"):
            interval = 2
            j += 1
        if j < n and t[j].text in ctx.units and ctx.units[t[j].text] == "year":
            j += 1
            # tolerate a short filler run before the holiday word: prepositions land in different connector buckets per
            # locale, so accept any short non-content run (articles, or a token that is not a number, weekday, unit
            # or every-marker) as the date-anchored finder does.
            steps = 0
            while j < n and steps < 2 and (
                    t[j].text in ctx.articles
                    or (not t[j].is_number
                        and _weekday_here(ctx, t[j], True) is None
                        and t[j].text not in ctx.units
                        and t[j].text not in ctx.every
                        and t[j].text not in ctx.holidays)):
                j += 1
                steps += 1
        if j >= n:
            continue
        key = ctx.holidays.get(t[j].text)
        if key is None:
            continue
        wk = WELL_KNOWN_BY_KEY.get(key)
        if wk is None:
            continue
        kind = wk.kind
        consumed = set(range(i, j + 1))
        kw = {"interval": interval} if interval is not None else {}
        if isinstance(kind, FixedRule):
            return (_build_every("yearly", bymonth=kind.month,
                                 bymonthday=kind.day, **kw), consumed)
        if isinstance(kind, NthWeekdayRule) and kind.post_offset == 0:
            return (_build_every("yearly", bymonth=kind.month,
                                 byday=((kind.n, kind.weekday),), **kw), consumed)
        # movable feast: no RFC 5545 rule can express it -- HolidayRecurrence
        # carries no interval field, so "every 2 years on easter" cannot be
        # built at all.  Decline outright (consumed, no rule) rather than let
        # the greedy INTERVAL-only catch-all fall through and silently fire on
        # the anchor date instead of the (uncomputable) holiday.
        if interval is not None:
            return (None, consumed)
        return HolidayRecurrence(key), consumed
    return None


def _recur_jurisdiction_holidays(ctx):
    """``every holiday in <jurisdiction>`` -> the jurisdiction's whole holiday calendar,
    a :class:`~chronologia.recurrence.JurisdictionHolidays`.

    The jurisdiction must resolve through ``ctx.jurisdictions``; an unknown name
    does not match.
    """
    if not ctx.jurisdictions or not ctx.holiday_words:
        return None
    t = ctx.tokens
    n = len(t)
    quantifiers = ctx.every | ctx.holiday_all_words
    for i in range(n):
        if t[i].text not in quantifiers:
            continue
        j = i + 1
        while j < n and t[j].text in ctx.articles:
            j += 1
        if j < n and t[j].text in ctx.holiday_qualifiers:
            j += 1
        if not (j < n and t[j].text in ctx.holiday_words):
            continue
        j += 1
        # a short filler run before the jurisdiction name -- "in"/pt "em" or
        # "de" ("cada feriado DE Portugal") plus an optional article ("in the
        # Portugal" never occurs, but "em Portugal" carries no article while
        # some locales might insert one).
        steps = 0
        while j < n and steps < 2 and (
                t[j].text in ctx.in_words or t[j].text in ctx.of_words
                or t[j].text in ctx.articles):
            j += 1
            steps += 1
        if j >= n:
            continue
        code = ctx.jurisdictions.get(t[j].text)
        if code is None:
            continue
        end = j + 1
        # "every holiday in Portugal AND Spain": a connector followed by another known jurisdiction names more than
        # one, and this class holds exactly one code. Keeping the first would answer a narrower question, so refuse,
        # as the ambiguous-UNTIL decline in :func:`_apply_range_bound`. Only a recognised second jurisdiction
        # triggers this, not an unknown word ("... Portugal and next year").
        if end < n and t[end].text in ctx.and_words:
            # the second jurisdiction may carry the same short filler run
            # ("da Alemanha", "de Espanha") the first one tolerated above.
            k2 = end + 1
            steps2 = 0
            while k2 < n and steps2 < 2 and (
                    t[k2].text in ctx.in_words or t[k2].text in ctx.of_words
                    or t[k2].text in ctx.articles):
                k2 += 1
                steps2 += 1
            if k2 < n and ctx.jurisdictions.get(t[k2].text) is not None:
                return (None, set(range(i, k2 + 1)))
        return (JurisdictionHolidays(code), set(range(i, end)))
    return None


def _recur_date_anchored(ctx):
    """Date-anchored recurrence, reusing the single-span engine for the date."""
    t = ctx.tokens
    n = len(t)
    engine = _timespan_engine(ctx.lang)
    anchor = ctx.anchor
    date_matches = [m for m in engine.matcher.match(t)
                    if m.construction == "calendar_date"]

    # -- monthly: a day-of-month tied to "every month" --------------------
    for i in range(n):
        if t[i].text not in ctx.every:
            continue
        j = i + 1
        while j < n and t[j].text in ctx.articles:
            j += 1
        if not (j < n and t[j].text in ctx.units
                and ctx.units[t[j].text] == "month"):
            continue
        # A bare month-unit token after "every" that is also a weekday word (ro "luni") reads as the weekday
        # ("fiecare luni"); the month reading needs a count ("fiecare 2 luni") or the singular. Decline and let
        # _recur_every read the weekday.
        if t[j].text in ctx.weekdays:
            continue
        # "<N> of every month" / "the last [day] of every month": a preposed ordinal or "last" marker before
        # "every" is checked first and wins over a trailing number that is an occurrence count (es "el 15 de cada
        # mes 3 veces" reads day 15). It is locale-independent, unlike the count-word guard on the forward scan.
        # An explicit "day" noun between the ordinal and "of" is skipped.
        k = i - 1
        while k >= 0 and (t[k].text in ctx.of_words or t[k].text in ctx.articles
                          or (t[k].text in ctx.units
                              and ctx.units[t[k].text] == "day")):
            k -= 1
        day_val = None
        if k >= 0 and t[k].is_number and t[k].value in _MONTH_DAYS:
            day_val = int(t[k].value)
        elif (k >= 0 and t[k].text in ctx.rel_markers
              and ctx.rel_markers[t[k].text] == -1):
            day_val = -1          # "the last [day] of every month" -> month end
        if day_val is not None:
            start = k
            # swallow a leading determiner and an explicit "day" unit naming
            # the number ("no dia 1 de cada mês", on day 1 of every month --
            # the same rule English writes as "on the 1st of every month").
            while start - 1 >= 0 and (
                    t[start - 1].text in ctx.articles
                    or (t[start - 1].text in ctx.units
                        and ctx.units[t[start - 1].text] == "day")):
                start -= 1
            return (_build_every("monthly", bymonthday=day_val),
                    set(range(start, j + 1)))
        # "every month (on)(the) <N>": a POSTPOSED number within a short window,
        # only when there was no preposed ordinal above.  A number that is
        # really the trailing occurrence count ("every month 5 TIMES") is left
        # for the COUNT post-pass (guarded by the locale's count words).
        r = j + 1
        steps = 0
        while r < n and not t[r].is_number and steps < 3:
            r += 1
            steps += 1
        if (r < n and t[r].is_number and t[r].value in _MONTH_DAYS
                and not (r + 1 < n and t[r + 1].text in ctx.count_words)):
            return (_build_every("monthly", bymonthday=int(t[r].value)),
                    set(range(i, r + 1)))

    # -- yearly: a full calendar date *immediately* after "every [year] [on]"
    # The date must start right after the every-skeleton (articles, an optional
    # year unit, and one optional filler such as "on") -- otherwise a date
    # buried in a trailing bound clause ("every friday *until june*") would be
    # misread as the anchor.
    for i in range(n):
        if t[i].text not in ctx.every:
            continue
        j = i + 1
        while j < n and t[j].text in ctx.articles:
            j += 1
        # tolerate an explicit interval count before the year unit -- "every
        # 3 YEARS on may 10" -- same as the plain-holiday reading above; only
        # bound as an interval when a year unit immediately follows.
        interval = None
        if (j < n and t[j].is_number and j + 1 < n
                and t[j + 1].text in ctx.units
                and ctx.units[t[j + 1].text] == "year"):
            interval = _whole(t[j])
            if interval is None:
                continue
            j += 1
        # "other" is a word-form interval count -- same INTERVAL=2 the bare
        # "every other year" reading gives, accepted through the same
        # ``ctx.other`` vocabulary (see _recur_holiday above).
        elif (j < n and t[j].text in ctx.other and j + 1 < n
              and t[j + 1].text in ctx.units
              and ctx.units[t[j + 1].text] == "year"):
            interval = 2
            j += 1
        if j < n and t[j].text in ctx.units and ctx.units[t[j].text] == "year":
            j += 1
        # the date must start at (or just after) the skeleton: the only tokens
        # tolerated in the gap are articles or a short filler run ("on"/"in") --
        # never a weekday, number or unit that would belong to a different rule.
        def _scan_dm(start):
            for m in date_matches:
                if m.span[0] < start:
                    continue
                gap = t[start:m.span[0]]
                if len(gap) <= 2 and all(
                        g.text in ctx.articles
                        or (not g.is_number
                            and _weekday_here(ctx, g, True) is None
                            and g.text not in ctx.units and g.text not in ctx.every
                            and g.text not in ctx.weekday_word
                            and g.text not in ctx.weekend_word)
                        for g in gap):
                    return m
            return None

        # the plain skeleton scan must run FIRST: fused calendar_date shapes
        # ("el 1 de enero", "le 10 mai", "am 10. mai") carry their own day,
        # and letting the qualifier scan go first would swallow that day
        # ("el 1") as a bogus standalone qualifier.
        dm = _scan_dm(j)
        day_pre = None
        if dm is None:
            # a LEADING day qualifier ("every year on the 15th in june"):
            # consume it, resume the date scan beyond it, and apply the day
            # once the month resolves.
            got_pre = _monthly_bymonthday_qualifier(ctx, j)
            if got_pre is not None:
                day_pre, day_pre_end = got_pre
                dm = _scan_dm(day_pre_end)
        if dm is None:
            continue
        # Read month and day from the matched calendar_date slots, not a resolved datetime: a recurring date is
        # well-formed whatever the anchor's year, so "every 29th of february" maps to
        # YEARLY;BYMONTH=2;BYMONTHDAY=29 (the single-span resolver returns None in a non-leap year).
        md = _month_day_from_date_match(engine, dm)
        if md is None:
            continue
        month, day = md
        end = dm.span[1]
        if day_pre is not None:
            # the leading qualifier sits between i and dm.span[1], so it is
            # already consumed -- end does not move for it.
            day = day_pre
        else:
            # trailing day qualifier ("in june on the 15th") overrides the
            # calendar_date match's default day the same way.
            got_post = _monthly_bymonthday_qualifier(ctx, dm.span[1])
            if got_post is not None:
                day, end = got_post
            elif day is None:
                if _day_is_cut(ctx, end):
                    return None, frozenset()
                day = 1
        try:
            kw = {"interval": interval} if interval is not None else {}
            rule = _build_every("yearly", bymonth=month, bymonthday=day, **kw)
        except ValueError:
            # the named date recurs in no year ("every 31st of april").  This is
            # still the specific yearly-date frame -- consume it and report no
            # recurrence, rather than fall through to a wrong MONTHLY;BYMONTHDAY.
            decline(bad_day(None, month, day))
            return (None, set(range(i, end)))
        return (rule, set(range(i, end)))
    return None


# Recurrence finders, first match wins. The order is load-bearing and differs from definition order; it is
# enforced by ``test/test_recurrence_finder_order.py``. Three constraints hold:
#
# * ``_recur_every`` must run AFTER the specific finders: it is a greedy catch-all that claims the determiner
#   out of a longer frame ("every 10th of may", "first monday of every month", "jeden 25. dezember").
# * ``_recur_part_of_day`` must run LAST: "every morning on weekdays at 7" is a rule of weekdays.
# * ``_recur_habitual_weekday`` must run after the rest: a habitual phrase with a frequency count ("uma vez por semana
#   à segunda") has a weekday tail that belongs to the more specific reading.
#
# The other finders are mutually commutable (their frames do not overlap), so no further ranking is stated;
# ``_recur_repeated_numeral`` need only precede the two catch-alls.
_FINDERS = (_recur_scoped_ordinal, _recur_holiday,
            _recur_jurisdiction_holidays,
            _recur_date_anchored,
            _recur_once, _recur_on_weekdays, _recur_repeated_numeral,
            _recur_every, _recur_freq_days, _recur_freq_word,
            _recur_weekday_dayword_bare, _recur_habitual_weekday,
            _recur_part_of_day)

#: the finders whose rule is every week on some days
_WEEKDAY_FINDERS = (_recur_on_weekdays, _recur_freq_days,
                    _recur_weekday_dayword_bare, _recur_habitual_weekday)
