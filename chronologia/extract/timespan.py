"""Single-span date extraction: the ``extract_timespan`` implementation.

The declarative construction engine that turns a date written the way a human
writes it into the *referential width* of the phrase -- a half-open
:class:`~chronologia.astrodate.DateSpan`.  This module holds the single-span
public edges (:func:`extract_timespan`, :func:`extract_candidates`), the range
and open-range composition family, the per-dialect short/long scale policy, the
exclusion / impossible-date vetoes, the :class:`DateSpanResult` return type, and
the :class:`DateTimeEngine` facade with its lazy per-language engine cache.

The package ``chronologia.extract`` re-exports these names, so the public import
site is unchanged.  Keeping the implementation in this leaf module (which imports
only the engine-core modules, never the package ``__init__``) is what lets the
package ``__init__`` be a thin facade and lets :mod:`chronologia.extract.nseries`
import the shared helpers at module scope with no import cycle.
"""
from __future__ import annotations

import functools
import os
import re
import threading
import unicodedata
from contextvars import ContextVar
from datetime import MAXYEAR, MINYEAR, datetime, timedelta
from dataclasses import dataclass, field, replace
from typing import Dict, List, NamedTuple, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan, WideDuration
from chronologia.extract.anchored import (apply_anchored_offset,
                                              apply_compound_offset,
                                              apply_ordinal_count,
                                              marker_names_a_reference)
from chronologia.extract.business import apply_business_days
from chronologia.extract.confidence import REASON_CONFIDENCE, branch_prior
from chronologia.extract.compiler import ConstructionCompiler
from chronologia.extract.explain import ExplainTrace, explain
from chronologia.extract.impossible import capture, raising, reports_impossible
from chronologia.extract.loader import LOCALE_DIR, load_lang_spec
from chronologia.extract.matcher import (ConstructionMatcher,
                                         alarm_marker_span, follows_place_noun,
                                         is_date_part,
                                         is_alarm_bare_range,
                                         week_idiom_state)
from chronologia.extract.model import (LangSpec, Reason, Resolution, Token)
from chronologia.extract.normaliser import TemporalNormaliser
from chronologia.extract.pipeline import (consumed_extent, consumed_pieces,
                                          fold_tokens, join_extents,
                                          prematch_tokens, render_remainder,
                                          require_text)
from chronologia.extract.resolver import (DATE_CONSTRUCTIONS, Resolver,
                                              _daypart_band,
                                              _daypart_pm_side,
                                              _daypart_wraps_midnight,
                                              _small_night_hour,
                                              _hour_in_daypart,
                                              compose_date_clock,
                                              compose_date_daypart,
                                              compose_daypart_clock,
                                              daypart_follows_evening,
                                              _WEEK_START, _week_span)
from chronologia.extract.tokenizer import (Tokenizer, _ISO, _NUMDATE_ANY,
                                           _SLASHFRAC)


class _SpanAndRemainder(NamedTuple):
    span: DateSpan
    remainder: str


class DateSpanResult(_SpanAndRemainder):
    """Return of :func:`extract_timespan`: a span and the leftover text.

    A plain 2-tuple ``(span, remainder)`` for unpacking, plus the named fields
    ``.span`` (a :class:`~chronologia.astrodate.DateSpan`) and ``.remainder``.
    ``.reasons`` is a frozenset of :class:`~chronologia.Reason` that says why
    the reading has a low confidence; it is empty for a sure reading and is
    no part of the tuple or of equality.
    Named ``DateSpanResult`` because it wraps a :class:`DateSpan`; sibling of
    :class:`DurationResult` / :class:`RecurrenceResult`.
    """
    reasons: frozenset = frozenset()

    def __new__(cls, span, remainder, reasons=frozenset()):
        self = super().__new__(cls, span, remainder)
        self.reasons = frozenset(reasons)
        return self

    def __getnewargs__(self):
        return (*self, self.reasons)

    def __repr__(self):
        text = super().__repr__()
        if not self.reasons:
            return text
        return f"{text[:-1]}, reasons={set(self.reasons)!r})"


#: Deprecated former name of :class:`DateSpanResult`, kept as an alias through
#: the 1.x line. The wrapped payload is a ``DateSpan``, so the "DateSpan" name
#: is the coherent one; ``TimeSpanResult`` still imports and ``isinstance``-checks
#: identically (same type). Prefer :class:`DateSpanResult`.
TimeSpanResult = DateSpanResult


class DateTimeEngine:
    """Convenience facade wiring the stages for one language.

    Not a public API surface -- a test/introspection helper that runs the
    full pipeline (tokenize -> normalise -> match -> resolve) and returns
    every resolved construction in text order.
    """

    def __init__(self, spec: LangSpec,
                 compiler: Optional[ConstructionCompiler] = None):
        self.spec = spec
        self.compiler = compiler or ConstructionCompiler()
        self.compiled = self.compiler.compile(spec)
        self.tokenizer = Tokenizer(spec.tokenizer)
        self.normaliser = TemporalNormaliser(spec)
        self.matcher = ConstructionMatcher(self.compiled)
        self.resolver = Resolver(spec)

    def tokenize(self, text: str) -> Tuple[Token, ...]:
        # the single shared pre-match pipeline, identical to the one
        # explain() replays, so a trace never misrepresents a real parse
        return prematch_tokens(text, self.spec)

    def resolve(self, text: str, anchor: datetime) -> List[Resolution]:
        matches = self.matcher.match(self.tokenize(text))
        pairs = [(m, self.resolver.resolve(m, anchor)) for m in matches]
        pairs = [(m, r) for m, r in pairs if r is not None]
        return self._compose(pairs)

    def _compose(self, pairs) -> List[Resolution]:
        """Fold a lone clock_time (or a lone daypart) onto a lone date
        construction -- date span intersect clock -> minute span, or date narrowed
        to a daypart band -- otherwise return every resolution in text order."""
        clocks = [(m, r) for m, r in pairs if m.construction == "clock_time"]
        dayparts = [(m, r) for m, r in pairs
                    if m.construction == "daypart_ref"]
        dates = [(m, r) for m, r in pairs
                 if m.construction in DATE_CONSTRUCTIONS]
        merged = second = None
        if len(clocks) == 1 and len(dates) == 1:
            merged, second = compose_date_clock(dates[0][1], clocks[0][1]), \
                clocks[0][0]
        elif len(dayparts) == 1 and len(dates) == 1 and not clocks:
            name = self.spec.dayparts[dayparts[0][0].slots["DAYPART"].text]
            merged, second = compose_date_daypart(
                dates[0][1], dayparts[0][1], name), dayparts[0][0]
        if merged is not None:
            drop = {id(second), id(dates[0][0])}
            kept = [(m, r) for m, r in pairs if id(m) not in drop]
            start = min(dates[0][0].span[0], second.span[0])
            out = [(start, merged)] + [(m.span[0], r) for m, r in kept]
            return [r for _, r in sorted(out, key=lambda e: e[0])]
        return [r for _, r in pairs]

    def explain(self, text: str, anchor: datetime) -> ExplainTrace:
        return explain(text, self.spec, anchor)


_TIMESPAN_ENGINES: Dict[str, "DateTimeEngine"] = {}
#: guards the lazy, per-language engine cache.  The first ``extract_*`` call
#: for a language loads *only* that locale (nothing at import), compiles its
#: engine, and memoises it; the lock makes concurrent first-calls for
#: different languages from separate threads safe (each locale is loaded once,
#: and every later call for a language returns the identical cached engine).
_ENGINE_LOCK = threading.Lock()


def _timespan_engine(lang: str) -> "DateTimeEngine":
    """Return the memoised :class:`DateTimeEngine` for ``lang``.

    Lazy and cached: the locale is loaded and compiled on first use and never
    again.  Raises :class:`NotImplementedError` for languages that have no
    engine locale data (``chronologia/locale/<code>/lang.json``).
    """
    region = lang.strip().lower().replace("_", "-")
    code = region.split("-")[0]
    # English is the one base language whose NUMERIC day/month order splits by
    # region -- the US reads mdy ("03/04" = March 4), the rest of the anglosphere
    # dmy ("03/04" = 3 April).  The bare ``en`` locale ships the US default
    # (dmy=False); a Commonwealth region subtag flips it.  A region with an
    # override gets its own cached engine keyed on the full tag (mirroring the
    # region-keyed ``_REGION_SCALE`` default for the orthogonal scale feature).
    dmy_override = _REGION_DMY.get(region)
    week_override = _REGION_WEEK_START.get(region)
    number_lang = _REGION_NUMBER_LANG.get(region)
    cache_key = (region if dmy_override is not None or week_override is not None
                 or number_lang is not None else code)
    engine = _TIMESPAN_ENGINES.get(cache_key)
    if engine is not None:
        return engine
    with _ENGINE_LOCK:
        # re-check under the lock: another thread may have built it while we
        # waited, so a language is only ever compiled once
        engine = _TIMESPAN_ENGINES.get(cache_key)
        if engine is None:
            if not os.path.exists(os.path.join(LOCALE_DIR, code, "lang.json")):
                raise NotImplementedError(
                    f"extract_timespan has no locale data for {lang!r}; only "
                    f"languages with locale/<code>/lang.json are supported so far")
            spec = load_lang_spec(code)
            conv = spec.conventions
            if dmy_override is not None and conv.dmy != dmy_override:
                conv = replace(conv, dmy=dmy_override)
            if week_override is not None and conv.week_start != week_override:
                conv = replace(conv, week_start=week_override)
            if conv is not spec.conventions:
                spec = replace(spec, conventions=conv)
            if number_lang is not None:
                spec = replace(spec, number_lang=number_lang)
            engine = DateTimeEngine(spec)
            _TIMESPAN_ENGINES[cache_key] = engine
        return engine


#: Region subtags that override the bare code's numeric day/month order.  Only
#: English needs this: the bare ``en`` locale is US-mdy, so every dmy-convention
#: anglophone region must flip ``conventions.dmy`` back on.  Sources: each
#: country's national date-format norm (all dmy except the US).
_REGION_DMY = {
    "en-gb": True, "en-au": True, "en-nz": True, "en-ie": True,
    "en-in": True, "en-za": True,
}


#: Region subtags whose week begins on Sunday, overriding the bare code's own
#: ``week_start``.  The language default is a property of the language and is
#: never touched here: English and Portuguese both ship Monday, which is right
#: for the anglophone and lusophone regions that keep the ISO week, and only
#: the regions listed below depart from it.  Sources: CLDR supplemental data,
#: ``weekData/firstDay`` (US, CA and BR are ``sun``).
_REGION_WEEK_START = {
    "en-us": "sunday", "en-ca": "sunday", "pt-br": "sunday",
}


#: Region subtags whose numbers numtag reads with a lexicon of their own.
#: Brazilian Portuguese counts the short scale: Priberam, "bilião", sense 2,
#: "[Brasil] Mil milhões (10^9)".  So "dois bilhões e quinhentos milhões" is
#: 2.5*10^9 in pt-BR and 2.0005*10^12 in pt-PT.
_REGION_NUMBER_LANG = {"pt-br": "pt-BR", "fr-be": "fr-BE", "fr-ch": "fr-CH"}


# ---------------------------------------------------------------------------
# per-dialect short/long scale default (deep time: "a billion years ago")
# ---------------------------------------------------------------------------
#
# The short vs long scale ("billion" = 10^9 short, 10^12 long) is orthogonal to
# the locale's number/date grammar -- the SAME base locale data serves every
# region -- but the dialect default differs by naming country.  A full BCP-47
# code selects the dialect (``pt-BR`` short, ``pt-PT`` long) while loading the
# same base voc; a bare code is the naming country's own norm.  An explicit
# ``scale=`` kwarg hard-overrides both.  Precedence: explicit kwarg > region
# subtag > bare-code naming-country default.  Sources: Wikipedia, "Long and
# short scales" (per-language sections).
#
#: bare language codes whose naming country uses the LONG scale.  Continental
#: European Romance/Germanic (billion = 10^12; 10^9 is milliard/mil-millions):
#: pt(=pt-PT), es (RAE), fr (France), it, ca, gl, ro; de, nl, da, sv, nb, nn.
_LONG_SCALE_LANGS = frozenset({
    "pt", "es", "fr", "it", "ca", "gl", "ro",
    "de", "nl", "da", "sv", "nb", "nn",
})
#: explicit region dialects that override (or pin) the bare-code default.
#: pt-BR and en are short; en-GB has been short since the 1974 UK Treasury
#: switch (Hansard, HC Deb 20 Dec 1974); the continental *-<region> variants
#: pin their long default so a caller can be explicit.
_REGION_SCALE = {
    "pt-pt": "long", "pt-br": "short",
    "es-es": "long", "fr-fr": "long", "de-de": "long",
    "it-it": "long", "nl-nl": "long",
    "en-gb": "short", "en-us": "short",
}
#: every language not otherwise classified defaults to the SHORT scale -- the
#: modern SI-aligned trend and the reading English (the fallback base) already
#: uses.  A locale with no dialect-tagged scale voc resolves identically under
#: either mode, so this default is byte-neutral for them; it only bites the
#: languages that actually ship ``scale_*.short.voc`` / ``.long.voc`` data.


def _resolve_scale_mode(lang: str, scale):
    """The active short/long scale for ``lang`` given an optional ``scale``.

    ``scale`` (``"short"``/``"long"``/``None``) hard-overrides when set;
    otherwise a full BCP-47 region subtag picks the dialect and a bare code
    falls back to its naming country's norm.  Returns ``"short"`` or ``"long"``.
    """
    if scale is not None:
        if scale not in ("short", "long"):
            raise ValueError(
                f"scale must be 'short', 'long' or None, not {scale!r}")
        return scale
    key = lang.strip().lower().replace("_", "-")
    if key in _REGION_SCALE:
        return _REGION_SCALE[key]
    base = key.split("-")[0]
    return "long" if base in _LONG_SCALE_LANGS else "short"


#: default (English) range framing words, always available so English
#: behaviour is unchanged.  A language adds its own surfaces via the
#: ``from``/``to``/``between``/``and`` connectors (``marker_from.voc`` ...),
#: which are unioned in per language -- ranges are not English-only.  ``"-"``
#: is deliberately *not* a ``to`` word here: a hyphen is punctuation the
#: tokenizer drops, so a dash range separator is detected on the character gap
#: between two tokens instead (see :func:`_dash_between`).
_RANGE_FROM = ("from",)
_RANGE_TO = ("to", "until", "till", "through", "thru")
_RANGE_BETWEEN = ("between",)
_RANGE_AND = ("and",)
#: leading markers of an open-ended range -- "until friday" (open start,
#: bounded below by "now") and "since 2019" (open end, bounded above by
#: "now").  Languages add their own surfaces via the ``until``/``since``
#: connectors; the English defaults keep English working with no locale data.
_RANGE_UNTIL = ("until", "till", "through", "thru")
_RANGE_SINCE = ("since",)

#: a bare "A to B" is capped at two endpoints; a chain of range connectors
#: ("monday to monday to monday ...") is *scanned* for the first split, never
#: recursed once per connector, so a pathological connector run cannot exhaust
#: the stack -- everything past the first endpoint pair falls to the remainder.
_DASH_GAP = re.compile(r"\s+-+\s+")

#: an unspaced dash gap, as a written year range is set ("1914-1918"); the en
#: and em dashes are included because typeset prose uses them for exactly this.
_TIGHT_DASH = re.compile(r"[-–—]")

#: a slash gap, the ISO-8601 §4.4.1 time-interval separator ("2020/2021",
#: "2020-04/2020-06").  Unlike the dash, the slash also glues the components of
#: an English numeric date ("06/15/2020"), so it is trusted as an interval
#: separator ONLY between two year-first ISO endpoints (see ``_dash_between``).
_SLASH_GAP = re.compile(r"/")

#: a year-first ISO date endpoint -- a bare four-digit year ("2020") or an ISO
#: calendar/year-month literal the tokenizer kept whole ("2020-04",
#: "2020-06-15").  This is the ONLY shape a "/" is trusted to join into an
#: interval, so a numeric date whose first component is not a four-digit year
#: ("04/2020", "2020/04", "2024/03") is never mistaken for one.
_ISO_YEAR_FIRST = re.compile(r"\d{4}(?:-\d{1,2}){0,2}")
# a numeric date token in any written form: "2027-01-01", "01/01/2027",
# "15.06.2020", "20/12"
_NUMERIC_DATE = re.compile(f"{_ISO}|{_NUMDATE_ANY}|{_SLASHFRAC}")

#: the constructions a lone ``clock_time`` composes onto (its minute-wide time
#: placed on the day the date names).  A single composable-date set so the
#: synthesised day-wide results of the post-passes -- a business-day count
#: ("in 5 business days at 3pm"), an anchor-relative weekday count ("3 fridays
#: from now at noon"), the weekend-after-next -- fold with a trailing clock
#: exactly as a matcher-native date does, rather than being second-class to the
#: ``DATE_CONSTRUCTIONS`` the matcher itself emits.
_COMPOSABLE_DATES = DATE_CONSTRUCTIONS | {
    "business_days", "weekday_count", "weekend_after_next",
    "weekend_before_last", "weekend_ago", "after_next", "before_last"}

#: A weekday next to one of these LITERAL calendar dates is read as a restated
#: label of it ("Monday, March 2" -> March 2, weekday consumed).  A DERIVED date
#: (a business-day / anchored-offset / ordinal-count / holiday result) is NOT
#: labelable: a weekday beside it is a separate mention, not a restatement, and
#: swallowing it would silently drop a token that may even name a different day
#: than the computed date lands on.
_WEEKDAY_LABELABLE_DATES = frozenset({
    "calendar_date", "month_day_ref", "iso_date", "numeric_date",
    "numeric_day_month", "spoken_numeric_date", "reckoned_date",
    "nongregorian_date"})


def _conn_surfaces(spec, name, defaults):
    """The connector ``name`` as word lists (longest first) for token matching.

    The English defaults unioned with the language's own connector surfaces --
    the same set the old regex alternated over, but kept as tokens so a
    connector is recognised on the *stream*, never by scanning the raw string.
    """
    forms = set(defaults) | set(spec.connectors.get(name, ()))
    return sorted((f.lower().split() for f in forms if f),
                  key=len, reverse=True)


def _match_conn_at(tokens, i, surfaces):
    """Token length of the (possibly multi-word) connector at ``i``; 0 if none."""
    for words in surfaces:
        n = len(words)
        if i + n <= len(tokens) \
                and [t.text for t in tokens[i:i + n]] == words:
            return n
    return 0


def _is_written_year(token):
    """True for a bare four-digit number -- the shape a written year range uses."""
    return (token.is_number and token.raw is not None
            and len(token.raw) == 4 and token.raw.isdigit())


def _is_iso_year_first_token(token):
    """True when ``token`` is a year-first ISO endpoint ("2020", "2020-04").

    A "/" is the ISO-8601 interval separator, but it is also the English
    numeric-date separator, so it is only trusted as a separator between two of
    these -- both sides being year-first is what tells the interval apart from
    a numeric date (see :func:`_dash_between`)."""
    return (token.raw is not None
            and _ISO_YEAR_FIRST.fullmatch(token.raw) is not None)


def _dash_between(tokens, p, text):
    """True when a hyphen in the gap before token ``p`` separates two range
    endpoints.

    A dash range separator ("junho - agosto", "5 de junho - 12 de junho") is
    punctuation the tokenizer never emits, so it is read straight from the
    character gap between the adjacent tokens' recorded extents -- linear and
    anchored, no raw-string regex over the whole input.

    Spaced, the dash is unambiguous.  Tight ("1914-1918") it is only trusted
    between two four-digit numbers, which is what makes the rule safe: every
    other hyphenated numeric shape a date can wear is lexed as one token before
    this code ever sees it (an ISO date "2026-07-24", an ISO year-month
    "2026-07", a numeric date "5-6-24", an ISO week "2026-W01" -- all leave no
    gap at all), and no calendar component other than a year is written with
    four digits.  So "12-15" is not a range, "2026-07" is still a month, and
    "1914-1918" reads as the range it is instead of being refused."""
    a, b = tokens[p - 1].char_end, tokens[p].char_start
    if a is None or b is None:
        return False
    gap = text[a:b]
    if _DASH_GAP.fullmatch(gap) is not None:
        return True
    # the ISO-8601 time-interval separator "/": trusted only between two
    # year-first ISO endpoints ("2020/2021", "2020-04/2020-06"), so the English
    # numeric date ("06/15/2020") and a lone slashed pair ("04/2020",
    # "2020/04") -- neither of which is two year-first ISO dates -- are left to
    # the numeric-date reading untouched.
    if _SLASH_GAP.fullmatch(gap) is not None:
        return (_is_iso_year_first_token(tokens[p - 1])
                and _is_iso_year_first_token(tokens[p]))
    if _TIGHT_DASH.fullmatch(gap) is None:
        return False
    # A tight dash between two written years is the set year range ("1914-1918").
    if _is_written_year(tokens[p - 1]) and _is_written_year(tokens[p]):
        return True
    # A tight dash between two plain numerals is the day-range shorthand of the
    # languages that write it that way ("3-10 Temmuz", "3.-10. heinaekuuta").
    # It is safe to trust here because the *composition* still has to succeed:
    # a bare "12-15" leaves both endpoints unresolvable with no month to share,
    # so it never becomes a range -- only a pair where one side lends the other
    # a month (see :func:`_shared_context`) composes.
    return tokens[p - 1].is_number and tokens[p].is_number


def _ntolast_interior(tokens, p, k, spec, text):
    """Whether the connector at ``tokens[p:p + k]`` is the joint of an
    "<ordinal> to last" idiom ("the second-to-last friday", "the next-to-last
    monday") rather than a range boundary.

    The idiom spells its own ordinal with the language's ``to`` word, so the
    range detector would otherwise split "second-to-last" into a "second" ..
    "last friday" range -- a candidate that outranks the weekday reading and
    lands a week off.  Recognised by shape, not by surface: a single-token
    ``to`` connector with an ``ordlast`` word on its right and either a 2..4
    ordinal or an ``ntolast_next`` word on its left, the same surfaces and
    bounds :func:`_ntolast_ordn` reads the idiom with.

    Both gates matter.  The connector must be a ``to`` surface, so the ``and``
    split ("between the second and last friday of june") is never a candidate.
    And the locale must declare ``ntolast_next``, the vocabulary that goes with
    this idiom, so a language that merely pairs an ordlast word with its own
    range connector -- Spanish "del 2 al último día de junio", French "du 2 au
    dernier jour", Dutch "van 2 tot laatste dag" -- keeps a genuine range.
    """
    if p == 0 or k != 1 or p + k >= len(tokens):
        return False
    if not spec.connectors.get("ntolast_next"):
        return False
    to_words = {w for words in _conn_surfaces(spec, "to", _RANGE_TO)
                for w in words if len(words) == 1}
    if tokens[p].text not in to_words:
        return False
    if tokens[p + k].text not in spec.connectors.get("ordlast", ()):
        return False
    left = tokens[p - 1]
    if left.text in spec.connectors.get("ntolast_next", ()):
        return True
    # the ordinal is read off the PRE-fold stream here, where "second" is still
    # a word; folding the one token gives it the value the idiom is bounded by.
    folded = fold_tokens((left,), spec, text)
    return len(folded) == 1 and folded[0].is_number \
        and 2 <= (folded[0].value or 0) <= 4


def _first_to_split(tokens, left_start, to_surf, text, spec):
    """First "to"-connector at a boundary after ``left_start``.

    Returns ``(p, k)`` -- the connector begins at token ``p`` and spans ``k``
    tokens (``k == 0`` for a dash gap, which consumes no token) -- with a
    non-empty left (``tokens[left_start:p]``) and right side, or ``None``.
    Scanning left to right and returning the first hit mirrors the old
    non-greedy ``(.+?)`` that split on the *first* connector."""
    n = len(tokens)
    own = spec.connectors.get("to", frozenset()) | spec.connectors.get("until", frozenset())
    for p in range(left_start + 1, n):
        k = _match_conn_at(tokens, p, to_surf)
        # an English default that the language spells as a number is the
        # number: Danish "klokken to" is two o'clock
        if k == 1 and tokens[p].text not in own \
                and fold_tokens((tokens[p],), spec, text)[0].is_number:
            k = 0
        if k and p + k < n:                       # word connector, right non-empty
            if not _ntolast_interior(tokens, p, k, spec, text):
                return p, k
        if _dash_between(tokens, p, text):        # dash gap, right is tokens[p:]
            return p, 0
    return None


def _find_conn(tokens, surfaces):
    """``(pos, k)`` of the first connector from ``surfaces``, or ``None``.

    The range lead ("from", "between") is not always utterance-initial -- it
    is routinely preceded by a subject ("the shop is open from 9 to 5") or by
    a scoping qualifier ("next week from monday to friday").  Anchoring the
    lead scan at token 0 left that pre-text *inside* the left endpoint slice,
    where it could be swallowed by an unrelated construction ("week from
    monday" read as a week reference, re-anchoring the whole range a week
    late).  Scanning for the lead wherever it sits keeps the endpoint slices
    to the endpoints, and the pre-lead text goes to the remainder where it
    belongs.
    """
    for i in range(len(tokens)):
        k = _match_conn_at(tokens, i, surfaces)
        if k:
            return i, k
    return None


def _lead_at(tokens, surfaces, spec):
    """Where the range lead sits: ``(pos, k)`` or ``None``.

    Utterance-initial for any surface, anywhere for a surface that cannot be
    mistaken for a date particle (see :func:`_unambiguous_lead`).
    """
    k = _match_conn_at(tokens, 0, surfaces)
    if k:
        return 0, k
    return _find_conn(tokens, _unambiguous_lead(spec, surfaces))


def _weekday_lead(tokens, surfaces, to_surf, lead_required, spec):
    """``(pos, 1)`` of a mid-utterance particle lead that opens a weekday
    range, or ``None``.

    A lead surface that doubles as a date particle (see
    :func:`_unambiguous_lead`) is a lead when a weekday follows it and a
    "to" connector joins that weekday to a second weekday, with an optional
    article before the second: "abre de segunda a quinta", "del lunes al
    jueves".  A weekday takes no genitive day or month, so the particle
    reading cannot apply.  A number, daypart or meridiem after the range
    refuses the lead.  Only a connector in ``lead_required`` qualifies:
    any other connector reads the range unled, with the words before the
    lead kept in the left endpoint ("volgende week van donderdag tot ...").
    """
    weekdays = spec.weekdays
    articles = spec.connectors.get("article", ())
    n = len(tokens)
    for i in range(1, n - 3):
        if tokens[i + 1].text not in weekdays \
                or _match_conn_at(tokens, i, surfaces) != 1:
            continue
        j = i + 2
        if f"{tokens[i + 1].text} {tokens[j].text}" in weekdays:
            j += 1
        k = _match_conn_at(tokens, j, to_surf)
        if not k or " ".join(t.text for t in tokens[j:j + k]).lower() \
                not in lead_required:
            continue
        r = j + k
        if r < n - 1 and tokens[r].text in articles:
            r += 1
        if r < n and tokens[r].text in weekdays:
            # a time of day after the range ("de lunes a viernes por la mañana
            # sobre las 7") is the reading the speaker wants: no lead
            clock = spec.dayparts.keys() | spec.meridiems.keys()
            if any(t.is_number or t.text in clock for t in tokens[r + 1:]):
                return None
            return i, 1
    return None


def _unambiguous_lead(spec, surfaces):
    """``surfaces`` minus those that double as a date particle.

    A lead is only worth hunting for mid-utterance when its surface says
    "range" wherever it appears.  The Romance ``de`` is both the range lead
    ("de juny a agost") and the genitive that glues a date together ("5 de
    juny"), so scanning for it would split "5 de juny - 12 de juny" at the
    genitive and throw the day away.  Such a surface stays trusted only
    utterance-initially, where nothing precedes it to be a date.  English
    ``from`` is no one's particle, so it is scanned for freely.
    """
    particles = set(spec.connectors.get("of", ())) \
        | set(spec.connectors.get("at", ()))
    return [w for w in surfaces if " ".join(w) not in particles]


class RangeBound(NamedTuple):
    """One bound of a range as its own slice reads it, before the range rolls
    it into the other bound's cycle.  A slice keeps the month or year it
    borrows from its partner, and the right bound of a since-until range is
    read from the range start.  ``pieces`` holds the ``[start, end)`` offsets
    of each word the bound claims.

    A range helper returns ``(span, remainder, extent, left, right)``; an open
    range has one bound, and the other is ``None``.
    """
    span: DateSpan
    remainder: str
    pieces: Tuple[Tuple[int, int], ...]


def _is_sub_day(span) -> bool:
    width = span.end - span.start
    return isinstance(width, timedelta) and width < timedelta(days=1)


def _with_lead(got, prefix, lead_tok):
    """Prepend the pre-lead text to a composed range's remainder and widen its
    extent over the lead word."""
    span, rem, ext, left, right = got
    if prefix:
        rem = (prefix + " " + rem).strip() if rem else prefix
    return span, rem, join_extents(ext, consumed_extent(lead_tok)), left, right


def _day_before_range(text, prefix_tok, engine, anchor):
    """The day that the words right before a range's lead name, or ``None``.

    "monday between 10 and 11 am", "demain entre 10h et 11h": the words before
    the lead read as one whole calendar day that ends right at the lead.  The
    result is ``(midnight of that day, the tokens that name it, the tokens
    before them)``.  The words that open the day fold as they do for any
    date (:func:`_fold_date_article`): "on monday" takes its "on", and the "on"
    of "turn the lights on tomorrow" stays with the verb."""
    if not prefix_tok:
        return None
    folded = fold_tokens(tuple(prefix_tok), engine.spec, text)
    core = _resolve_core(folded, engine, anchor)
    if core is None:
        return None
    span, consumed = core
    start, end = span.start_datetime, span.end_datetime
    if (start is None or end is None or end - start != timedelta(days=1)
            or (start.hour, start.minute, start.second) != (0, 0, 0)):
        return None
    consumed = _fold_day_label(folded, consumed, engine.spec)
    consumed = _fold_date_article(folded, consumed, engine.spec, span)
    claimed = [p for p, t in enumerate(folded) if t.index in consumed]
    # the day ends at the lead, and no other word sits inside it
    if not claimed or claimed != list(range(claimed[0], len(folded))):
        return None
    return start, folded[claimed[0]:], folded[:claimed[0]]


def _crosses_midnight(span):
    """True when ``span``'s wall clock ends on a later calendar day than it
    starts -- it only became a band by rolling across midnight."""
    sd, ed = span.start_datetime, span.end_datetime
    return sd is not None and ed is not None and ed.date() > sd.date()


def _subtractive_clock_complete(text, sub, engine, anchor):
    """True when ``sub`` resolves whole as one sub-day clock time.

    The subtractive clock ("ten to eight pm" == ten minutes to eight) reads the
    entire slice as a single time of day.  When the SINGLE core consumes every
    token of the slice that carries text into a span narrower than a day, that
    reading is both available and complete -- proof the slice is one clock, not
    two range endpoints.  Used only to veto a clock-*range* that descended into
    a cross-midnight band (see :func:`_extract_range`)."""
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor)
    if core is None:
        return False
    span, consumed = core
    if span.end - span.start >= timedelta(days=1):
        return False
    return all(t.index in consumed
               for t in folded if t.char_start is not None)


def _frame_band(text, frame, engine, anchor):
    """The band a slice names when it is a whole daypart reference, else None.

    A slice with a number, a month or a weekday names a date, not a daypart.

    "heute Nachmittag", "esta tarde", "this afternoon": the slice resolves in
    full to a span of two hours or more and less than one day.
    """
    spec = engine.spec
    if any(t.is_number or t.text in spec.months or t.text in spec.weekdays
           for t in frame):
        return None
    got = _range_endpoint(text, frame, engine, anchor)
    if got is None or got[1]:
        return None
    span = got[0]
    if not timedelta(hours=2) <= span.end - span.start < timedelta(days=1):
        return None
    return span


def _fit_band(span, band):
    """``span`` moved onto the day of ``band`` so that it starts inside it.

    A bare hour reads the first twelve-hour half; the band picks the half.
    The band end is inclusive: CLDR closes some afternoons at 17:00, and
    speakers still say "this afternoon from five".  Returns ``None`` when
    neither half starts inside the band or the span is half a day or longer.
    """
    if span.end - span.start >= timedelta(hours=12):
        return None
    moved = _rebase(span, band.start)
    for shift in (timedelta(0), timedelta(hours=12)):
        start = moved.start + shift
        if band.start <= start <= band.end:
            return DateSpan(start, moved.end + shift)
    return None


_MAX_RANGE_WORDS = 12
_WEEK_PHRASE_WORDS = 4
_TAIL_DATE_WORDS = 4


def _read_framed(text, tokens, engine, anchor, scale_mode, band):
    """``(span, read)``: the clock range of ``tokens`` moved into ``band``."""
    read = _extract_plain_range(text, tokens, engine, anchor, scale_mode)
    if read is None or not all(
            b is not None and b.span.end - b.span.start < timedelta(days=1)
            for b in read[3:5]):
        return None
    span = _fit_band(read[0], band)
    return None if span is None else (span, read)


def _extract_daypart_range(text, tokens, engine, anchor, scale_mode):
    """A "from A to B" range framed by a daypart before or after it.

    "heute Nachmittag von zwei bis sechs Uhr", "esta tarde de tres a cinco",
    "fra klokken fem til syv i eftermiddag": the daypart says which half of
    the day the bare hours are in.  The range reads without the daypart, then
    moves into the daypart's band.
    """
    spec = engine.spec
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    words = {w for surface in (*spec.dayparts, *spec.meridiems)
             for w in surface.split() + surface.replace("-", " ").split()}
    marks = [i for i, t in enumerate(tokens) if t.text in words]
    if not marks:
        return None
    n = len(tokens)
    bands = {}      # a frame's band does not depend on the lead
    for i in range(n):
        if not _match_conn_at(tokens, i, leads):
            continue
        frames = [(j, j + k) for k in (4, 3, 2, 1) for j in (i - k,) if j >= 0]
        frames += [(j, j + k) for j in range(i + 2, n) for k in (4, 3, 2, 1)
                   if j + k <= n]
        for lo, hi in frames:
            if not any(lo <= m < hi for m in marks):
                continue
            if (lo, hi) not in bands:
                bands[lo, hi] = _frame_band(text, tokens[lo:hi], engine,
                                            anchor)
            band = bands[lo, hi]
            if band is None:
                continue
            after = lo > i
            got = stop = None
            if after:
                got = _read_framed(text, tokens[i:lo], engine, anchor,
                                   scale_mode, band)
                stop = hi
            else:
                # a daypart before the lead: the range is the shortest slice
                # that reads, grown while it reads the same and leaves
                # no word.
                for end in range(i + 3, min(n, i + _MAX_RANGE_WORDS) + 1):
                    read = _read_framed(text, tokens[i:end], engine, anchor,
                                        scale_mode, band)
                    if got is not None and (
                            read is None or read[0] != got[0]
                            or read[1][1] != got[1][1]):
                        break
                    if read is not None:
                        got, stop = read, end
            if got is None:
                continue
            span, rest = got[0], got[1][1]
            tail = render_remainder(text, list(tokens[stop:]))
            if not after and stop < n:
                # a date in the first words after the range: a whole day
                # dates the range ("in 2 days"); anything else may hold the
                # bounds ("de mayo"), so no range is read.
                edge = min(n, stop + _TAIL_DATE_WORDS)
                day = extract_timespan(
                    text[tokens[stop].char_start:tokens[edge - 1].char_end],
                    spec.lang, anchor, refuse=_refused.get())
                if day is not None:
                    if day.span.end - day.span.start != timedelta(days=1):
                        continue
                    # the day dates the range, so the range keeps its
                    # reasons: they go on the words of a range bound
                    marks = _marks.get()
                    bound = got[1][3] or got[1][4]
                    if marks is not None and day.reasons and bound:
                        marks.append((bound.pieces, day.reasons, False))
                    span = _rebase(span, day.span.start)
                    tail = " ".join(p for p in (
                        day.remainder,
                        render_remainder(text, list(tokens[edge:]))) if p)
            head = render_remainder(text, list(tokens[:i] if after
                                               else tokens[:lo]))
            rem = " ".join(p for p in (head, rest, tail) if p)
            return (span, rem,
                    join_extents(got[1][2], consumed_extent(tokens[lo:hi])),
                    got[1][3], got[1][4])
    return None


def _extract_range(text, tokens, engine, anchor, scale_mode="short"):
    """The range of ``tokens``, moved into the band of a daypart that frames
    it; the plain reading wins when it already gives the same span."""
    plain = _extract_plain_range(text, tokens, engine, anchor, scale_mode)
    got = _extract_daypart_range(text, tokens, engine, anchor, scale_mode)
    if got is None or (plain is not None and plain[0] == got[0]):
        return plain
    return got


def _extract_plain_range(text, tokens, engine, anchor, scale_mode="short"):
    """A "from A to B" / "between A and B" span, endpoints from two sub-parses.

    Token-native: the connector is found on the *pre-fold* token stream (so the
    number fold cannot swallow the ``and``/``to`` a range hinges on) and the two
    endpoints are resolved from slices of that stream, each folded on its own --
    never re-tokenized, never recursed back into range detection.  So a long
    connector chain is scanned once for the first split rather than recursed once
    per connector.

    Only fires when *both* sides parse on their own and the left edge is not
    after the right; otherwise returns ``None`` so the normal single-span path
    runs (this keeps "quarter to five" -- a clock, not a range -- from being
    read as a range)."""
    spec = engine.spec
    n = len(tokens)
    # the from-lead scan below and the lead branches fold and compose the
    # same slices more than once
    folded_memo, clock_memo = {}, {}

    def folded(sub):
        sub = tuple(sub)
        if sub not in folded_memo:
            folded_memo[sub] = _cardinals_folded(sub, spec, text)
        return folded_memo[sub]

    def clock_range(left_tok, right_tok):
        key = (tuple(left_tok), tuple(right_tok))
        if key not in clock_memo:
            clock_memo[key] = _compose_clock_range(text, left_tok, right_tok,
                                                   engine, anchor)
        return clock_memo[key]

    if n < 2:
        return None
    # a language's ``until`` word *is* its closed-range terminator: English
    # says so in the defaults above, where "until"/"till"/"through" are ``to``
    # words as much as "to" is.  Many locales declare their terminator only in
    # ``marker_until`` -- Persian "تا", Indonesian "sampai", Malay "hingga" --
    # and a closed range said with one of those used to fall through to the
    # OPEN reading, returning "from the left endpoint to now": a strictly
    # wider span than was uttered, with the stated terminator left in the
    # remainder.  Unioning the two connectors makes the word bind on both
    # readings in every language at once.  The open reading is untouched: a
    # leading marker sits at token 0, where :func:`_first_to_split` cannot
    # split because that would leave the left endpoint empty.
    # a "to" surface that is licensed ONLY after an explicit from/between lead
    # -- a directional/dative preposition too common to trust unconditionally
    # (Hebrew proclitic ל־ "to/for": "מ־ינואר ל־אפריל" is a range, a bare
    # "ל־3 שעות" is not).  A locale declares these via ``marker_to_after_from``;
    # they join the range terminators so the split can find them, and join the
    # lead-required guard below so a bare "A ל B" never fabricates a range.
    lead_only_to = tuple(spec.connectors.get("to_after_from", ()))
    to_surf = _conn_surfaces(
        spec, "to",
        _RANGE_TO + tuple(spec.connectors.get("until", ())) + lead_only_to)
    from_surf = _conn_surfaces(spec, "from", _RANGE_FROM)
    from_surf_words = {w for c in from_surf for w in c}
    between_surf = _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    and_surf = _conn_surfaces(spec, "and", _RANGE_AND)
    # lone clock-fraction words that a bare "A to B" must never treat as a
    # range endpoint (would hijack "quarter to five" / "čtvrt na päť")
    fraction_words = set(spec.clock_fractions) | {"quarter", "half", "a quarter"}
    # a "to" surface that is *also* the language's ``at`` marker is a hyper-common
    # preposition (Spanish/Portuguese "a" -- "a las 3", "vamos a Madrid") and so
    # is only trusted as a range boundary when an explicit ``from`` lead ("de",
    # "desde") disambiguates it: a bare "A a B" must not fabricate a range out of
    # "junio a las tres".  English "to"/"until" are not ``at`` markers, so this
    # set is empty for English and every other language leaves bare ranges intact.
    at_words = set(spec.connectors.get("at", ()))
    lead_required = {s.lower()
                     for s in set(spec.connectors.get("to", ()))
                     | set(spec.connectors.get("until", ()))
                     if s in at_words}
    lead_required |= {s.lower() for s in lead_only_to}
    # the marker word set that reads specifically as "until"/"till"/"through"
    # (never plain "to") -- used below to scope the month-fraction veto so it
    # never touches a bare "X to Y" range.
    until_words = {" ".join(w) for w in _conn_surfaces(spec, "until", _RANGE_UNTIL)}
    # the bare "to" surface itself (never "until"/"till"/"through") -- the
    # #660 double-bind veto below was originally scoped to ``until_words``
    # only, leaving "first half of august to 2030" to reproduce the same
    # self-contradictory span (2030-08-01..2031-01-01) that #660 fixed for
    # the until-words.  Its own comment flagged "to" as untouched; no test
    # pinned it.  Unioning the plain "to" surface here closes that gap while
    # leaving every other bare-"to" reading (clock ranges, date ranges,
    # duration connectors) untouched, since the veto still only fires when
    # the left side carries a fraction marker and the right side is a lone
    # bare year.
    bare_to_words = {" ".join(w) for w in _conn_surfaces(spec, "to", _RANGE_TO)} \
        - until_words
    # the period-fraction markers ("half"/"quarter") that name a HALF/QUARTER
    # OF A MONTH construction (``half_period``'s MONTH order, ``quarter_of_
    # month``) -- see the veto below.
    fraction_marker_words = (set(spec.connectors.get("half", ()))
                             | set(spec.connectors.get("quarter_word", ())))

    def endpoint(sub):
        return _range_endpoint(text, sub, engine, anchor, scale_mode=scale_mode)

    def previous(sub, start, bound):
        return _latest_reading(
            lambda at: _range_endpoint(text, sub, engine, at,
                                       scale_mode=scale_mode),
            anchor, start, bound)

    def following(sub, start):
        # the endpoint read from the day its range starts
        if not MINYEAR <= start.year <= MAXYEAR:
            return None
        at = anchor.replace(year=start.year, month=start.month, day=start.day,
                            hour=0, minute=0, second=0, microsecond=0)
        return _range_endpoint(text, sub, engine, at, scale_mode=scale_mode)

    def holding(sub, start, end, ending):
        # the latest reading of a yearly endpoint before ``start``, when it
        # makes a range that holds the anchor and does not end earlier in the
        # month it starts in
        now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        for back in range(1, 9):
            if start.year - back < MINYEAR:
                return None
            at = anchor.replace(year=start.year - back, month=1, day=1,
                                hour=0, minute=0, second=0, microsecond=0)
            got = _range_endpoint(text, sub, engine, at, scale_mode=scale_mode)
            if got is not None and got[0].start < start:
                begin = got[0].start.replace(tzinfo=None)
                stop = ending(got[0].start, end).replace(tzinfo=None)
                last = stop - timedelta(days=1)
                if (begin <= now < stop
                        and (last.month != begin.month
                             or last.day >= begin.day)):
                    return got[0].start
                return None
        return None

    def daily(sub):
        # an endpoint that names no day: read two days later, it is the same
        # clock two days later (a weekday or a holiday moves by a week, a
        # year, or not at all)
        here = endpoint(sub)
        try:
            other = anchor + timedelta(days=2)
        except OverflowError:
            # the last days of the calendar: read two days earlier
            other = anchor - timedelta(days=2)
        there = _range_endpoint(text, sub, engine, other,
                                scale_mode=scale_mode)
        return (here is not None and there is not None
                and abs(there[0].start - here[0].start) == timedelta(days=2))

    def bare_of(sub):
        return _bare_numeral(text, sub, engine, anchor)

    def monthly(sub):
        found = _monthly_endpoint(text, sub, engine)
        if found is None:
            return None
        return lambda bound: _monthly_start(text, sub, engine, anchor, bound,
                                            found)

    glue = set(spec.connectors.get("article", ())) \
        | set(spec.connectors.get("day_label", ()))

    def on_day(lead_at, got):
        # a day named right before the lead ("monday between 10 and 11 am")
        # dates a range of clock times: the range is read again from that
        # day's midnight, and kept only when it starts on that day and only
        # moves both ends of ``got`` by the same whole days, so an end that
        # reads without the anchor's day ("from now") is never replaced
        day = _day_before_range(text, tokens[:lead_at], engine, anchor)
        if day is None:
            return None
        start, used, rest = day
        again = _extract_plain_range(text, tokens[lead_at:], engine, start,
                                     scale_mode)
        if again is None:
            return None
        span, rem, ext, left, right = again
        s, e = span.start_datetime, span.end_datetime
        s0, e0 = got[0].start_datetime, got[0].end_datetime
        if None in (s, e, s0, e0):
            return None
        # wall clock: an end may carry a zone ("to 3:30 utc+2"), the day not
        s, e, s0, e0 = (x.replace(tzinfo=None) for x in (s, e, s0, e0))
        shift = s - s0
        if (not start <= s < start + timedelta(days=1) or e - e0 != shift
                or shift % timedelta(days=1)):
            return None
        before = render_remainder(text, list(rest))
        rem = (before + " " + rem).strip() if rem else before
        return span, rem, join_extents(ext, consumed_extent(used)), left, right

    def bare_day_words(own):
        # the day numeral of a bare endpoint, a suffix written onto it ("5th")
        # and the article or day label right before it; any other word of the
        # slice is not part of the reading
        lo = hi = next(i for i, t in enumerate(own)
                       if t.is_number and t.value is not None)
        while lo and own[lo - 1].text in glue:
            lo -= 1
        while hi + 1 < len(own) and own[hi + 1].char_start == own[hi].char_end:
            hi += 1
        return own[lo:hi + 1]

    def borrowed(sub, own=None):
        # a slice carrying tokens lent by the other endpoint; resolved through
        # the synthetic-token path so the lent words, which have no extent of
        # their own here, cannot surface in this endpoint's remainder.  Given
        # ``own``, the slice is a bare day read through the other endpoint's
        # month: the lent words hide its own words from the variant reading.
        got = _range_endpoint(text, sub, engine, anchor,
                              resolve=_variant_endpoint, scale_mode=scale_mode)
        if got is None or own is None:
            return got
        day = bare_day_words(own)
        return got[:4] + (consumed_extent(day), consumed_pieces(day))

    # -- A <from> B <until> (postposed) -------------------------------------
    # A locale whose "from" word is a postposition (``positions`` "from":
    # "post") closes a range with the "until" word after the right bound:
    # Hindi "सोमवार से बुधवार तक".  The left bound runs from the start of the
    # stream to the "from" word, so a leading word that no endpoint reads
    # blocks the range.
    if spec.positions.get("from") == "post":
        until_surf = _conn_surfaces(spec, "until", ())
        found = _find_conn(tokens, from_surf)
        if found is not None and until_surf and found[0] > 0:
            p, k = found
            close = _find_conn(tokens[p + k:], until_surf)
            if close is not None and close[0] > 0:
                q = p + k + close[0]
                mk = close[1]
                left_tok, right_tok = tokens[:p], tokens[p + k:q]
                suffix = render_remainder(text, list(tokens[q + mk:]))
                # the pair of markers frames the range as a lead does, so a
                # spoken cardinal is an hour ("चार बजे से पाँच बजे तक")
                lclock = folded(left_tok)
                rclock = folded(right_tok)
                got = None
                # a right clock with no daypart of its own stays in the left
                # one's daypart: "दोपहर चार बजे से पाँच बजे तक" ends at 17:00
                lent = [t for t in lclock if t.text in spec.dayparts]
                if len(lent) == 1 and not any(
                        t.text in spec.dayparts or t.text in spec.meridiems
                        for t in rclock):
                    word = lent[0].text
                    got = clock_range(
                        lclock, (Token(text=word, raw=word, index=-1),) + rclock)
                if got is None:
                    got = clock_range(lclock, rclock)
                if got is None:
                    got = _compose_range(left_tok, right_tok, endpoint,
                                         borrowed, spec, bare_of, monthly,
                                         previous, daily,
                                         following=following,
                                         holding=holding)
                if got is not None:
                    span, rem, ext, left, right = got
                    rem = (rem + " " + suffix).strip() if suffix else rem
                    ext = join_extents(ext, consumed_extent(tokens[p:p + k]))
                    return span, rem, join_extents(
                        ext, consumed_extent(tokens[q:q + mk])), left, right

    # -- from A to B, both bounds clock hours -------------------------------
    # A lead may sit mid-utterance even when it doubles as the genitive ("a
    # reunião decorre de 9 a 5"), and a locale may name terminators that only
    # join two hours (``marker_to_clock``: Portuguese "das duas às cinco",
    # where "às" also says "at" in "de 20/12 às 9h").  Neither frames a range
    # unless both bounds read as clock hours, which no genitive date ("5 de
    # junho a 12 de junho") does.
    clock_to = _conn_surfaces(spec, "to_clock", ()) + to_surf
    clock_words = (set(spec.meridiems) | set(spec.connectors.get("at", ()))
                   | set(spec.connectors.get("article", ())))
    for i in range(n - 2):
        k = _match_conn_at(tokens, i, from_surf)
        if not k:
            continue
        split = _first_to_split(tokens, i + k, clock_to, text, spec)
        if split is None:
            continue
        p, sk = split
        left_tok, right_tok = tokens[i + k:p], tokens[p + sk:]
        if i:
            # mid-utterance, a bound is the hour and its article or meridiem
            # only, so "de choclo ... a mi mamá" never pairs two stray numbers
            if len(left_tok) > _CLOCK_BOUND_MAX \
                    or len(right_tok) > _CLOCK_BOUND_MAX:
                continue
            head = next((t for t in left_tok if t.text not in clock_words),
                        None)
            if head is None or not folded((head,))[0].is_number:
                continue
        left = folded(left_tok)
        if i and not all(t.is_number or t.text in clock_words for t in left):
            continue
        right = folded(right_tok)
        if i and not all(t.is_number or t.text in clock_words for t in right):
            continue
        got = clock_range(left, right)
        if got is None:
            continue
        dated = on_day(i, got)
        if dated is not None:
            return dated
        # words before the lead that read as a date the range cannot sit
        # on ("na segunda terça de 9 às 17") leave the range to the readers
        # below rather than lose that date
        if i == 0 or endpoint(tokens[:i]) is None:
            return _with_lead(got, render_remainder(text, list(tokens[:i])),
                              tokens[i:i + k])

    # -- <week> from A to B, both weekdays ----------------------------------
    # A phrase that reads as one whole week and sits right before or after a
    # weekday range scopes it: the range is read again from the first day of
    # that week and kept only when it lies inside the week.
    articles = set(spec.connectors.get("article", ()))
    range_words = {w for ws in (from_surf, to_surf) for c in ws for w in c} \
        | articles | set(spec.weekdays)

    def scoped(week, rest):
        again = _extract_plain_range(text, rest, engine,
                                     week[0].start_datetime.replace(tzinfo=None),
                                     scale_mode)
        if again is None:
            return None
        span, rem, ext, left, right = again
        if week[0].start <= span.start and span.end <= week[0].end:
            return span, rem, join_extents(ext, week[4]), left, right
        return None

    def week_of(sub):
        week = endpoint(sub)
        if week is None or not set(week[1].lower().split()) <= articles \
                or week[0].end - week[0].start != timedelta(days=7):
            return None
        return week

    def unbroken(lo, hi):
        return not any(text[a.char_end:b.char_start].strip()
                       for a, b in zip(tokens[lo:hi], tokens[lo + 1:hi + 1]))

    for m in range(1, min(n - 2, _WEEK_PHRASE_WORDS + 1)):
        rest = tokens[m:]
        if sum(t.text in spec.weekdays for t in rest) != 2 \
                or not all(t.text in range_words for t in rest) \
                or tokens[m - 1].text in range_words or not unbroken(0, m):
            continue
        week = week_of(tokens[:m])
        got = week and scoped(week, rest)
        if got is not None:
            return got
    for m in range(max(2, n - _WEEK_PHRASE_WORDS - 1), n - 1):
        head = tokens[:m]
        if sum(t.text in spec.weekdays for t in head) != 2 \
                or not all(t.text in range_words for t in head) \
                or head[-1].text not in spec.weekdays \
                or not unbroken(m - 1, n - 1):
            continue
        week = week_of(tokens[m:])
        if week is None and tokens[m].text in from_surf_words:
            week = week_of(tokens[m + 1:])
        got = week and scoped(week, head)
        if got is not None:
            return got

    # -- from A to B -------------------------------------------------------
    at_from = _lead_at(tokens, from_surf, spec)
    at_between = _lead_at(tokens, between_surf, spec)
    # a "between" lead binds this branch too when the split below lands on a
    # lead-required "to" surface licensed only after a from/between lead (see
    # ``lead_only_to`` -- Hebrew's proclitic ל־ after בין, "בין ... ל...").
    # Without an explicit "from" lead of its own the between word was left
    # sitting in ``left_tok``, unowned by the date engine and so stranded in
    # the composed remainder; taking it as the lead here strips it exactly as
    # an explicit "from" lead is stripped.
    if at_from is None and at_between is None:
        at_from = _weekday_lead(tokens, from_surf, to_surf, lead_required, spec)
        # words before the lead that read as a date of their own ("la semaine
        # dernière", "le soir.") scope or end the phrase: no range here
        if at_from is not None and endpoint(tokens[:at_from[0]]) is not None:
            at_from = None
    if at_from is not None:
        lead_at, lead = at_from
    elif at_between is not None:
        lead_at, lead = at_between
    else:
        lead_at, lead = 0, 0
    split = _first_to_split(tokens, lead_at + lead, to_surf, text, spec)
    if split is not None:
        p, k = split
        left_tok, right_tok = tokens[lead_at + lead:p], tokens[p + k:]
        # "reminder for 3 to 5 pm": a meridiem at the far end makes the 3 an
        # hour of the range, so the alarm noun and "for" stay out of the
        # endpoint reading and go to the remainder
        alarm = alarm_marker_span(left_tok, spec) \
            if any(t.text in spec.meridiems for t in right_tok) else None
        alarm_words = ""
        if alarm is not None:
            alarm_words = render_remainder(text, list(left_tok[:sum(alarm)]))
            left_tok = left_tok[sum(alarm):]
        # a bare "A to B" (no from/between) is only trusted when the left side is
        # not a lone clock fraction word (avoids hijacking "quarter to five") AND
        # the connector is not an ``at``-ambiguous preposition (avoids fabricating
        # "junio a las tres" into a range); either trap is disarmed by a lead.
        led = bool(lead) or at_between is not None
        left_words = " ".join(t.text for t in left_tok)
        conn_words = " ".join(t.text for t in tokens[p:p + k]).lower()
        if (led or (left_words not in fraction_words
                    and conn_words not in lead_required)) \
                and not is_alarm_bare_range(left_tok, spec):
            prefix = render_remainder(text, list(tokens[:lead_at])) \
                if lead else ""
            prefix = (prefix + " " + alarm_words).strip()
            # an explicit lead licenses the bare-hour reading of a numeric
            # endpoint ("from 9 to 5"), which must be tried *before* the
            # generic composition so a borrowed meridiem cannot roll a day.
            got = None
            # an explicit lead ("from 9 to 5") OR a trailing meridiem that
            # already frames the pair as clock times ("9 to 5 pm") licenses the
            # bare-hour reading with its am/pm fallback, which must be tried
            # *before* the generic composition so a borrowed meridiem cannot
            # roll a bogus ~20h day-crossing span (9->21:00, then 5pm rolled to
            # tomorrow).  A bare "9 to 5" with no meridiem stays the subtractive
            # clock ("nine minutes to five"), untouched.
            # Under a lead a spoken cardinal is an hour too ("from two to
            # six"); unled, "ten to eight pm" stays the subtractive clock.
            if led:
                got = clock_range(folded(left_tok), folded(right_tok))
            elif _trailing_meridiem(right_tok, spec) is not None \
                    or _trailing_meridiem(left_tok, spec) is not None:
                got = clock_range(left_tok, right_tok)
            if got is None:
                # "since january ... until friday": the month after "since"
                # has begun, whatever the marker's place in the range
                since = any(tokens[i].text in spec.months
                            and _since_marker_before(i, tokens, spec)
                            is not None for i in range(lead_at, p))
                got = _compose_range(left_tok, right_tok, endpoint,
                                     borrowed, spec, bare_of, monthly,
                                     previous, daily, since=since,
                                     following=following,
                                     holding=holding)
            # A month-fraction left endpoint ("first half of august", "third
            # quarter of february") whose right side is a BARE lone year
            # joined by "until"/"till"/"through" double-binds that year: the
            # same token both fills the fraction construction's own optional
            # YEAR slot (via _lend_year, so the left resolves the correct
            # in-year fraction span) AND is read again as its own full
            # calendar-year endpoint, whose ``.end`` then closes the range --
            # "first half of august, until 2030" would otherwise yield
            # 2030-08-01..2031-01-01, a self-contradictory span (a half-month
            # start paired with a whole-year end).  Refuse rather than surface
            # it; a bare "to" ("first half of august to 2030") and any left
            # side that is not a month-fraction (bare "june until 2030") are
            # untouched -- both compose exactly as before.
            if got is not None \
                    and any(t.text in fraction_marker_words for t in left_tok) \
                    and (conn_words in until_words or conn_words in bare_to_words) \
                    and bare_of(right_tok) is not None:
                got = None
            # A bare (unled) "MINUTE to HOUR pm" is the subtractive clock
            # ("ten to eight pm" == ten minutes to eight pm == 19:50), not a
            # range.  Read as two endpoints the same-meridiem pair descends
            # (10pm > 8pm), so the composed span only exists by rolling the
            # right end across midnight -- an absurd ~22h cross-midnight band
            # that would still preempt the correct minute-wide clock.  When the
            # whole slice resolves cleanly as one sub-day clock (the subtractive
            # reading is available AND complete) and the composed range only
            # spans by crossing midnight, the range is that misreading: bail so
            # the single-span path returns the subtractive clock.  An explicit
            # lead ("from 10 pm to 8 am") is a deliberate range and is untouched,
            # as is any ascending same-day pair ("5 to 9 am", "8 to 11 pm"),
            # which never crosses midnight.
            if got is not None and not led \
                    and _crosses_midnight(got[0]) \
                    and _subtractive_clock_complete(
                        text, tokens[lead_at + lead:], engine, anchor):
                return None
            # a from-lead found mid-utterance after unrelated words does not
            # end at a clock of its own: "campo da tennis per oggi alle sei"
            # is a clock on today, not "from today to 6"
            if (got is not None and lead_at > 0 and at_from is not None
                    and at_between is None and got[3].pieces):
                head = next((i for i, t in enumerate(tokens)
                             if t.char_start == got[3].pieces[0][0]), None)
                function_words = (spec.connectors.get("article", frozenset())
                                  | spec.connectors.get("date_article", frozenset()))
                gap = tokens[lead_at + lead:head]
                if (head is not None
                        and not any(t.text in from_surf_words for t in gap)
                        and any(t.text not in function_words
                                and t.text not in spec.units for t in gap)
                        and _is_sub_day(got[4].span)):
                    got = None
            if got is not None:
                return (on_day(lead_at, got)
                        or _with_lead(got, prefix,
                                      tokens[lead_at:lead_at + lead]))

    # -- between A and B ---------------------------------------------------
    if at_between is not None:
        lead_at, lead = at_between
        split = _first_to_split(tokens, lead_at + lead, and_surf, text, spec)
        if split is not None:
            p, k = split
            left_tok, right_tok = tokens[lead_at + lead:p], tokens[p + k:]
            prefix = render_remainder(text, list(tokens[:lead_at]))
            got = clock_range(left_tok, right_tok)
            if got is None:
                got = _compose_range(left_tok, right_tok, endpoint,
                                     borrowed, spec, bare_of, monthly,
                                     previous, daily, following=following,
                                     holding=holding)
            if got is not None:
                return (on_day(lead_at, got)
                        or _with_lead(got, prefix,
                                      tokens[lead_at:lead_at + lead]))

    # -- A <and> B <between> (postposed) ------------------------------------
    # Turkish, Hungarian and Finnish frame a closed range with the "between"
    # word placed AFTER the pair instead of before it ("3 Mart ile 5 Nisan
    # arasında" == "3 March and 5 April between"), unlike English/Romance
    # "between A and B".  A locale opts in with its own ``marker_between_post
    # .voc`` (-> ``spec.connectors["between_post"]``); the set is empty by
    # default so no other language's bare "A and B" is ever mistaken for a
    # range -- the trailing marker is what licenses the bind, exactly as the
    # leading "between"/"from" licenses the preposed readings above.  Requiring
    # the marker (never binding on the bare pair alone) is deliberate: "3 Mart
    # ile 5 Nisan" with no "arasında" stays two unrelated mentions, mirroring
    # how a bare "A to B" needs its own licence (see ``lead_required`` above).
    between_post_surf = _conn_surfaces(spec, "between_post", ())
    if between_post_surf:
        split = _first_to_split(tokens, 0, and_surf, text, spec)
        if split is not None:
            p, k = split
            marker = _find_conn(tokens[p + k:], between_post_surf)
            if marker is not None:
                m_off, mk = marker
                q = p + k + m_off
                left_tok, right_tok = tokens[:p], tokens[p + k:q]
                suffix = render_remainder(text, list(tokens[q + mk:]))
                got = clock_range(left_tok, right_tok)
                if got is None:
                    got = _compose_range(left_tok, right_tok, endpoint,
                                         borrowed, spec, bare_of,
                                         monthly, previous, daily,
                                         following=following,
                                     holding=holding)
                if got is not None:
                    span, rem, ext, left, right = got
                    rem = (rem + " " + suffix).strip() if suffix else rem
                    return span, rem, join_extents(
                        ext, consumed_extent(tokens[q:q + mk])), left, right
    return None


#: the surfaces "now" resolves from -- the anchor instant.  Kept as a connector
#: (``marker_now.voc`` -> ``spec.connectors["now"]``) so a locale supplies its
#: own; the English defaults carry the bare word and its "right now" intensifier.
_NOW_WORDS = ("now", "right now")


def _now_surfaces(spec):
    return _conn_surfaces(spec, "now", _NOW_WORDS)


def _is_now_slice(sub, spec):
    """True when ``sub`` is *exactly* a "now" surface ("now" / "right now").

    Matched whole-slice only, so it never fires inside a longer phrase ("now and
    then", "for now"): those carry extra tokens and so are not a bare "now".
    """
    if not sub:
        return False
    words = [t.text.lower() for t in sub]
    return any(words == w for w in _now_surfaces(spec))


def _now_span(anchor):
    """The anchor instant as a zero-width span ("now" is a point, not a band)."""
    now = AstroDate.from_datetime(anchor)
    return DateSpan(now, now)


#: the bare English surfaces for New Year's Day that carry NO "day"/"eve" tail.
#: Held in code, NOT as a well-known spoken alias, on purpose: a "new year"
#: holiday surface would be folded into a single multiword token and so would
#: shadow the ``hebrew_new_year`` construction ("the hebrew new year 5786"),
#: whose grammar needs "new" and "year" as separate slots.  Matching the bare
#: surface here -- only as a whole endpoint slice or a whole standalone
#: utterance -- resolves "from Christmas to New Year" and a lone "New Year"
#: without touching the token fold.  "new year's day"/"new years day" keep
#: resolving through the ordinary holiday path.
_NEW_YEAR_WORDS = (("new", "year"), ("new", "years"))


def _is_new_year_slice(sub, spec):
    """True when ``sub`` is exactly the bare "new year"/"new years" surface."""
    if not sub:
        return False
    words = tuple(t.text.lower() for t in sub)
    return words in _NEW_YEAR_WORDS


def _new_year_span(anchor):
    """New Year's Day (Jan 1) as a whole-day span, the occurrence on or after
    the anchor date -- the same choice a bare holiday reference makes."""
    from chronologia.civil_holidays import WELL_KNOWN_BY_KEY
    wk = WELL_KNOWN_BY_KEY.get("new_year")
    year = anchor.year
    got = wk.date_for(year)
    if got is not None and got[0] < anchor.date():
        year += 1
    span, _basis = wk.span_for(year)
    return DateSpan(span.start, span.end)


def _range_endpoint(text, sub, engine, anchor, resolve=None, scale_mode="short"):
    """A range endpoint carrying its *granularity kind* and whether its year was
    pinned, so :func:`_compose_range` can roll it without fabricating.

    Returns ``(span, remainder, kind, pinned, extent, pieces)`` or ``None``,
    where ``extent`` is the character extent of the words the slice consumed
    and ``pieces`` the offsets of each of those words.
    ``kind`` is:

    * ``"clock"`` -- a sub-day span (a time of day); its cycle is one day, so a
      right endpoint that lands before the start ("10 pm to 2 am") rolls a day;
    * ``"weekday"`` -- a bare weekday, a day-wide span whose cycle is one week
      ("monday to friday"); it rolls a week;
    * ``"dated"`` -- a calendar date / month / year / era, whose year was
      already placed by the endpoint's own resolution (prefer_future).  A dated
      endpoint is **never** day/week-rolled: rolling a fixed calendar date by
      single days is exactly the fabrication that turned "june 12 2020 to june 5
      2020" into a bogus one-day span.

    ``pinned`` is True when the slice carries an explicit year (a year-magnitude
    number).  A pinned endpoint's cycle is fixed, so the straddle pull-back that
    repairs a bare, prefer_future-flung endpoint must not touch it.

    ``resolve`` names which reader the slice goes through; it defaults to the
    plain one and is swapped for :func:`_variant_endpoint` when the slice
    carries tokens lent by the other endpoint, whose text belongs to that
    endpoint and so must not reach this one's remainder.
    """
    # "now" as an endpoint is the anchor instant: a fixed point, never rolled or
    # year-pulled (kind "dated", pinned).  Wiring it here is what lets "from now
    # to X" / "between now and X" compose as [anchor, X] instead of collapsing to
    # X's point when the "now" endpoint failed to resolve.
    if _is_now_slice(sub, engine.spec):
        return (_now_span(anchor), "", "dated", True, consumed_extent(sub),
                consumed_pieces(sub))
    # a bare "new year" endpoint is New Year's Day -- a fixed calendar date, so
    # dated and pinned (never rolled).  This is what binds the trailing holiday
    # of "from Christmas to New Year" instead of dropping it and collapsing the
    # range onto Christmas.
    if _is_new_year_slice(sub, engine.spec):
        return (_new_year_span(anchor), "", "dated", True,
                consumed_extent(sub), consumed_pieces(sub))
    resolve = resolve or _resolve_endpoint
    pinned = any(t.is_number and t.value is not None and t.value >= 100
                 for t in sub)
    weekday = any(t.text in engine.spec.weekdays for t in sub)
    got = resolve(text, sub, engine, anchor, scale_mode=scale_mode)
    if got is not None:
        span, rem, ext, pieces = got
        deep_time = False
        width = span.end - span.start
        if isinstance(width, WideDuration):
            # a deep-time endpoint (a geological epoch spanning millions of
            # years) is wider than any timedelta, so subtracting its endpoints
            # yields a WideDuration.  It is a wider-than-a-day span (so never
            # clock/weekday), and its own "deep_time" kind lets _compose_range
            # treat a reversed range spanning it as an acyclic interval to swap
            # rather than a civil ordering error to refuse.
            sub_day = day_wide = False
            deep_time = True
        else:
            sub_day = width < timedelta(days=1)
            day_wide = width <= timedelta(days=1)
        if sub_day:
            kind = "clock"
        elif day_wide and weekday:
            kind = "weekday"
        elif deep_time:
            kind = "deep_time"
        else:
            kind = "dated"
        return span, rem, kind, pinned, ext, pieces
    bw = _bare_weekday_endpoint(sub, engine, anchor)
    if bw is not None:
        return bw[0], bw[1], "weekday", pinned, bw[2], bw[3]
    return None


#: pre-fold tokens in a mid-text clock bound: "as vinte e três da tarde"
_CLOCK_BOUND_MAX = 6
#: the hours a bare numeral may name on a 12-hour clock
_BARE_HOUR = (1, 12)
#: the hours a bare numeral names only on a 24-hour clock
_BARE_HOUR_24 = (13, 23)


def _align_awareness(left_span, right_span):
    """The two endpoint spans read on a common UTC offset.

    A zone literal binds to the endpoint that carries it ("from noon to 3:30
    utc+2"), leaving the other endpoint naive -- and comparing a naive to an
    aware value raises :class:`TypeError`, which the public extractors
    (documented as "returns ``None``, never raises") must never surface.

    A range is one interval, so its two ends are read on **one** clock: the
    naive endpoint is taken to be a *wall clock in the zone the other endpoint
    names*.  "from noon to 3:30 utc+2" is noon UTC+2 to 3:30 UTC+2 -- the
    reading a speaker intends when they name the zone once for the pair.  The
    wall-clock reading is preserved (the offset is *attached*, never
    converted), so no stated time is silently shifted.  When neither or both
    endpoints are aware the pair is already common and is returned untouched.
    """
    lz = left_span.start.tzinfo
    rz = right_span.start.tzinfo
    if (lz is None) == (rz is None):
        return left_span, right_span
    zone = rz if lz is None else lz

    def attach(span):
        if span.start.tzinfo is not None:
            return span
        return DateSpan(span.start.replace(tzinfo=zone),
                        span.end.replace(tzinfo=zone))

    return attach(left_span), attach(right_span)


def _in_zone_of(value, other):
    """``value`` as a wall clock in the zone ``other`` names, when ``value``
    is naive and ``other`` is aware; otherwise ``value`` unchanged.

    The anchor ("now") is a naive wall clock, so a zone an endpoint names
    ("until 1pm utc+2") governs it the way :func:`_align_awareness` lets a zone
    govern the other end of a range."""
    if value.tzinfo is None and other.tzinfo is not None:
        return value.replace(tzinfo=other.tzinfo)
    return value


def _roll_after(span, start, step):
    """``span`` advanced by whole ``step``s until it ends after ``start``.

    The cycle count is computed arithmetically rather than stepped.  Stepping
    cost the *day distance* between the endpoints, which the utterance chooses
    freely via its year -- "from june 12 9999 to 3:30" spun ~2.9 million
    iterations (~45 s) inside a synchronous intent parse.  The answer is a
    division, so it is O(1) whatever the distance.
    """
    delta = start - span.end
    if delta < timedelta(0):
        return span
    n = delta // step + 1
    return DateSpan(span.start + n * step, span.end + n * step)


def _dateless_clock(sub, spec):
    """True when the slice names *only* an hour (plus its meridiem).

    Such an endpoint carries no day of its own, so it is the one that gets
    placed on the other endpoint's day.
    """
    return not [t for t in sub
                if not (t.is_number and t.value is not None)
                and t.text not in spec.meridiems]


def _bare_hour_pos(sub, spec, hours=_BARE_HOUR):
    """Index in ``sub`` of a lone hour written *without* a meridiem, else None.

    The slice must carry exactly one integer 1..12 and no am/pm word of its
    own -- "9" in "from 9 to 5", "5" in "5 on tuesday".  A clock literal
    ("09:00") is a single lexical token and is not a bare number, so an
    explicit time is never second-guessed.
    """
    nums = [i for i, t in enumerate(sub) if t.is_number and t.value is not None]
    if len(nums) != 1 or any(t.text in spec.meridiems for t in sub):
        return None
    v = sub[nums[0]].value
    if v != int(v) or not hours[0] <= int(v) <= hours[1]:
        return None
    return nums[0]


def _meridiem_surfaces(spec):
    """The shortest ``(am, pm)`` surface the language spells a half-day with."""
    def pick(offset):
        forms = sorted((s for s, off in spec.meridiems.items() if off == offset),
                       key=len)
        return forms[0] if forms else None
    return pick(0), pick(12)


def _with_meridiem(sub, pos, surface):
    """``sub`` with ``surface`` spliced in right after the hour at ``pos``.

    The spliced tokens are synthetic: they carry no character extent, which is
    exactly how :func:`_variant_endpoint` keeps them out of the remainder.
    """
    extra = tuple(Token(text=w, raw=w, index=-1 - i)
                  for i, w in enumerate(surface.split()))
    return tuple(sub[:pos + 1]) + extra + tuple(sub[pos + 1:])


def _variant_endpoint(text, sub, engine, anchor, scale_mode="short"):
    """:func:`_resolve_endpoint` over a slice carrying synthesised tokens.

    Identical to the real path except that the remainder is rendered from the
    *original* tokens only -- a synthesised meridiem has no extent in the
    utterance and must never surface as leftover text.
    """
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor, text=text,
                         scale_mode=scale_mode, endpoint=True)
    if core is None:
        return None
    span, consumed = core
    left = [t for t in folded
            if t.index not in consumed and t.char_start is not None]
    return (span, render_remainder(text, left),
            consumed_extent(folded, consumed),
            consumed_pieces(folded, consumed))


def _numeral_is_free(text, sub, engine, anchor, pos):
    """Whether the numeral at ``pos`` is unclaimed by the slice's own reading.

    A numeral that the endpoint already spends on a date field is not
    available to be re-read as an hour.  Catalan "de 5 de juny a 12 de juny"
    is the case that matters: each endpoint holds exactly one numeral and no
    meridiem, so it *looks* like a bare hour, but the 5 is the day of June --
    re-reading it produced "1 June at 05:00", a silent-wrong that threw the
    day away.  In "from 9 to 5" (and in "5 on tuesday", where the reading is
    the weekday and the 5 is left over) the numeral is genuinely spare, so
    the hour reading stands.
    """
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor)
    if core is None:                # nothing read it at all -- it is free
        return True
    _, consumed = core
    numerals = [t for t in folded if t.is_number and t.value is not None]
    return not numerals or numerals[0].index not in consumed


def _clock_candidates(text, sub, engine, anchor, borrow=None):
    """Ordered clock readings of one endpoint slice.

    The literal reading first, then -- only for a slice whose hour is written
    bare -- the borrowed meridiem (the one the *other* endpoint spells out),
    then am, then pm.  Preference order is the whole point: the borrowed
    meridiem stays first, so "between 3 and 5 pm" keeps reading 15:00, and the
    am/pm fallbacks exist only for the pairings the borrow cannot satisfy.
    Readings a day or wider are not clocks and are dropped.
    """
    spec = engine.spec
    out = []
    got = _resolve_endpoint(text, sub, engine, anchor)
    if got is not None:
        out.append(got)
    pos = _bare_hour_pos(sub, spec)
    if pos is not None and _numeral_is_free(text, sub, engine, anchor, pos):
        am, pm = _meridiem_surfaces(spec)
        order = [s for s in (borrow, am, pm) if s is not None]
        seen = set()
        for surf in order:
            if surf in seen:
                continue
            seen.add(surf)
            v = _variant_endpoint(text, _with_meridiem(sub, pos, surf),
                                  engine, anchor)
            if v is not None:
                out.append(v)
    pos = _bare_hour_pos(sub, spec, _BARE_HOUR_24)
    if pos is not None and _numeral_is_free(text, sub, engine, anchor, pos):
        # "das 14 às 16": the hour reads as the clock literal "14:00"
        hour = f"{int(sub[pos].value)}:00"
        clock = replace(sub[pos], text=hour, raw=hour, is_number=False,
                        value=None)
        v = _variant_endpoint(text, tuple(sub[:pos]) + (clock,)
                              + tuple(sub[pos + 1:]), engine, anchor)
        if v is not None:
            out.append(v)
    return [c for c in out if c[0].end - c[0].start < timedelta(days=1)]


def _rebase(span, day):
    """``span`` moved to the calendar day of ``day``, keeping its wall clock."""
    start = span.start.replace(year=day.year, month=day.month, day=day.day)
    return DateSpan(start, start + (span.end - span.start))


def _cardinals_folded(sub, spec, text):
    """``sub`` folded, so a spoken cardinal ("two", "zwei") is a number token.

    The range slices come from the pre-fold stream.  A slice whose fold makes
    an ordinal ("fifth") stays as it is: an ordinal is no hour.
    """
    folded = fold_tokens(tuple(sub), spec, text)
    return tuple(sub) if any(t.ordinal for t in folded) else folded


def _compose_clock_range(text, left_tok, right_tok, engine, anchor):
    """A clock range one of whose endpoints writes its hour bare, or ``None``.

    An explicit ``from``/``between`` lead says "these two are the ends of one
    interval", which licenses two readings a bare numeral never gets on its
    own: it is an **hour** ("from 9 to 5" is a working day, not "nine minutes
    to five"), and its meridiem is whichever one makes the pair a single
    coherent interval.

    The precedence rule: try the endpoint readings in preference order --
    literal first, then the meridiem borrowed from the other endpoint, then
    am, then pm -- and take the **first pairing that fits inside one day**.
    The dateless endpoint is placed on the other's day, so no reading is
    accepted at the price of a day roll.  "from 9 to 5 pm" therefore reads
    09:00-17:00 rather than borrowing the ``pm`` into a 20-hour span, while
    "between 3 and 5 pm" still borrows it, because there the borrow fits.

    Returns ``None`` -- deliberately, so the generic composition and then the
    plain single-span path (including the subtractive clock, which is correct
    English wherever no lead frames a range) get their turn -- whenever no
    pairing fits.  Fires only when an endpoint's hour is actually bare, so an
    explicit range ("from 9am to 5pm", "from 09:00 to 17:00") is untouched.
    """
    spec = engine.spec
    # a bare number governed by a trailing DURATION unit is a duration, not a
    # clock -- "6 to 8 hours" / "5 to 10 minutes" name an interval length, not
    # two times of day.  Reading them as hours fabricated a bogus clock span
    # ("cook for 6 to 8 hours" -> 07:54) and stranded the unit in the
    # remainder.  A unit anywhere in either endpoint slice vetoes the clock
    # reading, so the phrase falls through to ``None`` and defers to
    # :func:`extract_duration`.  A genuine clock range never carries a duration
    # unit ("6 to 8 pm", "from 9 to 5"), so this leaves every real range intact.
    units = set(spec.units) | set(spec.singular_units)
    if any(t.text in units for t in left_tok) \
            or any(t.text in units for t in right_tok):
        return None
    # a 24-hour bare hour counts only when both bounds are hours alone
    # ("das 14 às 16"); "tra i candidati ... alle 22" pairs no range
    glue = (set(spec.meridiems) | set(spec.connectors.get("at", ()))
            | set(spec.connectors.get("article", ())))
    hours_only = all(t.is_number or t.text in glue
                     for t in (*left_tok, *right_tok))
    if all(_bare_hour_pos(side, spec) is None for side in (left_tok, right_tok)) \
            and not (hours_only and any(
                _bare_hour_pos(side, spec, _BARE_HOUR_24) is not None
                for side in (left_tok, right_tok))):
        return None
    borrow = _borrowable_meridiem(right_tok, spec)
    lefts = _clock_candidates(text, left_tok, engine, anchor,
                              borrow.text if borrow is not None else None)
    rights = _clock_candidates(text, right_tok, engine, anchor)
    if not lefts or not rights:
        return None
    # the endpoint with no day of its own is the one that moves; when both are
    # dateless the right joins the left, matching the generic composition's
    # left-anchored reading ("from 9am to 5pm" and "from 9 to 5" agree).
    move_left = _dateless_clock(left_tok, spec) \
        and not _dateless_clock(right_tok, spec)
    day = timedelta(days=1)
    for lspan, lrem, lext, lpieces in lefts:
        for rspan, rrem, rext, rpieces in rights:
            ls, rs = _align_awareness(lspan, rspan)
            ls, rs = (_rebase(ls, rs.start), rs) if move_left \
                else (ls, _rebase(rs, ls.start))
            if ls.start < rs.end <= ls.start + day:
                rem = " ".join(p for p in (lrem, rrem) if p).strip()
                return (DateSpan(ls.start, rs.end), rem,
                        join_extents(lext, rext),
                        RangeBound(lspan, lrem, lpieces),
                        RangeBound(rspan, rrem, rpieces))
    return None


def _lone_numeral(sub):
    """The single token of a slice that is nothing but one numeral, else None.

    Such an endpoint says a number and nothing else, so on its own it names no
    calendar field at all; it is the shape that has to look to its partner.
    """
    return sub[0] if len(sub) == 1 and sub[0].is_number \
        and sub[0].value is not None else None


def _bare_numeral(text, sub, engine, anchor):
    """The single numeral of a slice that names no date of its own, else None.

    The lone-numeral shape ("del 5 al 12 de junio", where "5" is nothing but a
    digit) is the clean case, but a bare range day is routinely written with a
    determiner in front -- Spanish "entre el 3 y el 10 de julio", English
    "between the 3rd and the 10th of july".  That slice holds exactly one
    numeral and still names no calendar field on its own (``el 3`` does not
    resolve), so it too must borrow its partner's month.  The article is not
    lent -- only the numeral goes into :func:`_shared_context` -- so it never
    reaches the remainder, and a slice that *does* resolve by itself (a real
    date, a bare weekday) is left to its own reading.
    """
    # a written date or fraction ("05/01") names its own day, never a bare one
    nums = [t for t in sub if t.is_number and t.value is not None
            and not _NUMERIC_DATE.fullmatch(t.text)]
    if len(nums) != 1:
        return None
    if len(sub) == 1:
        return nums[0]
    # a slice holding one day-label word ("dia", "día"), the day number and
    # nothing else but articles ("o dia 2", "el día 3") is a bare day, even
    # though it resolves on its own to a day of the ANCHOR month -- "do dia 2
    # ao dia 5 de setembro" would otherwise bind the left endpoint to the 2nd
    # of the anchor's month instead of September.  The label names no month of
    # its own (see ``marker_day_label.voc``), so the slice looks to its
    # partner exactly as the label-less "5" in "del 5 al 12 de junio" does.
    # Checked *before* the duration-unit veto below: the label heads the
    # numeral ("dia 2"), the opposite word order from a duration ("2 dias"),
    # so the two shapes never collide.
    labels = set(engine.spec.connectors.get("day_label", ()))
    glue = labels | set(engine.spec.connectors.get("article", ()))
    if labels and any(t.text in labels for t in sub) \
            and all(t is nums[0] or t.text in glue for t in sub):
        return nums[0]
    # a slice carrying a unit is a duration, not a bare day -- "za 3 dnya do 5
    # aprelya" ("3 days before April 5") is an anchored offset whose "za 3 dnya"
    # names three days, not the 3rd.  Such a slice must keep its own reading, so
    # it is never lent its partner's month.
    units = set(engine.spec.units) | set(engine.spec.singular_units)
    if any(t.text in units for t in sub):
        return None
    if _resolve_endpoint(text, sub, engine, anchor) is None:
        return nums[0]
    return None


def _shared_context(bare, donor):
    """``donor``'s slice with its numeral swapped for the ``bare`` endpoint's.

    Naming the month once for a pair of days is the *default* written form of
    a date range in the Romance languages -- "del 5 al 12 de junio" (RAE,
    Ortografia de la lengua espanola 5.2.5.1), "du 5 au 12 juin", "dal 5 al 12
    giugno" -- and English writes it too ("June 5 to 12").  The endpoint left
    holding only a bare day cannot be read on its own, so the pair used to
    lose it: the range collapsed onto the dated endpoint and returned a
    one-day span, or ran from the dated endpoint to the anchor instant.

    The repair is to read the bare endpoint through its partner's own words.
    The donor slice is rebuilt with its numeral replaced by the bare one, so
    "12 de junio" lends "5" everything except the day and "June 5" lends "12"
    the month that precedes it.  Word order and the language's own glue ("de",
    "di") come along unexamined, which is why this one rule serves every
    locale instead of forty spellings of the same special case.

    It fires only when the donor holds exactly one *day* numeral beside at
    least one other word.  One day numeral means there is no question which
    field the bare endpoint stands in for, and the other word is the context
    there would otherwise be nothing to borrow -- so two bare numerals ("from
    9 to 5") lend each other nothing and keep their existing clock reading.  A
    trailing year the donor carries ("12 June 2020") is *not* the field being
    swapped: it too belongs to both days, so it stays in place and is borrowed
    along with the month, lending the month AND year to the bare endpoint in
    one step (the day-range analogue of #323's month-range year-lending).  The
    lent tokens are synthesised without a character extent, because they belong
    to the *other* endpoint's stretch of the utterance and must never be billed
    to this one's remainder.
    """
    days = [i for i, t in enumerate(donor)
            if t.is_number and t.value is not None and t.value < 100]
    if len(days) != 1 or len(donor) < 2:
        return None
    # a word donor token (the month, its "de"/"of" glue) is re-synthesised from
    # its text so it re-folds cleanly; a *number* donor token -- the trailing
    # year kept in place -- is carried by :func:`replace` so its folded numeric
    # value survives (a fresh text-only Token would strip the year to nothing
    # and leave the borrower yearless).  Both lose their character extent: they
    # belong to the other endpoint and must never reach this one's remainder.
    return tuple(bare if i == days[0]
                 else replace(t, index=-1 - i, char_start=None, char_end=None)
                 if t.is_number
                 else Token(text=t.text, raw=t.raw, index=-1 - i)
                 for i, t in enumerate(donor))


def _endpoint_year(sub):
    """The slice's single year-magnitude numeral, else None.

    A number of at least three digits is the year token an endpoint carries
    (the same test :func:`_range_endpoint` uses for ``pinned``); a slice with
    exactly one names its own year and a slice with none looks to its partner
    for one.  Two such numbers (a numeric range "from 100 to 500") name no
    single year, so nothing is lent.
    """
    yrs = [t for t in sub
           if t.is_number and t.value is not None and t.value >= 100]
    return yrs[0] if len(yrs) == 1 else None


def _lend_year(bare, donor):
    """``bare``'s slice with the ``donor``'s trailing year appended.

    A range that names the year once for a pair of months -- "from January to
    March 2020", "de enero a marzo de 2020" -- is the ordinary written form,
    exactly as #236's shared month is ("del 5 al 12 de junio").  The endpoint
    left without a year would otherwise resolve in the anchor (or prefer-future)
    year, stranding the pair in two different years; the repair lends the
    donor's single year to the yearless endpoint so both read in it.  The lent
    token is synthesised without a character extent -- it belongs to the *other*
    endpoint's stretch of the utterance and must never reach this one's
    remainder -- and is appended after the yearless slice so the language's own
    "MONTH YEAR" order (and its "de"/"of" glue in the donor) reads it.  It fires
    only when the donor holds exactly one year and the borrower none, so a range
    whose endpoints each carry their own year ("from December 2019 to March
    2020") is left per-endpoint.
    """
    year = _endpoint_year(donor)
    if year is None:
        return None
    # keep the year's numeric value (so the "MONTH YEAR" order reads it) but
    # strip its character extent -- the token belongs to the other endpoint.
    lent = replace(year, index=-1 - len(bare), char_start=None, char_end=None)
    return tuple(bare) + (lent,)


def _labelled_day_keeps_own(sub, donor, donor_read, spec):
    """True when a day-labelled slice must not borrow from its partner.

    "dia 10" names a day of a month, never an hour or a count of days, so a
    partner that is a clock ("às 18h") or counts a unit ("daqui a 5 dias")
    has nothing to lend it.  ``donor_read`` is the partner's own reading.
    """
    labels = spec.connectors.get("day_label", ())
    if not any(t.text in labels for t in sub):
        return False
    units = set(spec.units) | set(spec.singular_units)
    counts_unit = any(t.is_number and t.value is not None and t.value < 100
                      and nxt.text in units
                      for t, nxt in zip(donor, donor[1:]))
    return counts_unit or (donor_read is not None and donor_read[2] == "clock")


def _trailing_week_scope(sub, spec):
    """The words after ``sub``'s last weekday when they name a week ("next
    week", "da próxima semana"), else an empty tuple."""
    day = None
    for i, t in enumerate(sub):
        if t.text in spec.weekdays or (
                i and f"{sub[i - 1].text} {t.text}" in spec.weekdays):
            day = i
    if day is None:
        return ()
    scope = tuple(sub[day + 1:])
    if any(spec.units.get(t.text) == "week" for t in scope):
        return scope
    return ()


def _compose_range(left_tok, right_tok, endpoint, borrowed, spec,
                   bare_of=_lone_numeral, monthly=None, previous=None,
                   daily=None, since=False, following=None, holding=None):
    """Resolve two endpoint sub-slices into ``(span, remainder, extent, left,
    right)``, or ``None``; ``left`` and ``right`` are its two
    :class:`RangeBound` readings.

    A leading ``from``/``between`` and the connector are outside both slices, so
    they are dropped; each endpoint contributes its own leftover text.
    ``endpoint(sub)`` returns ``(span, remainder, kind, pinned, extent,
    pieces)`` or ``None``.

    The span runs from the left endpoint's start to the right endpoint's end.
    When the right end lands at or before the start the endpoints sit in
    different cycles; this is reconciled by rolling **only** cyclic endpoints
    (a clock by its day, a bare weekday by its week) and, for a bare (unpinned)
    date whose prefer_future flung it a year ahead of a straddled anchor, by
    pulling the left endpoint back one year.  A pinned or dated endpoint is
    never rolled -- so a genuinely reversed range ("june 12 2020 to june 5
    2020") yields ``None`` rather than a fabricated span.

    ``previous(sub, start, bound)`` gives the latest reading at or before
    ``bound`` of an endpoint read at ``start``, in the shape of
    ``endpoint(sub)``, or ``None`` (see :func:`_latest_reading`); the year pull
    uses it.  ``daily(sub)`` is true for an endpoint that recurs each day.

    ``since`` marks a left month that follows a "since" marker.  That month
    has begun, so when the right end, a weekday or a clock, comes before the
    month's next occurrence, the month takes its previous occurrence instead
    of rolling the end after it: "since january ... until friday" said in
    June runs from this January to this Friday."""
    left = endpoint(left_tok)
    right = endpoint(right_tok)
    # one endpoint written as a bare number against a partner that names a
    # month is that month's day, and nothing else -- there is no second
    # reading of "del 5 al 12 de junio" in which the 5 is not the fifth of
    # June.  So the borrowed reading is preferred over whatever the lone
    # numeral resolved to by itself (a day of the *current* month, an hour),
    # which is where the endpoint was previously being thrown away.  See
    # :func:`_shared_context` for the conditions that keep it narrow.
    bare_left, bare_right = bare_of(left_tok), bare_of(right_tok)
    shared_left = shared_right = False
    if bare_left is not None and bare_right is None \
            and not _labelled_day_keeps_own(left_tok, right_tok, right, spec):
        shared = _shared_context(bare_left, right_tok)
        if shared is not None:
            left = borrowed(shared, left_tok) or left
            shared_left = True
    elif bare_right is not None and bare_left is None \
            and not _labelled_day_keeps_own(right_tok, left_tok, left, spec):
        shared = _shared_context(bare_right, left_tok)
        if shared is not None:
            right = borrowed(shared, right_tok) or right
            shared_right = True
    # a single trailing year is lent to the endpoint that lacks one, so "from
    # January to March 2020" reads both months in 2020 (see :func:`_lend_year`);
    # a range whose endpoints each name their own year is left per-endpoint.  It
    # is lent only to an endpoint that *already* names a dated span of its own
    # (a month/date placed in the anchor year), never to one that fails to
    # resolve -- lending a year to a non-date word ("... to Cairo") would let
    # the lone year resolve as a whole-year reference and fabricate a range.
    # a bare endpoint that borrowed its partner's month through
    # :func:`_shared_context` already carried that partner's trailing year
    # along with the month (the shared "12 June 2020" lends both to the "5"),
    # so it must not be year-lent a second time from its own bare numeral --
    # that would rebuild "5 2020" and clobber the shared reading.
    left_year, right_year = _endpoint_year(left_tok), _endpoint_year(right_tok)
    left_lent = right_lent = False
    if right_year is not None and left_year is None \
            and left is not None and left[2] == "dated" and not shared_left:
        lent = _lend_year(left_tok, right_tok)
        if lent is not None:
            new_left = borrowed(lent)
            if new_left is not None:
                left, left_lent = new_left, True
    elif left_year is not None and right_year is None \
            and right is not None and right[2] == "dated" and not shared_right:
        lent = _lend_year(right_tok, left_tok)
        if lent is not None:
            new_right = borrowed(lent)
            if new_right is not None:
                right, right_lent = new_right, True
    # a bare left weekday borrows the week scope that trails the right
    # weekday, so "from wednesday to thursday next week" reads both days in
    # next week; a left end with a scope of its own keeps it
    if left is not None and left[2] == "weekday" and right is not None:
        scope = _trailing_week_scope(right_tok, spec)
        if scope and not any(spec.units.get(t.text) == "week"
                             for t in left_tok):
            lent = tuple(replace(t, index=-1 - len(left_tok) - n,
                                 char_start=None, char_end=None)
                         for n, t in enumerate(scope))
            scoped = borrowed(tuple(left_tok) + lent)
            if scoped is not None:
                left = scoped[:4] + left[4:]
    # a bare left endpoint ("3" in "between 3 and 5 pm") borrows the right
    # endpoint's trailing meridiem so both read on the same clock
    if left is None and right is not None and left_tok:
        merid = _trailing_meridiem(right_tok, spec)
        if merid is not None:
            lent = replace(merid, index=-1 - len(left_tok),
                           char_start=None, char_end=None)
            left = endpoint(tuple(left_tok) + (lent,))
            # a reading of the lent word alone, none of the left slice, is
            # no left endpoint ("supposed to arrive in a day, ... tonight")
            if left is not None and left[4] is None:
                left = None
    if left is None or right is None:
        return None
    left_bound = RangeBound(left[0], left[1], left[5])
    # one interval is read on one clock: a zone named on a single endpoint
    # governs both, so the two ends stay comparable (see _align_awareness).
    left_span, right_span = _align_awareness(left[0], right[0])
    # A date on the RIGHT endpoint ("9am to 5pm ON MONDAY") scopes the whole
    # pair -- the mirror of "MONDAY 9am to 5pm" (date on the left, already
    # handled by the roll-into-the-left's-cycle below).  A "5pm on monday"
    # endpoint resolves to a sub-day span, so it is classified "clock" and its
    # Monday would otherwise be ignored while the bare LEFT clock ("9am") landed
    # on the anchor's own day, fabricating a multi-day span.  When the right
    # carries a weekday/month and the left is a bare dateless clock, place the
    # left clock on the right's day.
    right_dated = any(t.text in spec.weekdays for t in right_tok) \
        or any(t.text in spec.months for t in right_tok)
    left_bare_clock = left[2] == "clock" \
        and not any(t.text in spec.weekdays for t in left_tok) \
        and not any(t.text in spec.months for t in left_tok) \
        and not any(_NUMERIC_DATE.fullmatch(t.text) for t in left_tok)
    if right_dated and left_bare_clock:
        rs, ls = right_span.start, left_span.start
        start = AstroDate(rs.year, rs.month, rs.day, ls.hour, ls.minute,
                          ls.second, ls.microsecond, ls.tzinfo)
    else:
        start = left_span.start
    # roll a cyclic right endpoint forward into the same cycle as the start; a
    # dated endpoint already carries its year, so it is left untouched.  The
    # roll is arithmetic (see _roll_after): the cycle count is chosen by the
    # utterance's year, so stepping it made a far-future range a hang.
    # A weekday that recurs each month ("the third tuesday of the month") is
    # not rolled by weeks: a week roll lands on a day that is no such weekday
    # of any month.
    end = right_span.end
    if since and right[2] in ("clock", "weekday") and not left[3] \
            and previous is not None and right_span.end <= start:
        earlier = previous(left_tok, start, right_span.start)
        if earlier is not None and earlier[0].start < right_span.end:
            start = earlier[0].start
            left = (earlier[0], earlier[1]) + left[2:]
    if right[2] == "clock":
        end = _roll_after(right_span, start, timedelta(days=1)).end
    elif right[2] == "weekday" and (monthly is None
                                    or monthly(right_tok) is None):
        end = _roll_after(right_span, start, timedelta(days=7)).end
    # A left endpoint that recurs each month ("from the first day of the
    # month to today", "do dia 3 até hoje") rolled past the right one: it
    # names the latest such day at or before the right endpoint, a month or
    # more back, never a year back.  ``monthly(sub)`` gives a function from
    # that bound to the start, or ``None`` for an endpoint that does not recur
    # monthly.  A monthly endpoint with no such start (its weekday disagrees
    # with its day) names no range.
    if end <= start and not left[3] and monthly is not None:
        back = monthly(left_tok)
        if back is not None:
            pulled = back(right_span.start)
            if pulled is None:
                return None
            start, end = pulled[0].start, right_span.end
            left = (pulled[0], pulled[1]) + left[2:]
    # A right end that recurs each month and still lies less than half a year
    # before the start names no month that holds both ends: the year pull
    # below would make a range of more than half a year, not the nearest
    # cycle.  A left date read a year ahead ("from september 28 to the 3rd of
    # the month" said on 1 October) lies more than half a year after the right
    # end, and the year pull brings it back.
    if (end <= start and monthly is not None
            and monthly(right_tok) is not None
            and start - right_span.start < timedelta(days=183)):
        return None
    # prefer-future asymmetry: a straddling range resolves its left endpoint a
    # whole year ahead (prefer_future) while the right stays put, inverting the
    # span.  Pull an unpinned left back one year so both read in the nearest
    # cycle ("july 20 to july 25" on july 22 stays this year).  A pinned left
    # (explicit year) is fixed and must not be pulled, and so is a definite
    # left ("tomorrow", "next week"), which names one day counted from now.
    # A clock that names no day recurs daily, so it is rolled back by days to
    # the latest reading that starts before the right end ("from 9am to now",
    # "from midnight to today"), as a right clock is rolled forward above.  A
    # clock on a weekday, a holiday or a date keeps the year pull below, which
    # would read yesterday's 9am for a daily clock on 31 December.
    # A right end farther back than a timedelta holds (deep time) is out of
    # reach of a day roll and keeps the reversed-range reading below.
    daily_clock = (end <= start and left[2] == "clock"
                   and isinstance(start - end, timedelta)
                   and not right_dated and daily is not None
                   and not _definite_endpoint(left_tok, spec)
                   and daily(left_tok))
    if daily_clock:
        day = timedelta(days=1)
        start -= ((start - end) // day + 1) * day
    if end <= start and not left[3] and not daily_clock \
            and not _definite_endpoint(left_tok, spec) \
            and start.year != right_span.start.year:
        # The straddle repair only applies when the two endpoints landed in
        # DIFFERENT cycles: prefer_future flung the left a year ahead of a right
        # that stayed near the anchor ("july 20 to july 25" on july 22 -> left
        # 2018, right 2017), so pulling the left back unifies them in the near
        # cycle.  When BOTH endpoints were flung to the SAME future year and the
        # range is still reversed there ("june 12 to june 5" -- both 2018, 12 >
        # 5), it is a genuine reversal, not a straddle; pulling only the left
        # back a year would fabricate a bogus ~year-wide span, so leave it to
        # fail below (None -> the single-span fallback reads the left date).
        # A holiday computed per year (Easter, Carnival, Chinese New Year)
        # falls on another day each year, so the left is read again for its
        # latest date at or before the right; the calendar-year step keeps the
        # month and day.
        pulled = _minus_one_year(start)
        earlier = (None if previous is None
                   else previous(left_tok, start, right_span.start))
        if earlier is not None:
            pulled = earlier[0].start
        if pulled is not None and pulled < right_span.end:
            start, end = pulled, right_span.end
    # a right end with no year of its own is its first occurrence on or after
    # the start: a left end that kept the anchor's year must not be paired with
    # a right end that rolled to the next year
    def nearer_end(start, end):
        if (following is None or right[2] != "dated" or right[3]
                or shared_right or right_lent
                or (monthly is not None and monthly(right_tok) is not None)):
            return end
        again = following(right_tok, start)
        if again is not None and again[2] == "dated":
            same_date = (again[0].start.month, again[0].start.day) \
                == (right_span.start.month, right_span.start.day)
            nearer = _align_awareness(left[0], again[0])[1].end
            if same_date and start < nearer < end:
                return nearer
        return end

    # both ends flung to the same year, with the start past the end ("from 1
    # december to 10 january" said on 20 december): the range is read from the
    # start's previous occurrence when that range holds the anchor
    if (end <= start and holding is not None and not left[3] and not right[3]
            and left[2] == "dated" and right[2] == "dated"
            and not shared_left and not left_lent and not right_lent
            and not _definite_endpoint(left_tok, spec)):
        earlier_start = holding(left_tok, start, end, nearer_end)
        if earlier_start is not None:
            start = earlier_start
    # a year lent across the range (one endpoint named the pair's single year)
    # reads the borrowed month in the donor's own year, which reverses the span
    # when the two months sit on opposite sides of the calendar -- "from
    # december 2020 to march" reads march in 2020, before december.  Roll the
    # LENT endpoint into the adjacent year so the pair reads forward: the right
    # borrower one year on ("to march 2021"), the left borrower one year back
    # ("from december 2020 ...").  The donor keeps its explicit year, and a
    # non-reversing lend (january 2020 to march) never reaches here.
    if end <= start and right_lent:
        rolled = _plus_one_year(end)
        if rolled is not None and rolled > start:
            end = rolled
    elif end <= start and left_lent:
        pulled = _minus_one_year(start)
        if pulled is not None and pulled < end:
            start = pulled
    if end <= start and "deep_time" in (left[2], right[2]):
        # a reversed range that involves a DEEP-TIME endpoint ("from the
        # neolithic to the oligocene") is not a civil ordering error -- deep
        # time is acyclic, with no year-wraparound -- so it names the interval
        # spanning both endpoints, exactly as the forward "from the oligocene to
        # the neolithic" already does.  Swap to [older start, younger end].  A
        # civil reversed range ("june 12 to june 5") has no deep-time endpoint
        # and is left to fail below.
        start, end = right_span.start, left_span.end
    if end > start:
        end = nearer_end(start, end)
    if end <= start:
        return None
    remainder = " ".join(p for p in (left[1], right[1]) if p).strip()
    return (DateSpan(start, end), remainder, join_extents(left[4], right[4]),
            left_bound, RangeBound(right[0], right[1], right[5]))


def _minus_one_year(astro):
    """The same day one calendar year earlier, or ``None`` when that day does
    not exist (Feb 29) or falls out of the representable range."""
    try:
        return astro.replace(year=astro.year - 1)
    except (ValueError, OverflowError):
        return None


def _latest_reading(resolve, anchor, start, bound):
    """The latest reading at or before ``bound`` of a yearly endpoint whose
    reading ``start`` lies after it, or ``None``.

    ``resolve(at)`` reads the endpoint with the anchor ``at``.  It is read
    from 1 January of the year before ``start``, then again from the end of
    each reading while the next one starts at or before ``bound``: the first
    reading can be a span that holds that 1 January (a winter, a Ramadan), or
    the first of two in one year.  So a holiday computed per year (Easter,
    Carnival, Chinese New Year) falls on its own day; a calendar-year step of
    ``start`` keeps the month and day, which only a fixed date shares.
    """
    def at(day):
        if not MINYEAR <= day.year <= MAXYEAR:
            return None
        return anchor.replace(year=day.year, month=day.month, day=day.day,
                              hour=day.hour, minute=day.minute,
                              second=day.second, microsecond=day.microsecond)

    first = at(AstroDate(start.year - 1, 1, 1))
    found = None if first is None else resolve(first)
    while found is not None:
        later = at(found[0].end)
        nxt = None if later is None else resolve(later)
        if nxt is None or nxt[0].start > bound \
                or nxt[0].start <= found[0].start:
            break
        found = nxt
    return found


def _plus_one_year(astro):
    """The same day one calendar year later, or ``None`` when that day does not
    exist (Feb 29) or falls out of the representable range."""
    try:
        return astro.replace(year=astro.year + 1)
    except (ValueError, OverflowError):
        return None


def _resolve_endpoint(text, sub, engine, anchor, scale_mode="short"):
    """Resolve a range endpoint from a slice of the *pre-fold* token stream.

    The slice is folded on its own (its numbers fold in isolation, so a range's
    two numeric endpoints never merge) and matched exactly as a whole utterance
    is -- no substring is ever re-tokenized.  Returns ``(span, remainder)`` where
    ``remainder`` is this endpoint's own leftover text (sliced from ``text`` by
    the unconsumed tokens' recorded extents), or ``None``.  A third element
    holds the character extent of the consumed tokens, and a fourth the
    offsets of each of them.
    """
    if not sub:
        return None
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor, text=text,
                         scale_mode=scale_mode, endpoint=True)
    if core is None:
        return None
    span, consumed = core
    consumed = _fold_day_label(folded, consumed, engine.spec)
    consumed = _fold_date_article(folded, consumed, engine.spec, span)
    remainder = render_remainder(text, [t for t in folded
                                        if t.index not in consumed])
    return (span, remainder, consumed_extent(folded, consumed),
            consumed_pieces(folded, consumed))


def _fold_day_label(folded, consumed, spec):
    """``consumed`` widened to swallow a leading day-of-month label noun
    ("dia" -- Portuguese "dia 3 de março") that directly abuts a bound date.

    Wired into BOTH the range-endpoint resolver (:func:`_resolve_endpoint`,
    for "do dia 3 ... até ao dia 5 ...") and the single-span resolver
    (:func:`_point_result`, for a bare "dia 3 de março" or one
    embedded in a sentence, "a reunião é dia 3 de março") -- the leak is the
    same defect signature (a stranded temporal function word beside a
    correctly-bound date) whether or not the date sits inside a range, so the
    fold applies wherever a date binds.

    A locale opts in via ``marker_day_label.voc`` (-> ``spec.connectors
    ["day_label"]``); the set is empty by default so no other language's bare
    noun is ever mistaken for range-marker glue.  Only a label word
    IMMEDIATELY followed (no gap) by an already-consumed token is folded in --
    an unconsumed "dia" elsewhere (the date failed to bind, a content word
    sits between "dia" and the date -- "o dia estava bonito ontem" -- or it
    heads unrelated text) is left in the remainder untouched, exactly as the
    "bis zum"/"até ao" compound markers are only swallowed when the date they
    frame actually resolved.
    """
    labels = set(spec.connectors.get("day_label", ()))
    if not labels:
        return consumed
    widened = set(consumed)
    for i, t in enumerate(folded):
        if t.index in consumed or t.text not in labels:
            continue
        nxt = folded[i + 1] if i + 1 < len(folded) else None
        if nxt is not None and nxt.index in consumed:
            widened.add(t.index)
    return widened


def _fold_day_early(tokens, span, consumed, spec):
    """``(span, consumed)`` narrowed to the morning when an "early" word
    directly follows a bound whole day ("mañá cedo", "mañana ceo").

    In Galician and Asturian the word names the first hours of the day it
    follows, so a whole-day span narrows to that day's morning band and the
    word is consumed.  A span that is already the morning band ("mañá pola
    mañá cedo") keeps its value and takes the word.  Any other span, or an
    "early" word with no bound day before it ("chegou cedo"), is left as it
    is.  A locale opts in with ``marker_day_early.voc``.
    """
    early = spec.connectors.get("day_early", frozenset())
    if not early or not consumed:
        return span, consumed
    last = max(i for i, t in enumerate(tokens) if t.index in consumed)
    if last + 1 >= len(tokens):
        return span, consumed
    word = tokens[last + 1]
    if word.index in consumed or word.text not in early:
        return span, consumed
    start = span.start
    if start is None or span.end is None:
        return span, consumed
    day = AstroDate(start.year, start.month, start.day)
    morning = _daypart_band(day, "morning")
    whole_day = (span.start == day
                 and span.end == AstroDate.from_datetime(
                     datetime(day.year, day.month, day.day)
                     + timedelta(days=1)))
    is_morning = (span.start == morning.start and span.end == morning.end)
    if not (whole_day or is_morning):
        return span, consumed
    return (morning if whole_day else span), consumed | {word.index}


def _fold_date_article(folded, consumed, spec, span):
    """``consumed`` widened to swallow the article that opens a bound date.

    In Portuguese, Galician and French the definite article in front of a
    weekday or a day of the month belongs to the date ("no sábado", "o luns",
    "le mardi"), so it must not strand.  The habitual forms ("ao sábado", "os
    luns") read as the next such day and take their article too.

    A locale opts in via ``marker_date_article.voc``; only a surface that
    directly abuts an already-consumed token is folded, so an article heading
    any other noun ("o bebé") stays in the remainder.  Runs after
    :func:`_fold_day_label`, so the article in front of a label ("no dia 25")
    folds too.

    ``marker_date_lead.voc`` lists the other words that open a date or a
    clock and belong to it, the preposition of English "at 5" or "on
    monday", and folds the same way.  ``marker_clock_lead.voc`` lists the
    words that open a clock time only, Dutch "om 9:00" or Norwegian "klokka
    15:30": they fold only when ``span`` is a clock time (one minute wide or
    less) and the next token is a number, a clock time, a clock fraction
    ("om half negen") or a clock landmark ("um Mitternacht").  So "um
    Montag", "klokka i morgen" and the year of "um 1900" keep the word.

    No word folds in front of another word of these lists: in "switch it on
    at 7" or "ruf mich an um 7" the clock word belongs to the date and the
    particle before it belongs to the verb.  No word folds in front of a
    named day or a daypart fused with today ("turn the lights on tomorrow",
    "what's on tonight"): such a day takes no preposition, so the word in
    front of it belongs to the verb.  ``marker_date_lead_no_deixis.voc``
    lists the lead words that also do not open a this, next or last phrase
    of a daypart, a period or a weekday ("turn it on this evening", "what is
    on this weekend", "turn it on next friday").  A word in
    ``marker_date_lead_dative.voc`` makes the this-phrase take the lead word
    again: German "an" governs the dative in a time phrase, so "an diesem
    Freitag" folds while the bare "nächsten Freitag" in "ruf mich an
    nächsten Freitag" leaves "an" to the verb.  The determiner folds with
    its lead word before a calendar date too ("an diesem 31. Januar").  In a
    locale with such determiners, a lead word of
    ``marker_date_lead_no_deixis.voc`` opens a bare weekday, daypart or
    period only through one: the time phrase is "am Montag" or "an diesem
    Montag", so the "an" of "ruf mich an Montag" and "denk an Montag"
    belongs to the verb.
    """
    articles = (set(spec.connectors.get("date_article", ()))
                | set(spec.connectors.get("date_lead", ())))
    clock_leads = set(spec.connectors.get("clock_lead", ()))
    leads = articles | clock_leads
    if not leads:
        return consumed
    deictic = set(spec.named_days) | spec.daypart_today_words
    no_deixis = set(spec.connectors.get("date_lead_no_deixis", ()))
    dative = set(spec.connectors.get("date_lead_dative", ()))
    periods = (set(spec.dayparts) | set(spec.units) | spec.weekend_words
               | set(spec.weekdays))
    clock_words = set(spec.clock_fractions) | set(spec.clock_landmarks)
    start, end = span.start_datetime, span.end_datetime
    is_clock = (start is not None and end is not None
                and end - start <= timedelta(minutes=1))
    widened = set(consumed)
    for i, t in enumerate(folded[1:-1], start=1):
        if (t.text in dative and t.index not in widened
                and folded[i + 1].index in widened
                and folded[i + 1].text not in deictic
                and folded[i - 1].text in articles):
            widened.add(t.index)
    for i, t in enumerate(folded[:-1]):
        nxt = folded[i + 1]
        if (t.index in widened or nxt.index not in widened
                or nxt.text in leads):
            continue
        deictic_phrase = (t.text in no_deixis and nxt.text in spec.rel_markers
                          and nxt.text not in dative
                          and i + 2 < len(folded)
                          and folded[i + 2].text in periods)
        bare_period = dative and t.text in no_deixis and nxt.text in periods
        opens_day = (t.text in articles and nxt.text not in deictic
                     and not deictic_phrase and not bare_period)
        opens_clock = is_clock and t.text in clock_leads and (
            nxt.is_number or nxt.text in clock_words
            or any(c.isdigit() for c in nxt.text))
        if opens_day or opens_clock:
            widened.add(t.index)
    return widened


def _definite_endpoint(sub, spec):
    """Whether the endpoint tokens ``sub`` name ONE fixed point in time.

    A now-relative day word ("tomorrow"), a direction/rel-qualified reference
    ("next month", "this friday") or an explicit year ("2019").  Everything else
    -- a bare "july 6", a holiday, a quarter, a clock time -- is an
    underspecified recurring reference that only lands on a point once a cycle
    is chosen for it.  A marker may span words: "the following", "que viene",
    "from now".

    The ordinal "last" of a part of a month ("the last day of february",
    "el último lunes de enero") is no marker: a month named later in the
    endpoint, but not right after the word, takes the word as the ordinal
    of its part, and the part follows its month's year (ruling 1).  "last
    january" keeps the marker reading.
    """
    # fr "vendredi en huit" names one day after the anchor
    if any(week_idiom_state(tuple(sub), i, spec) in ("ok", "open")
           for i in range(len(sub))):
        return True
    words = [t.text for t in sub]
    ordlast = spec.connectors.get("ordlast", ())

    def ordinal_last(i):
        return (words[i] in ordlast and i + 1 < len(words)
                and words[i + 1] not in spec.months
                and any(w in spec.months for w in words[i + 2:]))

    words = ["" if ordinal_last(i) else w for i, w in enumerate(words)]
    phrases = {" ".join(words[i:j]) for i in range(len(words))
               for j in range(i + 1, min(i + 3, len(words)) + 1)}
    return (any(p in spec.named_days or p in spec.rel_markers
                or p in spec.directions for p in phrases)
            or any(t.is_number and t.value is not None and t.value >= 100
                   for t in sub))


def _monthly_endpoint(text, sub, engine):
    """The match in ``sub`` that names a day recurring each month, with the
    weekdays said beside it, or ``None``.

    Such a day is a numbered day ("o dia 3", "the 3rd of the month") or an nth
    day, week or weekday "of the month" ("the first tuesday of the month"),
    with no month and no this/next/last marker named.
    """
    spec = engine.spec
    folded = fold_tokens(tuple(sub), spec, text)
    veto = lambda m: _candidate_veto(folded, m, spec, True)   # noqa: E731
    flag = _reason_flag(folded, spec)
    for match in engine.matcher.match(folded, veto, flag):
        if "REL_MARKER" in match.slots or "MONTH" in match.slots:
            continue
        scope = match.slots.get("SCOPE_UNIT")
        if match.construction == "month_day_ref" or (
                match.construction == "scoped_ordinal" and scope is not None
                and spec.units.get(scope.text) == "month"):
            lo, hi = match.span
            weekdays = {spec.weekdays[t.text]
                        for i, t in enumerate(folded)
                        if not lo <= i < hi and t.text in spec.weekdays}
            return match, weekdays
    return None


def _monthly_start(text, sub, engine, anchor, bound, found):
    """``(span, remainder)`` of the latest reading at or before ``bound`` of an
    endpoint that names a day recurring each month (``found`` from
    :func:`_monthly_endpoint`), or ``None``.

    The endpoint is resolved again with the anchor on the first of each month,
    from ``bound``'s month back over one year.  So an nth weekday is counted in
    its own month, a clock stays with its day, and a month that lacks the day
    is skipped.  A weekday said beside a numbered day ("desde terça dia 20")
    must fall on that day, or the endpoint names no date.
    """
    weekdays = found[1]
    first = anchor.replace(year=bound.year, month=bound.month, day=1, hour=0,
                           minute=0, second=0, microsecond=0)
    for _ in range(13):
        ep = _resolve_endpoint(text, sub, engine, first)
        if ep is not None:
            start = ep[0].start
            if start <= bound:
                if weekdays and start.weekday() not in weekdays:
                    return None
                return ep
        first = (first.replace(month=first.month - 1) if first.month > 1
                 else first.replace(year=first.year - 1, month=12))
    return None


def _since_start(ep, sub, engine, anchor, now, text):
    """``(start, remainder, extent, pieces)`` of a "since <endpoint>" span, or
    ``None``.

    "since X" is PAST-anchored: it names the most recent occurrence of X
    at-or-before now.  A bare weekday recurs WEEKLY, so resolve it backward
    directly (0..6 days back).  A DEFINITE endpoint -- a qualified weekday
    ("this/next friday"), a now-relative day word ("tomorrow", "today"), or an
    explicit year ("2019") -- names one fixed point: in the past it opens the
    span directly, in the FUTURE it is contradictory and returns ``None``
    (never pulled back into a point the user never named).  Only an
    underspecified endpoint whose prefer_future guessed the wrong cycle forward
    (bare "july 6", "christmas", "q3", a bare clock time) is rolled back by its
    OWN cycle -- a year for a date/quarter, a DAY for a time-of-day -- until it
    lands at-or-before now.  A day that recurs each month ("since the 3rd of
    the month", "desde o dia 3", "since the first tuesday of the month") steps
    back a month at a time (see :func:`_monthly_start`), never by a week or a
    year.
    """
    spec = engine.spec
    wk = _bare_weekday_endpoint(sub, engine, anchor, backward=True)
    if wk is not None:
        return wk[0].start, wk[1], wk[2], wk[3]
    search = _yearly_search(text, sub, engine, ep)
    if search is not None:
        years, accept = search
        found = _search_back(text, sub, engine, anchor, now, years, accept)
        return (None if found is None
                else (found[0].start, found[1], found[2], found[3]))
    if ep is None:
        return None
    start = ep[0].start
    now = _in_zone_of(now, start)
    if start > now:
        monthly = _monthly_endpoint(text, sub, engine)
        if monthly is not None:
            found = _monthly_start(text, sub, engine, anchor, now, monthly)
            return (None if found is None
                    else (found[0].start, found[1], found[2], found[3]))
    if _definite_endpoint(sub, spec):
        # A DEFINITE endpoint: a now-relative day ("tomorrow"), a
        # direction/rel-qualified reference ("next month", "this friday") or an
        # explicit year ("2019").  A QUALIFIED weekday lands here too, via its
        # own direction/rel token.  None of these is an underspecified reference
        # prefer_future flung forward, so never roll it: in the past it opens
        # the span, in the future "since" it is contradictory and is refused.
        return (start, ep[1], ep[2], ep[3]) if start <= now else None
    if (any(t.text in spec.weekdays for t in sub)
            and not any(t.text in spec.months for t in sub)):
        # A weekday of a named month ("since the first monday of january")
        # recurs with its month, yearly, and is read back below.
        # An UNqualified weekday (the bare-weekday-alone case is handled by
        # _bare_weekday_endpoint above; this is a weekday carrying a clock, e.g.
        # "monday 3pm").  It recurs WEEKLY, so roll the whole endpoint --
        # weekday and time-of-day together -- back one week at a time until it
        # lands at-or-before now.  Rolling by a DAY (the clock branch below)
        # would strand it on the wrong weekday.
        while start > now:
            start = start + timedelta(days=-7)
        return start, ep[1], ep[2], ep[3]
    # An underspecified recurring reference.  Roll back by its OWN cycle: a bare
    # time-of-day (a sub-day-wide span with no calendar-date word) recurs DAILY,
    # so "since noon" at 9am is yesterday noon -- NOT a year ago; everything else
    # (a bare month/day, a holiday, a quarter) is a yearly anniversary.
    is_clock = (ep[0].end - ep[0].start < timedelta(days=1)
                and not any(t.text in spec.months for t in sub))
    # A holiday computed per year (Easter, Carnival, Chinese New Year) falls on
    # another day each year, so a yearly endpoint is read again for its latest
    # date at or before now.  The calendar-year step below remains for an
    # endpoint that does not read from the year before.
    if not is_clock and start > now:
        back = _latest_reading(
            lambda at: _resolve_endpoint(text, sub, engine, at),
            anchor, start, now)
        if back is not None:
            start = back[0].start
    while start > now:
        pulled = (start + timedelta(days=-1) if is_clock
                  else _minus_one_year(start))
        if pulled is None:
            break
        start = pulled
    return start, ep[1], ep[2], ep[3]


#: How far back "since" looks for a part of a named month: the anchor's year
#: and the year before (ruling 1).
_SINCE_PART_YEARS = 1
#: How far back "since" looks for a day of a month said with its weekday
#: ("since monday 3 march").  A day other than 29 February falls on each
#: weekday within 11 years in the Gregorian calendar (ruling 1).
_SINCE_WEEKDAY_YEARS = 11
#: 29 February comes round within 8 years (1896 to 1904 at most).
_SINCE_LEAP_DAY_YEARS = 8


def _yearly_search(text, sub, engine, ep):
    """``(years, accept)`` for a "since" endpoint that is read back by year,
    or ``None`` for one the other rules read.

    A part of a named month ("since the fifth friday of may", "since early
    october") is the latest one at or before now in the anchor's year or the
    year before.  A day of a month said with a weekday ("since monday 3
    march", "since tuesday 29 february") is the latest such day on that
    weekday within eleven years.  29 February alone is the latest one within
    eight years.  ``accept(start)`` keeps a reading."""
    spec = engine.spec
    if not any(t.text in spec.months for t in sub):
        return None
    days = {spec.weekdays[t.text] for t in sub if t.text in spec.weekdays}
    if _month_part_endpoint(text, sub, engine):
        return _SINCE_PART_YEARS, lambda start: True
    if ep is None or ep[0].end - ep[0].start > timedelta(days=1):
        return None
    if len(days) == 1:
        weekday = days.pop()
        return (_SINCE_WEEKDAY_YEARS,
                lambda start: start.weekday() == weekday)
    if (ep[0].start.month, ep[0].start.day) == (2, 29):
        return _SINCE_LEAP_DAY_YEARS, lambda start: True
    return None


def _month_part_endpoint(text, sub, engine):
    """Whether ``sub`` reads as a part of a named month with no year or
    marker of its own (ruling 1)."""
    spec = engine.spec
    folded = fold_tokens(tuple(sub), spec, text)
    veto = lambda m: _candidate_veto(folded, m, spec)   # noqa: E731
    flag = _reason_flag(folded, spec)
    return any(m.construction in _MONTH_PART_CONSTRUCTIONS
               and "MONTH" in m.slots
               and not {"YEAR", "GYEAR", "REL_MARKER", "ERA"} & set(m.slots)
               for m in engine.matcher.match(folded, veto, flag))


def _search_back(text, sub, engine, anchor, now, years, accept):
    """The latest reading at or before ``now`` of a yearly endpoint, from the
    readings made on 1 January of each year from the next one back to
    ``years`` before ``now``'s year, or ``None``.  A reading on 1 January may
    be a span that holds that day (the last week of December)."""
    best = None
    floor = now.year - years
    for year in range(now.year + 1, floor - 1, -1):
        if not MINYEAR <= year <= MAXYEAR:
            continue
        at = anchor.replace(year=year, month=1, day=1, hour=0, minute=0,
                            second=0, microsecond=0)
        got = _resolve_endpoint(text, sub, engine, at)
        if got is None:
            continue
        start = got[0].start
        when = _in_zone_of(now, start)
        if (start <= when and start.year >= floor and accept(start)
                and (best is None or start > best[0].start)):
            best = got
    return best


#: The constructions that read a bare month as its next occurrence.
_BARE_MONTH_DATES = frozenset({"calendar_date", "nongregorian_date"})


def _since_marker_before(lo, tokens, spec):
    """The index where a "since" marker that ends right before token ``lo``
    starts, or ``None``."""
    texts = [t.text for t in tokens]
    for words in _conn_surfaces(spec, "since", _RANGE_SINCE):
        if lo >= len(words) and texts[lo - len(words):lo] == words:
            return lo - len(words)
    return None


def _is_bare_month(match):
    return (match.construction in _BARE_MONTH_DATES
            and not set(match.slots) - {"MONTH", "CAL_MONTH"})


def _since_month(match, span, tokens, engine, anchor, scale_mode="short"):
    """The span of ``match``, read back to its latest occurrence at or before
    the anchor when it is a bare month next to a "since" marker.

    A bare month alone names its next occurrence.  After "since" it names the
    one that has begun: "since january" said in June is this January, as the
    leading "since" range reads it (:func:`_since_start`).  A postposition
    follows the month: hu "január óta", hi "जनवरी से".
    """
    if not _is_bare_month(match) or span.start <= anchor:
        return span
    hi = match.span[1]
    texts = [t.text for t in tokens]
    after = any(texts[hi:hi + len(words)] == words
                for words in _conn_surfaces(engine.spec, "since",
                                            _RANGE_SINCE))
    # before a later "until" the postposition opens a range: hi "मार्च से
    # जून तक" is "from March to June"
    until = _conn_surfaces(engine.spec, "until", _RANGE_UNTIL)
    if after and any(_match_conn_at(tokens, i, until)
                     for i in range(hi, len(tokens))):
        after = False
    # a month that "until" follows closes that range, and the marker before
    # it is the postposition of the start: the "से" before "मार्च" in hi
    # "जनवरी से मार्च तक"
    if not after and (_match_conn_at(tokens, hi, until)
                      or _since_marker_before(match.span[0], tokens,
                                              engine.spec) is None):
        return span

    def read(at):
        res = engine.resolver.resolve(match, at, scale_mode)
        return None if res is None else (res.value,)

    back = _latest_reading(read, anchor, span.start, anchor)
    return span if back is None else back[0]


def _reads_day_word(text, sub, engine, anchor, scale_mode="short"):
    """Whether the reading of ``sub`` consumes a day word ("today",
    "tomorrow"), not only holds one among its leftover words."""
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor, scale_mode=scale_mode)
    return core is not None and any(
        t.index in core[1] and t.text in engine.spec.named_days for t in folded)


def _extract_directional_range(text, tokens, engine, anchor, scale_mode="short"):
    """A range whose start marker is "since" and whose end marker is "until":
    "since monday until friday".

    Distinct from a plain closed "from A to B", where both endpoints roll
    FORWARD: here "since" past-anchors the START (its most recent past
    occurrence) while "until" future-anchors the END, so "since monday until
    friday" reads ``[last monday, next friday]`` rather than ``[next monday,
    next friday]``.  Fires only on a "since" marker with a following
    terminator, so bare "since X" (no terminator -> open since) and "from A to
    B" (no since) are both untouched.  The words before the marker stay in the
    remainder.
    """
    spec = engine.spec
    # opt-in per locale: only languages whose "since" is genuinely past-anchored
    # AND distinct from a forward "from" read "since A until B" directionally.
    # Languages that spell from/since with one forward word (Persian «از»,
    # Mirandese "zde", Romance "desde"/"de") keep the plain closed-range reading.
    if not spec.conventions.since_directional:
        return None
    n = len(tokens)
    if n < 3:
        return None
    now = AstroDate.from_datetime(anchor)
    since_surf = _conn_surfaces(spec, "since", _RANGE_SINCE)
    # the marker may follow other words ("I have lived here since january
    # until march"); they stay in the remainder
    lead = next((i for i in range(n) if _match_conn_at(tokens, i, since_surf)),
                None)
    if lead is None:
        return None
    k = lead + _match_conn_at(tokens, lead, since_surf)
    to_surf = _conn_surfaces(
        spec, "to", _RANGE_TO + tuple(spec.connectors.get("until", ())))
    split = _first_to_split(tokens, k, to_surf, text, spec)
    if split is None:
        return None
    p, m = split
    left_tok, right_tok = tokens[k:p], tokens[p + m:]
    if not left_tok or not right_tok:
        return None

    def endpoint(sub, at):
        # the "now" and "new year" special surfaces resolve only in
        # _range_endpoint (the closed/open-range paths); wire them here too so a
        # directional "since christmas until new year" / "... until now" keeps
        # its backward "since" reading and binds the trailing endpoint, instead
        # of failing to resolve the right side and silently downgrading to a
        # plain forward range with "since" dropped.  "now" is always the anchor
        # instant; "new year" is the first Jan 1 at or after `at`.
        if _is_now_slice(sub, engine.spec):
            return (_now_span(anchor), "", consumed_extent(sub),
                    consumed_pieces(sub))
        if _is_new_year_slice(sub, engine.spec):
            return (_new_year_span(at), "", consumed_extent(sub),
                    consumed_pieces(sub))
        return (_resolve_endpoint(text, sub, engine, at, scale_mode=scale_mode)
                or _bare_weekday_endpoint(sub, engine, at))

    left_ep = endpoint(left_tok, anchor)
    since = _since_start(left_ep, left_tok, engine, anchor, now, text)
    if since is None:
        return None
    start, left_rem, _, left_pieces = since
    # in mid-sentence "since" may be the conjunction of cause ("we stay home
    # since the office is closed from monday to friday"): it opens the range
    # only when its date reads every word up to the terminator
    if lead and left_rem:
        return None
    start_dt = start.datetime()
    if start_dt is None:
        return None
    # Resolve the "until" end relative to the past-anchored START, not to now:
    # the first occurrence of the right endpoint at-or-after start.  This is
    # what keeps "since june 5 until june 12" a recent-past week rather than
    # letting "until june 12" roll a year forward on its own, and it is correct
    # for every endpoint kind (a weekday lands within the week, a dated
    # anniversary within the year).  A day word ("today", "tomorrow") that the
    # right end reads counts from now, so that end is read at the anchor.
    reads_day_word = _reads_day_word(text, right_tok, engine, anchor,
                                     scale_mode)
    right_ep = endpoint(right_tok, anchor if reads_day_word else start_dt)
    if right_ep is None:
        return None
    end = right_ep[0].end
    start, end = _in_zone_of(start, end), _in_zone_of(end, start)
    if start >= end:
        return None
    before = render_remainder(text, list(tokens[:lead]))
    remainder = " ".join(r for r in (before, left_rem, right_ep[1])
                         if r).strip()
    return (DateSpan(start, end), remainder,
            join_extents(consumed_extent(tokens[lead:k]), right_ep[2]),
            RangeBound(left_ep[0], left_rem, left_pieces),
            RangeBound(right_ep[0], right_ep[1], right_ep[3]))


def _extract_open_range(text, tokens, engine, anchor, scale_mode="short"):
    """An open-ended range: "until friday" (open start) / "since 2019" (open
    end).  Only fires on an ``until``/``since`` marker whose remaining tokens
    parse as a date endpoint.

    The known endpoint keeps the closed-range endpoint convention -- an
    ``until`` endpoint contributes its ``.end`` (it is included in full, as the
    right endpoint of "from A to B" is), a ``since`` endpoint its ``.start`` --
    and the open side is pinned to the anchor instant ("now").  So "until
    friday" is ``[now, friday_end)`` and "since 2019" is ``[2019-01-01, now)``.
    The marker is found on the token stream, leading or postposed.

    A bare ``from`` marker with no terminator ("from 2019") opens the same span
    as ``since``: the two are one word in many languages (Slavic "od", Russian
    "с", Italian "da"), so the reading cannot depend on which of the two a
    language happens to spell.  It is tried last, after ``until`` and ``since``,
    and only once :func:`_extract_range` has already failed to find a
    terminator -- "from A to B" is a closed range and never reaches here.
    """
    spec = engine.spec
    n = len(tokens)
    if n < 1:
        return None
    now = AstroDate.from_datetime(anchor)
    until_surf = _conn_surfaces(spec, "until", _RANGE_UNTIL)
    since_surf = _conn_surfaces(spec, "since", _RANGE_SINCE)
    from_surf = _conn_surfaces(spec, "from", _RANGE_FROM)

    def endpoint(sub):
        return (_resolve_endpoint(text, sub, engine, anchor, scale_mode=scale_mode)
                or _bare_weekday_endpoint(sub, engine, anchor))

    def since_endpoint(sub):
        # a part of a named month the next year lacks ("since the fifth
        # friday of may" said after May) reads nothing forward: "since" then
        # reads it back from the anchor (:func:`_yearly_search`)
        ep = endpoint(sub)
        if ep is None:
            search = _yearly_search(text, sub, engine, None)
            if search is not None:
                ep = _search_back(text, sub, engine, anchor, now, *search)
        return ep

    def until_span(ep, sub):
        if ep is None:
            return None
        here = _in_zone_of(now, ep[0].end)
        return ((DateSpan(here, ep[0].end), ep[1], ep[2], None,
                 RangeBound(ep[0], ep[1], ep[3]))
                if ep[0].end > here else None)

    def since_span(ep, sub):
        since = _since_start(ep, sub, engine, anchor, now, text)
        if since is None:
            return None
        here = _in_zone_of(now, since[0])
        return ((DateSpan(since[0], here), since[1], since[2],
                 RangeBound(ep[0], since[1], since[3]), None)
                if since[0] < here else None)

    glue = (spec.connectors.get("article", frozenset())
            | spec.connectors.get("date_article", frozenset())
            | spec.connectors.get("date_lead", frozenset())
            | spec.weekdays.keys())

    listed = spec.connectors.get("abbreviation")
    abbreviations = None if listed is None else frozenset(
        a.rstrip(".") for a in listed) | spec.weekdays.keys()

    def clause_break(ep, sub):
        # a sentence end between a leading marker and its endpoint closes the
        # marker's clause ("until about. Friday we rest").  The tokenizer
        # does not flag a break after a newline, so read the raw text.  A
        # locale with an abbreviation list skips a dot after a listed word
        # ("bis einschl. Freitag"); one without treats a dot after a short
        # word as an abbreviation ("bis ca. 15 Uhr").
        pieces = ep[3] if ep is not None else ()
        if not pieces or sub[0].char_start is None:
            return False
        between = text[sub[0].char_start:min(p[0] for p in pieces)]
        if abbreviations is None:
            return re.search(r"(?:\w{4,}\.|[!?])\s", between) is not None
        return any(
            m.group(1) is None
            or m.group(1).lower() not in abbreviations
            for m in re.finditer(r"(\S*\w)\.(?=\s)|[!?](?=\s)", between))

    def drifts(ep, sub):
        # a trailing marker bounds the endpoint near it: a run of other
        # words between them is a clause of its own ("vente litt til")
        pieces = ep[3] if ep is not None else ()
        if not pieces:
            return False
        hi = max(p[1] for p in pieces)
        return sum(1 for t in fold_tokens(tuple(sub), spec, text)
                   if t.char_start is not None and t.char_start >= hi
                   and not t.is_number and t.text not in glue) >= 3

    def marked(got, marker):
        # widen the endpoint's extent over the marker word that bounds it
        if got is None:
            return None
        return (got[0], got[1], join_extents(got[2], consumed_extent(marker)),
                got[3], got[4])

    def lead(surf, build):
        # the marker leads; its tokens are dropped, the endpoint keeps its own
        # leftover (the framing word is never part of the remainder)
        k = _match_conn_at(tokens, 0, surf)
        if not k:
            return None
        if (k < n and tokens[k].text
                in spec.connectors.get("until_amount", ())):
            # "hasta cuántos grados": the limit is an amount, not a time
            return None
        ep = (since_endpoint if build is since_span else endpoint)(tokens[k:])
        if clause_break(ep, tokens[k:]):
            return None
        return marked(build(ep, tokens[k:]), tokens[:k]) \
            if ep is not None else None

    def trail(surf, build):
        # a **postposed** marker -- the bound word trailing its date, the
        # native order for Finnish ("perjantaihin asti"), Turkish
        # ("cumaya kadar"), Basque ("ostirala arte"), Azerbaijani
        # ("cüməyə qədər").
        for words in surf:
            m = len(words)
            if m and m < n and [t.text for t in tokens[n - m:]] == words:
                ep = (since_endpoint if build is since_span
                      else endpoint)(tokens[:n - m])
                if drifts(ep, tokens[:n - m]):
                    continue
                got = marked(build(ep, tokens[:n - m]), tokens[n - m:]) \
                    if ep is not None else None
                if got is not None:
                    return got
        return None

    def affix(surf, build):
        # an **affix** marker -- a bound suffix fused onto the date's final
        # surface token (Hungarian "-ig": "péntekig" = "péntek" + "ig",
        # "2026-ig").  Split a known affix off the last token and re-resolve the
        # stripped host as the endpoint; accept ONLY when the host without the
        # affix parses as a date, so a random word ending in the same letters
        # ("nadrágig" = "trousers-until") never misfires.  Single-word affix
        # surfaces only (a suffix is one morpheme).
        last = tokens[-1]
        host_text = last.text
        for words in surf:
            if len(words) != 1:
                continue
            a = words[0]
            if len(a) < len(host_text) and host_text.endswith(a):
                stripped = last.__class__(
                    text=host_text[:-len(a)], raw=host_text[:-len(a)],
                    index=last.index, is_number=last.is_number,
                    value=last.value,
                    char_start=last.char_start,
                    char_end=(last.char_end - len(a)
                              if last.char_end is not None else None))
                sub_a = tuple(tokens[:-1]) + (stripped,)
                ep = (since_endpoint if build is since_span
                      else endpoint)(sub_a)
                got = marked(build(ep, sub_a), (last,)) \
                    if ep is not None else None
                if got is not None:
                    return got
        return None

    positions = spec.positions

    def scan(role, surf, build):
        # positionality drives which readings are attempted: a ``pre`` (default)
        # marker leads; ``post`` trails; ``affix`` is a fused suffix.  ``pre``
        # and ``post`` both keep the historical lead+trail fallback (behaviour-
        # identical for every already-supported locale); ``affix`` adds the
        # newly-unlocked fused-suffix reading on top.
        pos = positions.get(role, "pre")
        return (lead(surf, build) or trail(surf, build)
                or (affix(surf, build) if pos == "affix" else None))

    def from_scan():
        # unlike ``until``/``since``, the declared position is exclusive here: a
        # "from" word is far too common to also be read in the positions the
        # language does not put it in.  A trailing English "from" heads the
        # clause that follows it ("at 5 from june"), never a postposed marker.
        # An ``affix`` marker also reads as a trailing word: the tokenizer cuts
        # letters off digits, so the suffix of a numeric year ("2020-tól") is a
        # token of its own while the suffix of a word ("péntektől") stays fused.
        pos = positions.get("from", "pre")
        build = {"pre": lead, "post": trail,
                 "affix": lambda s, b: affix(s, b) or trail(s, b)}[pos]
        # ONLY a from-marker whose endpoint side holds no terminator opens a
        # span.  A slice that still carries a "to"/"until" word is a CLOSED
        # range whose endpoints merely failed to resolve (a reversed "from june
        # 12 to june 5", an unparseable right side) or a clock the range grammar
        # owns ("from quarter to five"); half of it must never be rebuilt as an
        # open span.  The marker's own tokens are exempt: the Iberian "a partir
        # de" contains the very "a" that is the "to" word.
        to_surf = _conn_surfaces(
            spec, "to", _RANGE_TO + tuple(spec.connectors.get("until", ())))

        def guarded(ep, sub):
            if any(_match_conn_at(sub, i, to_surf) for i in range(len(sub))):
                return None
            # ...and only over a DEFINITE endpoint.  An underspecified one
            # ("from july", "vom 10. Juli", Catalan "de matinada") would have to
            # be rolled back a cycle to open a span, and a from-word doubling as
            # the everyday preposition "of"/"at" is far likelier to be labelling
            # that reference than opening a span at it.
            if not _definite_endpoint(sub, spec):
                return None
            return since_span(ep, sub)

        return build(from_surf, guarded)

    return (scan("until", until_surf, until_span)
            or scan("since", since_surf, since_span)
            or from_scan())


def _bare_direction_span(tokens, span, consumed, spec, anchor):
    """A bare "before X" / "after X" -- no magnitude ("a week before
    X", already composed by
    :func:`~chronologia.extract.anchored.apply_anchored_offset`) -- binds a
    span instead of silently stranding the direction word over the bare "X"
    reading the core already resolved.

    Fires ONLY on the exact defect signature: the core consumed everything
    from some index ``j`` onward (the endpoint "X" resolved standalone,
    ``span``/``consumed`` already describe it) while a "before"/"after"
    marker LEADS the stream at position 0 and is itself, together with any
    gap words up to ``j``, entirely UNCONSUMED. This is deliberately a
    *post-hoc* check on the core's own resolution rather than an independent
    pre-scan: a pre-scan that tried to resolve "<marker> <rest>" on its own
    would also fire on an unrelated construction that merely happens to
    START with the same surface as the locale's "before" connector (Danish
    "for" is both "before" AND the lead-in article of "for N UNIT siden" =
    "N UNIT ago", which fully consumes -- and legitimately means something
    else entirely -- on its own). Requiring the REST of the core's own
    resolution to already be complete except for the marker rules that out:
    "for tre dage siden" is fully consumed by the ordinary "ago" grammar
    (nothing stranded), so this never touches it; "for jul" ("before
    christmas") leaves "for" stranded beside an otherwise-complete "jul"
    match, which is exactly the shape this closes.

    "before X" mirrors the "until X" open-range binding EXACTLY: ``[now, X's
    end)`` when X's end is in the FUTURE. When it is not (an explicit past
    date, "before easter 2020"), the shape is recognised but contradictory --
    refused, never silently reinterpreted as a bare "X" with "before" dropped.

    "after X" has no natural representation: :class:`DateSpan` is a closed
    ``[start, end)`` pair of :class:`AstroDate`, and unlike "since X" --
    whose open side is anchored to "now" as the END (``[X, now)``, still a
    closed pair) -- "after X" would need an open-ended FUTURE, which the type
    cannot express. Rather than strand the word or fabricate an artificial
    end, a bare "after X" is refused outright.

    Returns ``(new_span, new_consumed)`` on a successful bare "before",
    ``"veto"`` when the shape is recognised but the WHOLE parse must be
    refused, or ``None`` when this is not the shape at all (unchanged core
    result stands).
    """
    n = len(tokens)
    if n < 2 or 0 in consumed:
        return None
    gap = (frozenset(spec.connectors.get("article", ()))
           | frozenset(spec.connectors.get("indef", ()))
           | frozenset(spec.connectors.get("of", ())))
    now = AstroDate.from_datetime(anchor)
    for role, surf in (("before", _conn_surfaces(spec, "before", ())),
                       ("after", _conn_surfaces(spec, "after", ()))):
        k = _match_conn_at(tokens, 0, surf)
        if not k:
            continue
        j = k
        while j < n and tokens[j].text in gap:
            j += 1
        # every marker token must be UNCONSUMED and everything from j onward
        # must be FULLY consumed -- the exact "otherwise-complete endpoint,
        # marker left over" signature.  A gap word may belong to the
        # endpoint: fr "le 13 mai" reads its article with the date.
        if j >= n or any(i in consumed for i in range(0, k)) \
                or not all(i in consumed for i in range(j, n)):
            continue
        if role == "after":
            return "veto"
        here = _in_zone_of(now, span.end)
        if span.end > here:
            return DateSpan(here, span.end), set(consumed) | set(range(0, j))
        return "veto"
    return None


def _within(span, outer):
    """``span`` lies inside ``outer``, the two read on one clock."""
    inner, outer = _align_awareness(span, outer)
    return inner.start >= outer.start and inner.end <= outer.end


def _same_span(a, b):
    """``a`` and ``b`` are one span, the two read on one clock."""
    a, b = _align_awareness(a, b)
    return a.start == b.start and a.end == b.end


def _bare_weekday_endpoint(sub, engine, anchor, backward=False):
    """A lone weekday ("monday") as a range endpoint only: a day-wide span for
    the next occurrence on or after the anchor day, or -- with ``backward`` --
    the most recent occurrence at or before it.  A bare weekday never parses on
    its own (too ambiguous); it is only trusted inside a range, where the framing
    supplies the intent.  Reads a *token slice*.

    ``backward`` matters for "since <weekday>": a weekday recurs WEEKLY, so the
    most recent past occurrence is 0..6 days back -- resolving it directly avoids
    the yearly pull-back flinging it ~a year into the past."""
    if len(sub) != 1 or sub[0].text not in engine.spec.weekdays:
        return None
    target = engine.spec.weekdays[sub[0].text]
    if backward:
        delta = -((anchor.weekday() - target) % 7)   # most recent, on-or-before
    else:
        delta = (target - anchor.weekday()) % 7       # next, on-or-after
    day = (anchor.replace(hour=0, minute=0, second=0, microsecond=0)
           + timedelta(days=delta))
    start = AstroDate.from_datetime(day)
    return (DateSpan(start, start + timedelta(days=1)), "",
            consumed_extent(sub), consumed_pieces(sub))


def _borrowable_meridiem(sub, spec):
    """The meridiem a bare left endpoint borrows from the right slice.

    The one ending the slice, else the one ending its first clause: in
    "six this afternoon, so plan ..." the clause after the comma is not part
    of the endpoint.
    """
    merid = _trailing_meridiem(sub, spec)
    if merid is None:
        cut = next((i for i, t in enumerate(sub) if i and t.break_before), None)
        if cut is not None:
            merid = _trailing_meridiem(sub[:cut], spec)
    return merid


def _trailing_meridiem(sub, spec):
    """The am/pm token ending a slice, or None -- for propagating a shared
    meridiem onto a bare range endpoint."""
    if sub and sub[-1].text in spec.meridiems:
        # the last word of a two-word day name ("i morgon", sv for tomorrow)
        # is not a meridiem
        if len(sub) > 1 and f"{sub[-2].text} {sub[-1].text}" in spec.named_days:
            return None
        return sub[-1]
    return None


def _apply_week_of(tokens, resolved, spec):
    """Widen a date immediately preceded by the "week of" marker to its week.

    "the week of july 20" is resolved by the normal matcher as the inner date
    (july 20); this pass then finds the locale's ``weekof`` marker stranded
    right before that date -- claimed by no stronger construction -- and
    replaces the day span with the calendar week (locale ``week_start``) that
    contains it.  The marker is a per-locale fact (``marker_weekof.voc``); the
    widening is generic (it wraps *any* date the engine already resolves).

    It fires only when the marker tokens are consumed by no other match (so
    "the first week of june", a scoped ordinal, is left untouched) and are not
    preceded by a number (a defensive guard against a stranded ordinal such as
    "the 2nd week of ...").
    """
    surfaces = spec.connectors.get("weekof")
    if not surfaces:
        return resolved
    covered = set()
    for m, _ in resolved:
        covered.update(range(*m.span))
    phrases = sorted((s.split() for s in surfaces), key=len, reverse=True)
    out = []
    for m, res in resolved:
        widened = None
        if m.construction in DATE_CONSTRUCTIONS:
            begin = m.span[0]
            for words in phrases:
                j = begin - len(words)
                if j < 0 or (j - 1 >= 0 and tokens[j - 1].is_number):
                    continue
                if any(k in covered for k in range(j, begin)):
                    continue
                if [t.text for t in tokens[j:begin]] == words:
                    week = _week_span(res.value.start,
                                      spec.conventions.week_start)
                    consumed = tuple(sorted(set(res.consumed)
                                            | set(range(j, begin))))
                    widened = (m, Resolution(week, consumed,
                                             week_widened=True))
                    covered.update(range(j, begin))
                    break
        out.append(widened or (m, res))
    return out


@reports_impossible
def extract_timespan(
        text: str,
        lang: str = "en",
        anchor: Optional[datetime] = None,
        jurisdiction: Optional[str] = None,
        enable: Tuple[str, ...] = (),
        scale: Optional[str] = None,
        *,
        refuse: frozenset = frozenset(),
) -> Optional[DateSpanResult]:
    """Extract a :class:`~chronologia.DateSpan` from natural-language ``text``.

    Returns the referential *width* of a date phrase: unlike a parser that
    collapses a reference to its left edge, this returns the whole stretch
    of time referred to ("june 2027" is a month-wide span, "3 pm" a
    minute-wide one).  ``DateSpan.start_datetime`` / ``end_datetime`` yield
    real ``datetime`` (or ``None`` when out of range).

    ``anchor`` is the "now" relative phrases resolve against (default: the
    wall clock).  Only languages with locale data are supported; others
    raise :class:`NotImplementedError`.

    **Time zones.** Resolution is *wall-clock*: the anchor is read as a local
    civil time and the returned :class:`~chronologia.DateSpan` is naive.  A
    tz-aware ``anchor`` has its ``tzinfo`` dropped (its wall-clock fields are
    used as-is), so "tomorrow at 3pm" is 15:00 on the anchor's clock regardless
    of zone, and a relative offset ("in 20 hours") is wall-clock arithmetic that
    does **not** apply DST transitions.  Localize the naive result yourself if
    you need an absolute instant.

    Returns a :class:`DateSpanResult` -- a ``(span, remainder)`` named tuple
    (unpack it, or read ``.span`` / ``.remainder``) -- or ``None`` when nothing
    matched.

    ``jurisdiction`` (an ISO country code such as ``'PT'``) scopes the
    business-day constructions ("in 5 business days", "the next working day"):
    a business day is a non-weekend weekday that is also not a public holiday of
    that jurisdiction.  With ``jurisdiction=None`` the count is *holiday-blind*
    -- weekend-aware but treating every weekday as a business day -- because
    which weekdays are public holidays cannot be known without a jurisdiction.

    A "from A to B" / "between A and B" range yields the span from the start
    of the left sub-parse to the end of the right one (``june 5th to june
    12th`` -> a seven-day span); the endpoints are two independent parses.

    ``scale`` selects the short/long scale that disambiguates a deep-time
    "billion"-cognate ("a billion years ago" is 10^9 short, 10^12 long):
    ``"short"`` or ``"long"`` hard-override, ``None`` (default) takes the
    dialect norm keyed off ``lang`` -- a full BCP-47 region subtag picks the
    dialect (``pt-BR`` short, ``pt-PT`` long) while loading the same base
    locale, a bare code its naming country's norm.

    ``impossible`` is ``"none"`` (default) or ``"raise"``.  With ``"raise"`` a
    phrase naming a date the calendar rejects ("29 February 2017") raises
    :class:`~chronologia.ImpossibleDateError` instead of giving ``None``; a phrase
    that is no date still gives ``None``, and a call that finds a reading
    returns it.

    ``refuse`` is a set of :class:`~chronologia.Reason`.  A reading with one
    of these reasons is dropped, and so is any part of the words that gave
    it the reason.  The default refuses nothing: a weak reading is returned
    with its ``reasons``.

    ``text`` must be a ``str``; anything else raises :class:`TypeError`.
    Text that names nothing temporal, the empty string included, returns
    ``None``.
    """
    require_text(text, "extract_timespan")
    anchor = anchor or datetime.now()
    if isinstance(anchor, datetime):
        anchor = anchor.replace(tzinfo=None)
    got = _yielded_reading(text, lang, anchor, jurisdiction, enable, scale,
                           frozenset(refuse))
    res = None
    reasons = frozenset()
    if got is not None:
        reasons = got.reasons
        if got.kind == "span":
            res = got.span, got.remainder
        else:
            res = _point_result(text, got.tokens, got.span, got.claimed,
                                got.match, _timespan_engine(lang), anchor)
    if res is None:
        if raising():
            from .nseries import _recur_ctx, _recur_scoped_ordinal
            _recur_scoped_ordinal(_recur_ctx(text, lang, anchor))
        return None
    out = DateSpanResult(*res, reasons)
    if out.remainder and _is_whole_duration(text, lang):
        # The noun that opens a clock time is the same one that counts hours,
        # so "2 hodiny 30 minut" -- two and a half hours -- reads as two
        # o'clock and leaves the minutes behind.  A phrase the duration reader
        # consumes whole is a length, not a point, and answering it with a
        # clock drops half of what was said.
        return None
    return out


def _first_reading(text, lang, anchor, jurisdiction, enable, scale, refuse):
    """The first reading of ``text`` with ``refuse`` in force, or ``None``."""
    from chronologia.extract.reading import read
    token = _refused.set(refuse)
    try:
        readings = read(text, lang, anchor, jurisdiction, enable, scale,
                        first=True)
    finally:
        _refused.reset(token)
    return readings[0] if readings else None


def _yielded_reading(text, lang, anchor, jurisdiction, enable, scale,
                     refuse):
    """The reading :func:`extract_timespan` returns: the first reading, or,
    when it has reasons, the first plain reading of other words."""
    args = text, lang, anchor, jurisdiction, enable, scale
    got = _first_reading(*args, refuse)
    if got is not None and got.reasons:
        other = _first_reading(*args, refuse | frozenset(Reason))
        if other is not None and _apart(_reading_extent(got),
                                        _reading_extent(other)):
            return other
    return got


def _reading_extent(reading) -> Tuple[int, int]:
    """The ``[start, end)`` character extent of the words ``reading`` reads."""
    if reading.chars is not None:
        return reading.chars
    pieces = consumed_pieces(reading.tokens, reading.claimed)
    return min(p[0] for p in pieces), max(p[1] for p in pieces)


def _apart(a, b) -> bool:
    """Whether the ``[start, end)`` extents ``a`` and ``b`` share no
    character: a reading with reasons yields only to a plain reading of other
    words."""
    return a[1] <= b[0] or b[1] <= a[0]


def _is_whole_duration(text: str, lang: str) -> bool:
    """True when the duration reader consumes the text with nothing left."""
    from .nseries import extract_duration
    try:
        got = extract_duration(text, lang)
    except Exception:
        return False
    return bool(got and got.duration and not got.remainder.strip())


# A temporal reference GOVERNED BY a negation/exclusion particle ("not
# tomorrow", "any day but Friday", "except Sundays") is NOT a positive date:
# resolving it positively hands back the exact day the user told us to avoid --
# an inverted, hazardous result a scheduler would act on.  Per the residue-veto
# design (docs/design/errors-by-construction.md, #244: "no fabricated date...
# return None, never a wrong span") such a reference is refused (-> None).
#
# The trigger is a negation/exclusion word that GOVERNS the reference: it must
# sit in the CONTIGUOUS run of unconsumed tokens IMMEDIATELY before the span,
# reachable across only the function/scope words the exclusion idiom naturally
# skips (the trigger itself, a bound guard, a scope/quantifier word, a
# connector/article, or a copula filler).  The run STOPS at the first content
# word ("no wait, Tuesday" -> "wait" blocks) or a sentence-ending punctuation
# ("No cats allowed. See you Tuesday." -> the "." blocks), so a trigger lying in
# a different clause or sentence never reaches the reference.  A BOUND phrase
# ("not before Monday", "no later than Friday", "not until Tuesday") is a
# legitimately resolvable constraint, NOT an exclusion: a bound preposition in
# the run vetoes the veto, leaving those phrases byte-identical.  English trigger
# vocab only for now.
def _exclusion_vetoes(governing_text: str, spec) -> bool:
    """True when a negation/exclusion particle governs the reference to its right
    (the given residue carries a trigger and no bound preposition).

    ``governing_text`` must ALREADY be bounded to the residue immediately before
    the matched reference (the ``nseries`` list path passes the gap between two
    adjacent mentions).  A bound preposition (``spec.exclusion_bound_guards``)
    anywhere in it means the phrase is a bound ("before friday"), not an
    exclusion.  The single-span and candidate paths use
    :func:`_exclusion_governing_veto` instead, which derives the bounded region
    from the token stream rather than trusting the caller to slice it.
    """
    triggers = spec.exclusion_triggers
    if not triggers:
        return False
    words = re.findall(r"[^\W\d_]+", governing_text.lower(), re.UNICODE)
    if not words:
        return False
    if any(w in spec.exclusion_bound_guards for w in words):
        return False
    return any(w in triggers for w in words)


# Sentence ends: the Latin ".!?;", the ellipsis, the Greek question mark
# (U+037E), the Armenian full stop (U+0589), the Arabic question mark and
# full stop (U+061F, U+06D4), the Devanagari danda and double danda (U+0964,
# U+0965), and the line breaks.
_SENTENCE_ENDS = frozenset(
    ".!?;\u2026\u037e\u0589\u061f\u06d4\u0964\u0965\n\r\u2028\u2029")


def _sentence_boundary_between(text, start, end) -> bool:
    """True when a sentence end (see ``_SENTENCE_ENDS``) sits in the raw gap
    ``text[start:end]`` separating two adjacent tokens."""
    if start is None or end is None or end <= start:
        return False
    return any(c in _SENTENCE_ENDS for c in text[start:end])


# Locales that write the hour-letter clock ("20h", "21h30"); see the folds in
# numfold_romance, numlayer_el and numlayer_sv.
_HOUR_LETTER_LOCALES = frozenset({
    "ast", "ca", "el", "es", "fr", "gl", "it", "oc", "pt", "ro", "sv"})
_HOUR_LITERAL = re.compile(r"\d{1,2}:\d{2}")


def _folded_clock(token, text):
    """Whether a clock token was built by a fold ("2h" read as 2:00) and not
    typed as the digits it shows."""
    return (token.char_start is None or text is None
            or unicodedata.normalize(
                "NFKC", text[token.char_start:token.char_end]
            ).lower() != token.raw)


def _bare_hour_in_sentence(tokens, consumed, spec, text=None):
    """Whether the whole reading is a bare hour that stands inside a
    sentence with no clock marker ("un film de 2h", "il reste 3 heures").

    In a locale that writes the hour-letter clock, "2h" and "3 heures" are as
    often a length as a time of day.  Alone they are a clock; behind "à" or
    another clock marker they are a clock; next to other words and with no
    marker they are not read.  Three kinds of marker the reading does not
    consume also make the hour a clock, each listed in the locale's own
    vocabulary with its source:

    * the verb that states the hour, with its article ("il est 3 heures",
      "son las 15h", ``marker_hour_statement.voc``);
    * a word of approximation or of a start time ("vers 20h", "por volta das
      20h", ``marker_hour_approx.voc``);
    * a day period or a day word right after an hour written with the
      letter ("20h ce soir").  After a counted hour ("une heure avant-hier")
      the day word does not make a clock, because the count is as often a
      length.

    A half or a quarter added to an hour written with the letter or taken
    from it ("un film de 2h et demie", "2h moins le quart") leaves it a bare
    hour.  A plain number with a fraction ("pelas 10 e meia") is not one.  A
    clock marker that is also an article ("alle" in it) is a marker, never
    glue.
    """
    if spec.lang.split("-")[0] not in _HOUR_LETTER_LOCALES:
        return False
    if not any(t.index not in consumed and t.text.strip(".,;:!?")
               for t in tokens):
        return False
    oclock = set(spec.connectors.get("oclock", ()))
    glue = ((set(spec.connectors.get("of", ()))
             | set(spec.connectors.get("article", ())))
            - set(spec.connectors.get("at", ())))
    read = [t for t in tokens if t.index in consumed and t.text not in glue]
    tail = (len(read) >= 2 and read[-2].text in spec.clock_dirs
            and read[-1].text in spec.clock_fractions)
    if tail:
        read = read[:-2]
    literal = (len(read) == 1 and _folded_clock(read[0], text)
               and _HOUR_LITERAL.fullmatch(read[0].text))
    counted = ((len(read) == 2 and read[0].is_number
                and read[1].text in oclock)
               or (tail and len(read) == 1 and read[0].is_number
                   and _folded_clock(read[0], text)))
    if not (literal or counted):
        return False
    markers = (spec.connectors.get("hour_statement", frozenset())
               | spec.connectors.get("hour_approx", frozenset()))
    before = [t.text.lower() for t in tokens[:read[0].index]]
    if any(" ".join(before[-n:]) in markers
           for n in range(1, min(len(before), 4) + 1)):
        return False
    return not (literal
                and _day_period_follows(tokens[read[-1].index + 1:], spec))


def _day_period_follows(after, spec):
    """Whether ``after`` opens with a day period or a day word, alone or
    behind a relative marker ("20h ce soir", "15h amanhã")."""
    words = [t.text.lower() for t in after[:2]]
    if words and words[0] in spec.rel_markers:
        words = words[1:]
    return bool(words) and (words[0] in spec.dayparts
                            or words[0] in spec.daypart_today_words
                            or words[0] in spec.named_days)


def _exclusion_governing_veto(tokens, consumed, text, spec) -> bool:
    """True when a negation/exclusion particle GOVERNS the winning reference and
    the phrase is not a resolvable bound.

    The governing region is the maximal run of unconsumed tokens IMMEDIATELY
    before the span (leftmost consumed token) in which every token is skippable
    -- a trigger, a bound guard, a scope/quantifier word, a connector/article, or
    a copula filler.  The walk stops at the first content word or a sentence
    boundary, so a trigger in another clause or sentence does not reach the date.

    A bound preposition anywhere in the run (``spec.exclusion_bound_guards``)
    marks a resolvable bound ("no later than Friday") -> no veto.  A hard trigger
    (a negation or a prepositional exclusion: not/no/except/unless/than and the
    per-locale equivalents) vetoes whenever it governs.  A coordinating trigger
    (``spec.exclusion_coord``, English "but") vetoes only when the run also
    carries a scope word ("every day but Tuesday" -> exclude Tuesday); standing
    alone it is a clause conjunction ("... but Tuesday is free") or a discourse
    opener ("But Tuesday works") and vetoes nothing.

    Vocabularies are per-locale data; a locale that declares no triggers makes
    the guard a no-op there rather than silently applying English particles.
    """
    triggers = spec.exclusion_triggers
    if not triggers or not consumed:
        return False
    span_start = min(consumed)
    skippable = set(triggers) | set(spec.exclusion_bound_guards) \
        | set(spec.exclusion_scope) | set(spec.exclusion_coord) \
        | set(spec.exclusion_filler)
    for forms in spec.connectors.values():
        skippable |= set(forms)
    run = []
    next_start = tokens[span_start].char_start if span_start < len(tokens) else None
    i = span_start - 1
    while i >= 0:
        tok = tokens[i]
        if tok.index in consumed:
            i -= 1
            continue
        if _sentence_boundary_between(text, tok.char_end, next_start):
            break
        w = tok.text.lower()
        if w not in skippable:
            break
        run.append(w)
        next_start = tok.char_start
        i -= 1
    if not run:
        return False
    words = set(run)
    if words & set(spec.exclusion_bound_guards):
        return False
    hard = set(triggers) - set(spec.exclusion_coord)
    if words & hard:
        return True
    if (words & set(spec.exclusion_coord)) and (words & set(spec.exclusion_scope)):
        return True
    return False


_veto_active: ContextVar[bool] = ContextVar("veto_active", default=False)


_CLOCK_LITERAL = re.compile(r"\d{1,2}:\d{2}(:\d{2})?")


def _clock_half_read(tokens, consumed, spec):
    """Whether a bound clock literal is followed by an unread "past" clock
    direction and a minute count ("ás 20h e 45", "ás 20:00 e 45m").

    A written hour ("20h") folds to the literal "20:00", and no order adds
    minutes after a literal, so the reading stops at 20:00 with "e 45" left
    over: a time the speaker did not give.  The phrase is refused instead.
    The number is a minute count only when it ends the phrase, carries a
    minute unit, or has a unit letter written on it ("45m"); "às 10:00 e 2
    amigos" counts something else and keeps its clock.
    """
    for i, (here, after, count) in enumerate(
            zip(tokens, tokens[1:], tokens[2:])):
        if (here.index in consumed
                and _CLOCK_LITERAL.fullmatch(here.text)
                and after.index not in consumed
                and spec.clock_dirs.get(after.text, 0) > 0
                and count.index not in consumed and count.is_number
                and _minute_count(count, tokens[i + 3:i + 4], spec)):
            return True
    return False


def _clock_minutes_stranded(tokens, consumed, span, spec):
    """Whether a clock reading ends on an hour word that takes no minutes and
    an unread minute count follows it ("दोय वज्या पैंतालीस मिनट": two
    o'clock, forty-five minutes).

    Only a locale whose hour words are listed in
    ``marker_hour_no_minutes.voc`` refuses.  A meridiem or day word between
    the hour and the count closes the clock, and a length word after the
    unit (``marker_minutes_length.voc``) makes the count a length.
    """
    hour_words = spec.connectors.get("hour_no_minutes")
    if not hour_words:
        return False
    start, end = span.start_datetime, span.end_datetime
    if start is None or end is None or end - start != timedelta(minutes=1):
        return False
    lengths = spec.connectors.get("minutes_length", frozenset())
    for i, (here, count, unit) in enumerate(
            zip(tokens, tokens[1:], tokens[2:])):
        if (here.index in consumed and here.text in hour_words
                and count.index not in consumed and count.is_number
                and unit.index not in consumed
                and spec.units.get(unit.text) == "minute"
                and not (i + 3 < len(tokens)
                         and tokens[i + 3].text in lengths)):
            return True
    return False


DAY_UNITS = frozenset({"day", "week", "fortnight", "month", "year"})


def _day_and_clock_apart(tokens, consumed, rep, engine, text):
    """Whether the winner reads only the day or only the clock of a phrase
    that names both, and the other part stays unread in the same sentence.

    A day offset with a clock left over ("in three days ... at seven", the
    two not joined) would carry the anchor clock, and a clock with a
    "<count> <day unit>" left over would land on the anchor day.  Both are
    wrong readings of the whole phrase, so the parse is refused.  Only a
    locale with the ``day_and_clock_apart`` guard runs this check.
    """
    free = [t.index not in consumed for t in tokens]
    read = [t for t in tokens if not free[t.index]
            and t.char_start is not None]
    if not read:
        return False
    lo, hi = read[0].char_start, read[-1].char_end

    def same_sentence(a, b):
        if a.char_start is None or b.char_end is None:
            return False
        gap = text[hi:a.char_start] if a.char_start >= hi else text[b.char_end:lo]
        return not any(c in _SENTENCE_ENDS for c in gap)

    if rep.construction == "relative_offset":
        # a sub-day offset keeps its own minute ("in 2 hours at 3 pm")
        if not any(engine.spec.units.get(t.text) in DAY_UNITS for t in read):
            return False
        veto = lambda m: _candidate_veto(tokens, m, engine.spec)  # noqa: E731
        flag = _reason_flag(tokens, engine.spec)
        return any(m.construction == "clock_time"
                   and all(free[m.span[0]:m.span[1]])
                   and same_sentence(tokens[m.span[0]], tokens[m.span[1] - 1])
                   for m in engine.matcher.match(tokens, veto, flag))
    if rep.construction == "clock_time":
        # the count is a number, or a word after a future marker that the
        # number fold does not know ("deg telt wussan")
        for i in range(1, len(tokens)):
            if not (free[i] and free[i - 1]
                    and engine.spec.units.get(tokens[i].text) in DAY_UNITS
                    and same_sentence(tokens[i - 1], tokens[i])):
                continue
            if tokens[i - 1].is_number or (
                    i >= 2 and free[i - 2]
                    and engine.spec.directions.get(tokens[i - 2].text) == 1):
                return True
    return False


def _minute_count(count, rest, spec):
    """Whether ``count`` ends the phrase or is followed by a minute unit,
    either as a word or as a letter written on the number."""
    if not rest:
        return True
    nxt = rest[0]
    glued = (count.char_end is not None and nxt.char_start is not None
             and count.char_end == nxt.char_start)
    return glued or spec.units.get(nxt.text) == "minute"


#: Winners that name a whole day by themselves.  A locale that lists an
#: ordinal in ``marker_ordinal_thing.voc`` reads "<ordinal> of <noun>" beside
#: one as a thing, so the ordinal is a lost day only when a month or number
#: follows it.
_DAY_WINNERS = ("named_day", "weekday_ref")


def _impossible_date_veto(tokens, consumed, text, engine, anchor,
                          counted=False, day_winner=False):
    """Whether the winning reading strands an IMPOSSIBLE day-of-month numeral --
    proof the parse is incomplete and must be refused (residue-veto design,
    #244) rather than surfaced as a fabricated broader span with the day dropped.

    Two shapes trigger:
      * an unconsumed numeral immediately followed by an unconsumed "of"
        connector, where either the "of" abuts the winning span or the
        "<number> of ..." fragment does not itself resolve to a valid date
        ("the 32nd of February 2017", "the 29th of February" in a non-leap year);
      * the connector-less "<number> <month>" order (Italian "32 aprile",
        German "32. April", Russian "32 апреля"): a bare numeral > 31 that abuts
        the winning span and does not itself name a valid date.
    A stranded but VALID date (a second mention, "... al 5 de junio de 2020")
    resolves on its own and does not veto.  Shared by _point_result (the
    single-winner path) and extract_candidates so the two public APIs never
    disagree on the top answer.
    A context-local re-entrancy guard (``_veto_active``) bounds the self-similar blow-up: both
    trigger shapes re-parse a stranded fragment through the public
    ``extract_timespan`` ("does this resolve to a real date?"), which re-enters
    this veto; a self-similar input ("5th of june 5th of june ...") would
    otherwise recurse ``2**n`` times.  The inner fragment only needs to know
    whether it RESOLVES, not whether it is itself impossible, so the veto is
    skipped while already inside it (one level is enough).
    """
    if _veto_active.get():
        return False
    token = _veto_active.set(True)
    try:
        return _impossible_date_veto_inner(tokens, consumed, text, engine,
                                           anchor, counted, day_winner)
    finally:
        _veto_active.reset(token)


def _ordish_scope_word(text, spec):
    """Whether ``text`` is a scope/unit noun the "Nth <unit> of <scope>"
    construction selects ("week", "weekend", "month", "quarter", a weekday
    name, ...) -- used only to recognise a stranded "<ordinal> <unit> of"
    prefix immediately before an unrelated winning reading, below.

    Deliberately excludes plural surfaces ("weeks", "quarters", "weekends"):
    a plural names a COUNT, not a scoped ordinal (``_resolve_scoped_ordinal``
    refuses a plural selected unit the same way), so "3 weeks of vacation in
    July" must not be mistaken for a stranded ordinal-scope attempt.
    """
    if text in spec.plural_units or text in ("weekends", "quarters"):
        return False
    return (text in spec.units or text in spec.scope_units
            or text in spec.weekend_words
            or text in spec.connectors.get("quarter_word", frozenset())
            or text in spec.weekdays)


def _impossible_date_veto_inner(tokens, consumed, text, engine, anchor,
                                counted, day_winner):
    ordinal_things = engine.spec.connectors.get("ordinal_thing", ())
    of_surfaces = set(engine.spec.connectors.get("of", ()))
    # Match-start positions of every construction the matcher recognises
    # anywhere in the stream (not just the tokens the WINNING reading
    # consumed): a scoped-ordinal attempt whose ordinal never bound (0,
    # negative -- the ORD slot requires >=1) leaves its "of <scope>" tail to
    # be read as an unrelated, independently-resolving reference ("weekend"
    # alone, ignoring "of june"); composition then picks whichever of the two
    # readings sits earliest in the text, silently discarding the other
    # (here "june") rather than the stranded numeral it was actually scoping.
    # A numeral+unit+"of" run immediately followed by ANY recognised
    # reference start -- whether or not that reference is the eventual
    # composition winner -- is the same honest-refusal shape as "abuts
    # winner" below, just one composition layer further out.
    veto_cb = lambda m: _candidate_veto(tokens, m, engine.spec)  # noqa: E731
    flag = _reason_flag(tokens, engine.spec)
    match_starts = {m.span[0] for m in engine.matcher.match(tokens, veto_cb,
                                                            flag)}
    for i in range(len(tokens) - 1):
        if not (tokens[i].index not in consumed and tokens[i].is_number):
            continue
        j = i + 1
        skipped_unit = False
        # an ordinal-scope construction ("the 0th WEEK of may", "the 13th
        # QUARTER of 2026") names one unit/scope noun between the numeral and
        # the "of" connector; skip a single such word (consumed or not -- it
        # may have been separately swallowed by an unrelated shorter match,
        # e.g. a bare "weekend" reading) so this reaches the connector the
        # same way the plain "<number> of ..." shape below does. An ordinal
        # that never bound at all (0, negative -- the ORD slot requires
        # >=1) never becomes a scoped_ordinal candidate in the first place,
        # so this is the only way such a stranding is ever detected.
        if j < len(tokens) and _ordish_scope_word(tokens[j].text, engine.spec):
            j += 1
            skipped_unit = True
        if not (j < len(tokens) and tokens[j].index not in consumed
                and tokens[j].text in of_surfaces):
            continue
        if j + 1 < len(tokens) and (tokens[j + 1].index in consumed
                                    or tokens[j + 1].index in match_starts):
            return True                              # qualifier abuts winner
        if skipped_unit:
            # Shape 2 below (a stranded fragment that does not itself resolve
            # to a date) is NOT extended to the unit-skipping case: the
            # fragment scan below stops at the next CONSUMED token anywhere
            # later in the sentence, which -- once a unit word may sit
            # between the numeral and "of" -- can run across unrelated
            # clauses ("the first week of school starts in September") and
            # false-refuse a sentence that has nothing to do with a scoped
            # ordinal. Only the direct-abutment check above applies here.
            continue
        cs = tokens[i].char_start
        ce = None
        surface = text[tokens[i].char_start:tokens[i].char_end].lower()
        dated = not (counted or (day_winner and surface in ordinal_things))
        for t in tokens[i:]:
            if t.index in consumed or t.char_start is None:
                break
            ce = t.char_end
            if t.index > tokens[j].index:
                dated = dated or t.is_number or t.text in engine.spec.months
        # A counted offset takes no day of a month, and neither does a named
        # day or a weekday beside a listed ordinal, so only a fragment that
        # names a month or a number is a lost day: "dentro de dos días ... el
        # cuarto de huéspedes", "amanhã ... o primeiro da fila" keep the date.
        if dated and cs is not None and ce is not None:
            frag = text[cs:ce]
            if extract_timespan(frag, engine.spec.lang, anchor) is None:
                return True                          # impossible stranded date
    for i, t in enumerate(tokens):
        if t.index in consumed or not t.is_number or t.value is None \
                or t.value != int(t.value) or t.value <= 31:
            continue
        # a number immediately followed by a unit word ("48 hours", "90
        # seconds") is a duration/count, not an attempted day-of-month --
        # its own trailing unit disambiguates it, so it never reaches the
        # "does this look like an impossible date" fallback below.
        if (i + 1 < len(tokens) and tokens[i + 1].index not in consumed
                and tokens[i + 1].text in (set(engine.spec.units)
                                           | set(engine.spec.singular_units))):
            continue
        # an article that opens the span takes no numeral before it as a day:
        # da "fylder halvfems den 16. september" is an age, then a date
        abuts = ((i > 0 and tokens[i - 1].index in consumed)
                 or (i + 1 < len(tokens) and tokens[i + 1].index in consumed
                     and tokens[i + 1].text
                     not in engine.spec.connectors.get("article", ())))
        if abuts and extract_timespan(t.text, engine.spec.lang, anchor) is None:
            return True                              # impossible day-of-month
    return False


def _is_scope_noun(text, spec):
    """Whether ``text`` is a scope noun the ``scoped_ordinal`` frame's outer
    ``SCOPE_UNIT`` slot accepts -- a decade/century/millennium word or a
    calendar unit above the sub-day scale (year/month/week/day).  This is the
    exact surface test the matcher applies for ``SCOPE_UNIT`` (see
    :func:`chronologia.extract.matcher` slot matching), reused here so the veto
    recognises the same scope words the grammar does."""
    if text in spec.scope_units:
        return True
    kind = spec.units.get(text)
    return kind is not None and kind not in ("hour", "minute", "second")


def _trailing_scope_veto(tokens, consumed, spec):
    """Whether the winning reading strands a trailing ``of? <SCOPE_UNIT>`` scope
    it could not bind -- the "last <plural-unit> of <period>" compound.

    ``os últimos dias do ano`` / ``ostatnie dni roku`` ("the last days of the
    year") is not a supported construction: the plural unit vetoes the
    ``scoped_ordinal`` reading (a scoped ordinal is grammatically singular), so
    only the bare relative-period reading ("the last days" = yesterday) is left,
    stranding "of the year" in the remainder.  Where the genitive/contraction
    doubles as the "of" connector this leaks a yesterday span with a scope tail;
    in English the same phrase is refused because ``scoped_ordinal`` claims the
    whole span and its plural veto sinks the parse.  This veto restores the
    consistent honest refusal: a reading that leaves an unbound trailing scope
    noun (optionally introduced by an "of" connector and/or article) immediately
    after the winning span is an incomplete parse and is refused, matching the
    ten locales where the compound already returns ``None``.
    """
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    # the trailing run must abut the winning span (no consumed gap): the scope
    # was trying to bind to the reading that just won.
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    rest = trailing[i:]
    # exactly one residual scope noun, optionally introduced by a connector
    # ("do ano"/"do mês") or standing on its own genitive ("roku"/"miesiąca").
    return len(rest) == 1 and _is_scope_noun(rest[0].text, spec)


def _stranded_ordinal_scope_veto(tokens, consumed, spec):
    """Whether the winning reading strands a trailing ``of? article? ORD
    SCOPE_UNIT`` tail it could not bind -- "the weekend of the 5th month",
    "the last weekend of the 13th month".

    ``weekend_of_month`` only binds a NAMED month (its ``MONTH`` slot); it has
    no order for an ORDINAL month number ("the 5th month"), so that shape is
    not a supported composition (see ``weekend_of_month``'s grammar comment --
    wiring the ``scoped_ordinal`` ordinal-month machinery into a weekend scope
    would need new grammar, not a small extension).  With no full-span match,
    the bare ``weekend_ref``/``rel_span_weekend`` reading wins on "weekend"
    alone and strands "of the 5th/13th month" -- an anchor-relative weekend
    with the intended scope silently dropped, exactly the leak this veto
    closes by refusing outright rather than surfacing the truncated span.

    Mirrors :func:`_trailing_scope_veto`'s shape but the residual STARTS WITH
    two tokens (an ordinal numeral then a scope noun) instead of being one
    bare scope noun, so it needs its own check rather than a shared one. The
    tail may carry arbitrary text AFTER those two tokens (a year, "next
    year", a trailing clause) -- the shape only needs to be a *prefix* of the
    stranded tail, since any of those trailers still means the ordinal-scope
    composition was intended but unsupported.
    """
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    rest = trailing[i:]
    return (len(rest) >= 2 and rest[0].is_number and (rest[0].value or 0) >= 1
            and _is_scope_noun(rest[1].text, spec))


def _stranded_compound_ordinal_veto(tokens, match, spec) -> bool:
    """Whether a century/millennium ``scoped_ordinal`` reading strands, right
    beside its ``ORD``/``SORD`` slot, a token this match did not consume --
    "abad kedua puluh" (Indonesian "twentieth" = kedua "second" + puluh
    "tens", century read as 2 with "puluh" stranded), "on dokuzuncu yuzyil"
    (Turkish "nineteenth" = on "ten" + dokuzuncu "ninth", century read as 9
    with the leading "on" stranded), "qarn bist o yekom" (Persian
    "twenty-first" = bist "twenty" + o "and" + yekom "first", century read
    as 20 with "o yekom" stranded).

    The per-locale number-word fold (``numfold*.py``) folds a bare digit run
    and, where a pronouncer exists, a SINGLE spelled-ordinal token -- it does
    not compose a multi-word spelled ordinal ("twentieth" = tens-word +
    ones-ordinal).  The matcher's ``ORD``/``SORD`` slot only requires
    ``token.is_number`` (see ``matcher.py``), so it happily binds whichever
    lone digit the fold produced, and the rest of the numeral is left beside
    it rather than inside the remainder where a human would notice the
    reading is wrong -- "the 2nd century" silently answered for "the
    twentieth century" is the one outcome this project refuses, more so
    than an honest "unsupported."

    Detected structurally, the same shape as
    :func:`_stranded_ordinal_scope_veto`/:func:`_stranded_fraction_prefix_veto`:
    a token immediately adjacent to ``ORD`` (on EITHER side -- leading for a
    prefix "ORD SCOPE_UNIT" order, trailing for a postposed "CMUNIT/
    SCOPE_UNIT ORD" order) that this match did not itself consume means a
    fragment of the same written numeral was left dangling next to the
    ordinal slot.  Refuses outright (the honest-None policy) rather than
    teach the fold to compose these compounds -- a separate, larger piece of
    work; a legitimate unrelated trailing clause is not adjacent without a
    connector/marker of its own, so this does not fire on it.
    """
    ord_tok = match.slots.get("ORD") or match.slots.get("SORD")
    scope_tok = match.slots.get("SCOPE_UNIT") or match.slots.get("CMUNIT")
    if ord_tok is None or scope_tok is None:
        return False
    if spec.scope_units.get(scope_tok.text) not in ("century", "millennium"):
        return False
    consumed_idx = set(range(*match.span))
    by_index = {t.index: t for t in tokens}
    for neighbor_idx in (ord_tok.index - 1, ord_tok.index + 1):
        neighbor = by_index.get(neighbor_idx)
        if neighbor is not None and neighbor_idx not in consumed_idx:
            return True
    return False


def _stranded_explicit_anchor_veto(tokens, consumed, text, spec, anchor):
    """Whether the winning reading strands a trailing ``from <date>`` explicit
    anchor it could not bind -- "the next 2 quarters from 500 BC".

    ``rel_span_quarter``/``rel_span``/``rel_period`` are always anchored to
    the CALL anchor (today) -- they carry no "from <explicit date>" order, so
    a trailing "from <date>" naming a DIFFERENT anchor is not a supported
    composition (that would need ``rel_span``'s calendar-aligned counting to
    accept an arbitrary start date, a bigger change than the marker fix that
    lets "from" double as an "after"-synonym for the offset-WITH-reference
    shape -- see ``apply_anchored_offset``). With no full-span match, the
    present-anchored reading wins alone and strands "from <date>" -- a
    silently wrong present-day span with the intended anchor dropped. Refuses
    outright rather than surfacing the truncated span, the same honest-None
    policy as :func:`_trailing_scope_veto`/:func:`_stranded_ordinal_scope_veto`.
    """
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    from_surfaces = spec.connectors.get("from", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    if i >= len(trailing) or trailing[i].text not in from_surfaces:
        return False
    i += 1
    rest = trailing[i:]
    if not rest:
        return False
    cs, ce = rest[0].char_start, rest[-1].char_end
    if cs is None or ce is None:
        return False
    frag = text[cs:ce]
    return extract_timespan(frag, spec.lang, anchor) is not None


def _stranded_fraction_prefix_veto(tokens, consumed, spec):
    """Whether the winning reading strands a LEADING ``article? NUM
    FRACTION_WORD of?`` prefix it could not bind -- "first half of leap
    february 2028", "third quarter of somewhat march".

    ``half_period``'s MONTH order / ``quarter_of_month`` (see
    ``base_grammar.py``) bind ``of? MONTH`` directly adjacent -- no order
    tolerates a word interposed between "of" and the month name.  #658 closed
    the ADJACENT stranding ("first half of february" winning the bare month
    alone); an interposed word ("first half of LEAP february 2028") reopens
    the exact same leak from a different angle -- neither ``half_period`` nor
    ``quarter_of_month`` matches, so the bare ``calendar_date`` reading wins
    on "february 2028" alone and strands "first half of leap" ahead of it, a
    silently wrong (too-wide) answer.

    Mirrors :func:`_stranded_ordinal_scope_veto`'s prefix-tolerant shape
    (#651) but on the LEADING side of the winning span rather than the
    trailing one: the run of unconsumed tokens immediately BEFORE the winner
    (no consumed gap) only needs to *begin* with ``article? NUM
    FRACTION_WORD of?`` -- any further filler words ("leap") before the
    winning span are tolerated, since they still mean the ordinal-fraction
    composition was intended but unsupported.  Refuses outright rather than
    surfacing the truncated span, don't try to understand "leap" -- refusal
    beats silent-wide.
    """
    if not consumed:
        return False
    first = min(consumed)
    if first == 0:
        return False
    i = first - 1
    while i >= 0 and tokens[i].index not in consumed:
        i -= 1
    lead = [t for t in tokens[i + 1:first]]
    if not lead:
        return False
    article_surfaces = spec.connectors.get("article", frozenset())
    j = 0
    while j < len(lead) and lead[j].text in article_surfaces:
        j += 1
    if j >= len(lead) or not (lead[j].is_number and (lead[j].value or 0) >= 1):
        return False
    j += 1
    fraction_words = (set(spec.connectors.get("half", ()))
                      | set(spec.connectors.get("quarter_word", ())))
    if j >= len(lead) or lead[j].text not in fraction_words:
        return False
    j += 1
    # a trailing "of?" is optional -- some locales' month-fraction surface is
    # connector-less ("erste Hälfte Februar") -- but any presence of it here
    # is consumed as part of the recognised prefix, not counted as filler.
    of_surfaces = spec.connectors.get("of", frozenset())
    if j < len(lead) and lead[j].text in of_surfaces:
        j += 1
    return True


def _new_year_definite_article_veto(tokens, match, spec) -> bool:
    """True when a bare ``new_year_ref`` match is immediately preceded by the
    definite article ("the new year", "in the new year").

    Bare "new year" is New Year's Day; the DEFINITE-article form is the
    ambiguous "coming year" period, NOT the holiday, so it must not resolve to
    Jan 1.  The ``new_year_ref`` order carries no ``article`` slot, so "the" is
    never folded into the match -- this veto drops the reading whose left
    neighbour is the definite article, in BOTH public APIs, keeping them in
    agreement (both return the un-holiday reading -> None here).

    An EXPLICIT year ("the new year 2027") is not ambiguous at all -- there is
    only one Jan 1 named "2027", holiday or period reading agree on the same
    date -- so a bound ``YEARANY`` slot survives the veto same as "the hebrew
    new year 5786" already does (that construction carries no such veto).
    Bare "the new year" (no year number) keeps the ambiguous-period veto.
    """
    if match.construction != "new_year_ref":
        return False
    if "YEARANY" in match.slots:
        return False
    start = match.span[0]
    if start == 0:
        return False
    articles = spec.connectors.get("article", frozenset())
    return tokens[start - 1].text.lower() in articles


def _bare_be_trailing_veto(tokens, match, spec) -> bool:
    """True when a bare-"BE" Buddhist-Era match ("2560 BE") is followed by more
    tokens -- i.e. "be" is really the common English verb, not the abbreviation.

    "be" is an extremely common word and the tokenizer lower-cases surfaces, so
    a plain NUM-adjacency guard (enough for "bc"/"bp") would misread ordinary
    text: "in 2020 be ready" -> Buddhist Era 2020 (1477 CE).  The BE
    abbreviation is a clause-final postfix on the year ("2560 BE"), whereas the
    verb "be" leads into a continuation ("... be ready").  Restricting the bare
    abbreviation to end-of-clause (nothing trailing) keeps "2560 BE" while
    refusing the verb collision -- a clean miss on the rarer "2560 BE was ..."
    is strictly better than a silent-wrong on everyday "... be ...".  The
    spelled "Buddhist Era 2560" surface carries no such restriction.

    An explicit year-word cue leading the match ("the year 2560 BE") already
    disambiguates -- "year" cannot itself lead into the English verb "be", so
    trailing tokens after such a cued match are never the verb collision, and
    the veto must not fire there ("the year 2560 BE or so" stays the era).
    """
    if match.construction != "era_buddhist_be":
        return False
    year_words = spec.connectors.get("year_word", frozenset())
    start, end = match.span
    if any(tok.text in year_words for tok in tokens[start:end]):
        return False
    return end < len(tokens)


def _stray_capitalized_be_veto(tokens, match, spec) -> bool:
    """True for a ``year_ref`` match immediately followed by a capitalized,
    stray "BE" -- the token surface the tokenizer lower-cases into "be" but
    whose ``cap`` flag still marks it as written upper-case in the source.

    When :func:`_bare_be_trailing_veto` declines a bare "NUM BE" reading (no
    year-word cue, more text trailing), the plain ``year_ref`` candidate for
    that same NUM is still in the running and, being un-vetoed, wins the
    overlap contest -- turning "2560 BE or so" into a confidently WRONG plain
    year 2560 (543 years off) with "BE" stranded in the remainder.  An
    ordinary verb "be" ("2020 be ready") is written lower-case and must keep
    binding the plain year as today; only the upper-case abbreviation surface
    is suspicious enough to withhold a confident year and prefer a clean miss.
    """
    if match.construction != "year_ref":
        return False
    end = match.span[1]
    return end < len(tokens) and tokens[end].text == "be" and tokens[end].cap


def _stray_capitalized_am_veto(tokens, match, spec) -> bool:
    """True for a ``year_ref`` match immediately followed by a capitalized,
    stray "AM" -- the Anno Mundi abbreviation the tokenizer lower-cases into
    the same surface as the meridiem marker, but whose ``cap`` flag still
    marks it as written upper-case in the source.

    A ``year_ref`` order lets an explicit "year" word license
    a below-window (< 1000, ``SMALLYEAR``) bare number ("in year 5") so it is
    never silently stranded on the "in a year" relative reading.  That same
    order also now claims the leading "in the year 1" of "in the year 1 AM",
    stranding the capitalized "AM" instead of leaving the whole phrase for the
    (BCE, out-of-range, correctly declining) Anno Mundi era reading.

    Scoped to the ``SMALLYEAR`` slot only: a ``GYEAR`` (>= 1000) match
    stranding a trailing "AM"/"BE"/etc is long-standing, pinned behaviour
    ("in the year 5780 AM" -> plain year 5780, cosmetic remainder) and must
    stay untouched -- only the new below-window reading is suspicious enough
    to withhold. A lower-case "am" is the ordinary meridiem marker and must
    keep composing with a plain year+clock reading as before; only the
    upper-case abbreviation is suspicious enough to withhold the confident
    small-year reading and prefer a clean miss -- the same asymmetry
    :func:`_stray_capitalized_be_veto` already applies to the Buddhist Era
    "BE" collision.
    """
    if match.construction != "year_ref" or "SMALLYEAR" not in match.slots:
        return False
    end = match.span[1]
    return end < len(tokens) and tokens[end].text == "am" and tokens[end].cap


def _stranded_year_veto(tokens, match, spec) -> bool:
    """True for a yearless 29 February whose utterance names a year the
    construction did not bind -- "the 29th of February this year".

    29 February is the one day-and-month that does not occur every year, so
    resolving it without a year walks forward to a year that HAS it.  That
    walk can cross the year the speaker actually said: where a locale's date
    order does not reach a trailing year, "this year" or a trailing "de 2019"
    is left unbound and the answer is 2020 with the real year stranded in the
    remainder -- the silent-wrong shape the ERA guard in
    ``_resolve_calendar_date`` refuses for the same reason.  Declining leaves
    the speaker's own year visible instead of overridden.

    Every other day-and-month occurs in every year, so its roll never skips
    past a named one and its reading is left exactly as it was.

    Only the immediate tail is read: a four-digit year, alone or behind one
    glue word, and a rel-marked year word ("this year", "next year").  A year
    further away belongs to another clause ("29 february, and I moved in
    2019") and is none of this construction's business.
    """
    if match.construction != "calendar_date":
        return False
    day = match.slots.get("DAY")
    month = match.slots.get("MONTH")
    if day is None or month is None or "YEAR" in match.slots:
        return False
    if (spec.months.get(month.text), int(day.value)) != (2, 29):
        return False
    tail = tokens[match.span[1]:match.span[1] + 3]
    for skipped, tok in enumerate(tail[:2]):
        if tok.is_number:
            return (skipped == 0 or not tail[0].is_number) \
                and len(tok.raw.strip(".")) == 4 and tok.raw.strip(".").isdigit()
    if len(tail) >= 2:
        first, second = tail[0].text, tail[1].text
        if (first in spec.rel_markers and spec.units.get(second) == "year") \
                or (spec.units.get(first) == "year"
                    and second in spec.rel_markers):
            return True
    return False


def _stray_year_zero_veto(tokens, match, spec) -> bool:
    """True for a ``relative_offset`` "year" match immediately followed by a
    bare "0" -- e.g. "in year 0".

    ``SMALLYEAR`` (the #663 fix for "in year 5") deliberately refuses a
    raw "0" (``matcher.py``'s ``SMALLYEAR`` branch: ``raw[0] != '0'``) because
    bare "year 0" carries no astronomical-year-0 binding -- it already
    resolves to ``None``. Without this veto, the #663 fix's own carve-out
    reopens the original hole for N=0 only: "in year" alone still
    matches the plain relative-offset grammar ("in a year", +1y from the
    anchor) and "0" is left stranded, unconsumed, in the remainder -- the
    exact silent-wrong #663 was written to close for every OTHER N. Refusing
    the relative reading here keeps "in year 0" declining to ``None``,
    consistent with the pinned bare "year 0" -> ``None``, rather than
    inventing a binding the bare surface doesn't have.
    """
    if match.construction != "relative_offset":
        return False
    unit = match.slots.get("UNIT")
    if unit is None or spec.units.get(unit.text) != "year":
        return False
    end = match.span[1]
    return (end < len(tokens) and tokens[end].is_number
            and tokens[end].raw.rstrip(".") == "0")


#: Scandinavian month surfaces that collide with the "jul" spelling of
#: Christmas: Danish, Swedish, Norwegian Bokmal and Nynorsk all name the
#: month "juli" but also list the bare abbreviation "jul" in their MONTH
#: vocab (needed for in-context abbreviated dates like "15. jul. 2026" / "jul
#: 2026"). Standing alone, "jul" overwhelmingly means Christmas in all four
#: languages -- see :func:`_month_holiday_collision_veto`.
_MONTH_HOLIDAY_COLLISIONS = {
    "da": frozenset({"jul"}),
    "sv": frozenset({"jul"}),
    "nb": frozenset({"jul"}),
    "nn": frozenset({"jul"}),
}


def _month_holiday_collision_veto(tokens, match, spec) -> bool:
    """True for a BARE, single-token ``calendar_date`` MONTH match whose
    surface is one of :data:`_MONTH_HOLIDAY_COLLISIONS` for this language
    (Scandinavian "jul").

    "jul" is Danish/Swedish/Norwegian for Christmas; it is only listed as a
    MONTH surface (alongside the real month word "juli") so an in-context
    abbreviated date still resolves as July: "15. jul. 2026" binds a DAY,
    "jul 2026" binds a YEAR, and both keep their longer span regardless of
    this veto (a DAY- or YEAR-bound match is left untouched, and would win
    the overlap contest over the equal- or shorter-length holiday_ref reading
    anyway).  A BARE "jul" -- no day, no year, just the one token -- binds
    neither, so this veto drops the calendar_date candidate and lets the
    equal-length holiday_ref reading for the same token (spec.holidays maps
    "jul" -> "christmas") win the overlap contest instead.  Silently reading
    bare "jul" as the whole month of July, rather than Christmas Day, is the
    defect this veto closes.
    """
    if match.construction != "calendar_date":
        return False
    if match.length != 1:
        return False
    if "DAY" in match.slots or "YEAR" in match.slots:
        return False
    collisions = _MONTH_HOLIDAY_COLLISIONS.get(spec.lang)
    if not collisions:
        return False
    return tokens[match.span[0]].text in collisions


def _relday_daypart_homograph_veto(tokens, match, spec) -> bool:
    """True for a ``daypart_ref`` match whose ``DAYPART`` token is ALSO a
    ``DAY_WORD`` surface (Spanish/Galician "mañana" is both "tomorrow" and
    "morning") when the match is immediately preceded by a directional
    "before"/"after" marker ("antes"/"después").

    "antes de mañana" is unambiguously "before tomorrow", never "before [in]
    the morning" -- Spanish has no such reading of "antes de" + a bare
    daypart.  Without this veto, the matcher's own longest-span rule always
    prefers the 2-token ``daypart_ref`` reading ("de mañana" via the "of
    DAYPART" order, ``marker_of.voc`` binding "de") over the 1-token bare
    ``named_day`` reading of "mañana" alone, so "mañana" is read as "the
    morning" and the whole reference silently becomes a daypart band on
    TODAY -- stranding "antes"/the offset's own magnitude in the remainder.
    Portuguese/pt has no such collision ("amanhã" tomorrow vs
    "manhã" morning are different words), so this veto is a no-op there and
    everywhere the DAYPART surface does not double as a DAY_WORD.
    """
    if match.construction != "daypart_ref":
        return False
    dp_tok = match.slots.get("DAYPART")
    if dp_tok is None or dp_tok.text not in spec.named_days:
        return False
    b = match.span[0]
    if b == 0:
        return False
    dir_markers = (spec.connectors.get("before", frozenset())
                   | spec.connectors.get("after", frozenset())
                   | spec.connectors.get("offset_after", frozenset()))
    return tokens[b - 1].text in dir_markers


def _participle_season_veto(tokens, match, spec) -> bool:
    """True for a match that opens on a season word directly behind a form of
    the auxiliary listed in ``marker_participle_aux.voc``.

    French "été" is the season and the past participle of "être": "il a été
    malade le 15 mai" says nothing about summer.  The participle follows a form
    of "avoir", and the season never does, so the reading is dropped there and
    the date beside it stays.  One adverb from ``marker_participle_adverb.voc``
    can stand between them: "a toujours été".  A language with no such file
    is untouched.
    """
    start = match.span[0]
    if start == 0 or tokens[start].text not in spec.seasons:
        return False
    aux = spec.connectors.get("participle_aux", frozenset())
    if tokens[start - 1].text in aux:
        return True
    return (start > 1 and tokens[start - 2].text in aux
            and tokens[start - 1].text in spec.connectors.get("participle_adverb", ()))


def _every_season_veto(tokens, match, spec) -> bool:
    """True for a bare season directly after a word in ``marker_every.voc``.

    "ogni inverno" and "cada estiu" repeat each year and name no single
    season.  A season with a year or a relative marker keeps its reading.
    """
    if match.construction != "season_ref" or set(match.slots) != {"SEASON"}:
        return False
    b = match.span[0]
    return (b > 0 and tokens[b].text in spec.seasons
            and not tokens[b].break_before
            and tokens[b - 1].text in spec.connectors.get("every", ()))


def _season_modifier_veto(tokens, match, spec) -> bool:
    """True for a bare season that modifies a noun: "concert d'été", and for
    a bare part of the day after a word of ``marker_modifier_of.voc``:
    "une infirmière de nuit".

    The season stands after a word of ``marker_of.voc`` that follows a noun
    with a determiner ("son concert d'été", "il cameriere d'estate").  The
    phrase names a kind of event, not a time, so the season gives no reading
    and cannot outrank the offset or date beside it.  A year or a relative
    marker after the season ("le festival d'été 2018") makes the match more
    than a bare season, and a noun that is a unit of time ("le premier jour
    d'été") or a part of a period from ``marker_period_part.voc`` ("hele
    resten af sommeren") stays a frame.
    """
    b, e = match.span
    if match.construction == "season_ref" and set(match.slots) == {"SEASON"}:
        words, links = spec.seasons, spec.connectors.get("of", ())
    elif match.construction == "daypart_ref" and e - b == 1:
        words, links = spec.dayparts, spec.connectors.get("modifier_of", ())
    else:
        return False
    if (b < 3 or tokens[b].text not in words or tokens[b].break_before
            or tokens[b - 1].text not in links):
        return False
    noun = tokens[b - 2]
    determiners = (spec.connectors.get("article", frozenset())
                   | spec.connectors.get("determiner", frozenset()))
    return (not noun.break_before and tokens[b - 3].text in determiners
            and noun.text not in spec.units
            and noun.text not in spec.connectors.get("period_part", ())
            and noun.text not in spec.dayparts
            and noun.text not in spec.weekdays)


def _concessive_season_veto(tokens, match, spec) -> bool:
    """True for a bare season governed by a concessive focus particle.

    "même en plein été" and "even in midsummer" say the season is the
    unlikely case, not a point in time.  The particle (``marker_concessive.voc``)
    must precede the season directly, with only prepositions, articles and the
    intensifiers of ``marker_concessive_lead.voc`` between, and must not follow
    a word of ``marker_concessive_not_after.voc`` ("quand même" is "anyway").
    A clause opener (``marker_concessive_clause.voc``: "ook al", "चाहे") governs
    every season word up to the next punctuation or line break.  A season with
    a year or a relative marker ("even this summer") keeps its reading.
    """
    if match.construction != "season_ref" or set(match.slots) != {"SEASON"}:
        return False
    b = match.span[0]
    if not any(t.text in spec.seasons for t in tokens[b:match.span[1]]):
        return False
    c = spec.connectors
    particles = c.get("concessive", ())
    openers = c.get("concessive_clause", ())
    lead = (c.get("concessive_lead", frozenset()) | c.get("in", frozenset())
            | c.get("during", frozenset()) | c.get("article", frozenset())
            | c.get("of", frozenset()))
    k = b
    while k > 0 and not tokens[k].break_before:
        n = _phrase_len_before(tokens, k, particles)
        if n:
            return not _phrase_len_before(tokens, k - n,
                                          c.get("concessive_not_after", ()))
        if tokens[k - 1].text not in lead:
            break
        k -= 1
    k = b
    while k > 0 and not tokens[k].break_before:
        if _phrase_len_before(tokens, k, openers):
            return True
        if not tokens[k].one_space_before:
            break
        k -= 1
    return False


def _phrase_len_before(tokens, k, phrases) -> int:
    """Word count of the phrase in ``phrases`` that ends just before token
    ``k``, or 0."""
    for phrase in phrases:
        words = phrase.split()
        if k >= len(words) and [t.text for t in tokens[k - len(words):k]] == words:
            return len(words)
    return 0


def _num_preamble_named_day_idiom_veto(tokens, match, spec) -> bool:
    """True for a ``named_day_after``/``named_day_before`` match immediately
    preceded by a NUMBER token ("two days after tomorrow", "3 days before
    yesterday", "deux jours après demain").

    The idiom's own grammar order ("DAYUNIT after/before DAY_WORD", see
    ``base_grammar.BASE_GRAMMAR``) has no ``NUM`` slot -- it is a fixed
    +-1-day idiom ("the day after tomorrow" == tomorrow+1 == anchor+2, a
    lexicalised whole, not "N days after"). Left unvetoed, the idiom's
    longer span still wins the overlap contest against the generic offset
    reading even when a numeral heads the phrase, so the numeral is
    stranded in the remainder and the idiom's fixed +-1 answers instead of
    the numeral-scaled one ("two days after tomorrow" resolved to
    tomorrow+1 instead of tomorrow+2, with "two" stranded).

    Vetoing here makes the matcher fall back to the bare ``named_day`` match
    for the ``DAY_WORD`` alone, leaving "N days after"/"N days before"
    completely unconsumed as a pre-amble -- exactly the shape the generic
    anchored-offset composition pass (``apply_anchored_offset``) already
    knows how to fold onto a resolved date reference ("two weeks after
    easter"). That is the same path Spanish and other locales whose
    "after"/"before" idiom takes an intervening preposition ("despues DE
    mañana") already take -- the idiom's own order never matches there
    (the preposition breaks the required contiguous order), so the numeral
    always composes correctly through the generic pass. This veto makes
    en/fr/de (and any other locale with a bare-contiguous idiom order) take
    the identical route whenever a numeral is present.
    """
    if match.construction not in ("named_day_after", "named_day_before"):
        return False
    b = match.span[0]
    if b == 0:
        return False
    return tokens[b - 1].is_number


def _subday_named_day_idiom_veto(match, spec) -> bool:
    """True for a ``named_day_span_idiom`` match whose unit is sub-day
    ("an hour today").

    The idiom shifts a named day by whole days, so its resolver declines a
    sub-day unit.  Left unvetoed, the idiom still wins the overlap contest
    against the general offset reading, the resolver then drops it, and
    "in an hour today" loses both the offset and the day.  Vetoing it lets
    the matcher read "in an hour" and "today" as two references, which
    :func:`_compose` joins.
    """
    if match.construction != "named_day_span_idiom":
        return False
    return spec.units.get(match.slots["UNIT"].text) in _SUBDAY_OFFSET_UNITS


def _skip_one_idiom_veto(tokens, match, spec) -> bool:
    """True for an "after next" / "before last" idiom whose marker modifies
    the word after it: in "the day after next summer" the idiom would read
    "the day after next" and strand "summer".  Without it, "next summer"
    reads as the reference and "the day after" as the offset."""
    return (match.construction in ("after_next", "before_last")
            and marker_names_a_reference(tokens, match.span[1] - 1, spec))


def _cued_day_veto(tokens, match, spec) -> bool:
    """True for a match that holds a ``named_day_cued_<off>.voc`` surface with
    no cue word directly beside it.

    pl "dzisiejszy", el "σημερινός" and es "hodierno" mean "today's" and,
    more often, "present-day" ("dzisiejsza młodzież").  The day sense needs a
    cue: the next word is a unit, a daypart or a word of
    ``marker_cued_day_cue.voc`` ("dzisiejszy dzień", "dzisiejsze spotkanie"),
    or the word before is a word of ``marker_cued_day_cue_before.voc`` or a
    unit, for a locale that ships that file ("la sesión hodierna").
    """
    words = spec.connectors.get("cued_day")
    if not words:
        return False
    after = spec.connectors.get("cued_day_cue", frozenset())
    before = spec.connectors.get("cued_day_cue_before", frozenset())
    b, e = match.span
    for i in range(b, e):
        if tokens[i].text not in words:
            continue
        if i + 1 < len(tokens):
            nxt = tokens[i + 1].text
            if (nxt in after or nxt in spec.units or nxt in spec.singular_units
                    or nxt in spec.dayparts):
                continue
        if before and i > 0:
            prev = tokens[i - 1].text
            if prev in before or prev in spec.units or prev in spec.singular_units:
                continue
        return True
    return False


def _homograph_veto(tokens, match, spec) -> bool:
    """True for a match made only of surfaces in ``marker_homograph.voc`` with
    no time cue beside it.

    Some date words are homographs of a more frequent word: pt "verão" is
    also "they will see", sv "vår" is also "our".  Alone, such a word takes
    its frequent sense.  A cue keeps the date sense: a connector right before
    it (a preposition, a demonstrative, an article), a relative marker right
    after it ("vara trecută"), a word from ``marker_homograph_cue.voc`` on
    either side (Kabyle "deg tafsut", "lḥedd-agi"), a daypart right after it
    ("lḥedd ṣṣbeḥ"), a day word, weekday, month or word of
    ``marker_landmark_cue.voc`` right before a clock landmark (da "i morgen
    middag", "ved middag"), or a number on either side.  A cue that the match
    consumes ("no verão", "verão de 2027") makes a longer match, which this
    veto leaves alone.  A word that is the whole input keeps the date sense.
    """
    words = spec.connectors.get("homograph")
    if not words:
        return False
    b, e = match.span
    if e - b == len(tokens) or any(t.text not in words for t in tokens[b:e]):
        return False
    if b > 0:
        prev = tokens[b - 1]
        if prev.is_number or any(prev.text in v for k, v in spec.connectors.items()
                                 if k not in ("homograph", "landmark_cue")
                                 and not k.startswith("cued_day")):
            return False
        if all(t.text in spec.clock_landmarks for t in tokens[b:e]):
            if (prev.text in spec.named_days or prev.text in spec.weekdays
                    or prev.text in spec.months):
                return False
            # a daypart before the cue names another part of the day ("i
            # aften ved middag" is the evening)
            if (prev.text in spec.connectors.get("landmark_cue", ())
                    and not (b > 1 and tokens[b - 2].text in spec.dayparts)):
                return False
    if e < len(tokens):
        nxt = tokens[e]
        if (nxt.is_number or nxt.text in spec.rel_markers
                or nxt.text in spec.dayparts
                or nxt.text in spec.connectors.get("homograph_cue", ())):
            return False
    return True


def _indefinite_frame_veto(tokens, match, spec) -> bool:
    """True for a reading inside a frame that an indefinite article opens.

    "Numa manhã de inverno", "una mattina d'inverno" and "op een koude
    ochtend in de herfst" set a scene and name no date.  The frame is an
    article from ``marker_frame_indef.voc`` (or the spelled numeral 1 that
    the tokenizer folds it into), at most one adjective, and a word from
    ``marker_frame_noun.voc``.  The veto drops the
    daypart itself, the article read as a clock hour ("uma manhã" as 1 am),
    the article read as an ordinal ("um dia útil" as day 1), and a bare
    season or month glued to the frame by "of" or "in".  A number or a
    relative marker in the reading keeps it, and so does a relative day or a
    weekday between the article and the noun ("j'en ai un demain matin").  A language with no such file is
    untouched.
    """
    articles = spec.connectors.get("frame_indef")
    if not articles:
        return False
    heads = spec.connectors.get("frame_noun", frozenset())
    glue = spec.connectors.get("of", frozenset()) | spec.connectors.get("in", frozenset())
    b, e = match.span
    c = match.construction

    def article(t):
        spelled = t.char_start is not None and t.char_end - t.char_start != len(t.raw)
        return t.raw.lower() in articles or (t.value == 1 and spelled)

    def frame_head(i):
        if not (0 <= i < len(tokens)) or tokens[i].text not in heads:
            return False
        for j in (i - 1, i - 2):
            if j < 0:
                return False
            if article(tokens[j]):
                return True
            if (tokens[j].is_number or tokens[j].text in glue
                    or tokens[j].text in spec.named_days
                    or tokens[j].text in spec.weekdays
                    or tokens[j].text in spec.rel_markers):
                return False
        return False

    if c == "daypart_ref" and e - b == 1:
        return frame_head(b)
    # a head that is also a day word ("una mañana"): only the article
    # directly before it, since "una cita mañana" is tomorrow
    if c == "named_day" and e - b == 1:
        return (b > 0 and tokens[b].text in heads and article(tokens[b - 1])
                and not tokens[b].break_before)
    if c in ("clock_time", "scoped_ordinal") and e - b == 2:
        return article(tokens[b]) and frame_head(b + 1)
    if c in ("season_ref", "calendar_date"):
        if c == "calendar_date" and set(match.slots) != {"MONTH"}:
            return False
        if any(t.is_number or t.text in spec.rel_markers for t in tokens[b:e]):
            return False
        # back over the glue and its article ("in de", "de", "d"), then over
        # at most one adjective after the head ("manhã fria de inverno")
        skip = glue | spec.connectors.get("article", frozenset())
        i, glued = b, False
        while i < e and tokens[i].text in skip:
            glued, i = glued or tokens[i].text in glue, i + 1
        i = b - 1
        while i >= 0 and b - i <= 2 and tokens[i].text in skip:
            glued, i = glued or tokens[i].text in glue, i - 1
        return glued and (frame_head(i) or frame_head(i - 1))
    return False


def _clock_or_date_follows(tokens, i, spec) -> bool:
    """True when a number, or an "at"/"of" connector run that ends in a
    number or a month, starts at ``tokens[i]``: "Lunes a las 9", "Viernes
    3", "Lunes de marzo".  A clause break does not stop it, so "el tío
    Lunes. A las 9 vamos" keeps the date too."""
    links = spec.connectors.get("at", frozenset()) | spec.connectors.get("of", frozenset())
    j = i
    while j < len(tokens):
        t = tokens[j]
        if t.is_number or (j > i and t.text in spec.months):
            return True
        if t.text not in links or j - i >= 2:
            return False
        j += 1
    return False


def _name_cue_veto(tokens, match, spec) -> bool:
    """True for a one-word weekday or month reading written with a capital
    right after a proper-noun cue: a title from ``marker_name_title.voc``
    ("don Domingo") or a possessive from ``marker_name_possessive.voc`` and a
    noun from ``marker_name_relation.voc`` ("mi primo Julio").  A text in
    capitals has no such cue.  The cue and the name are one space apart.
    A clock or a date after the name keeps the date: "el tío Lunes a las 9".
    """
    titles = spec.connectors.get("name_title")
    b, e = match.span
    if not titles or e - b != 1 or b == 0:
        return False
    t = tokens[b]
    if (not t.cap or (t.text not in spec.weekdays and t.text not in spec.months)
            or all(w.cap for w in tokens if w.raw.isalpha())):
        return False
    if not tokens[b].one_space_before or _clock_or_date_follows(tokens, e, spec):
        return False
    prev = tokens[b - 1].text
    return prev in titles or (
        b >= 2 and prev in spec.connectors.get("name_relation", ())
        and tokens[b - 2].text in spec.connectors.get("name_possessive", ())
        and tokens[b - 1].one_space_before)


def _capital_name_veto(tokens, match, spec) -> bool:
    """True for a one-word month reading written with a capital
    inside a sentence, in a language that writes these words in lower case
    (one with ``marker_name_date_head.voc``): "Parce, Julio me dijo", "la
    surface de Mars".  A connector other than "of" before the word keeps the
    date ("en Julio", "depuis Mars").  So does "of" after a connector or a
    word of the file ("antes de Julio", "au mois de Mars").  A text in
    capitals has no such cue.
    """
    heads = spec.connectors.get("name_date_head")
    b, e = match.span
    if not heads or e - b != 1 or b == 0:
        return False
    t = tokens[b]
    if (not t.cap or t.sentence_break_before
            or t.text not in spec.months
            or all(w.cap for w in tokens if w.raw.isalpha())
            or _clock_or_date_follows(tokens, e, spec)):
        return False

    def date_word(w):
        return (w.is_number or w.text in spec.rel_markers or w.text in heads
                or any(w.text in words for kind, words in spec.connectors.items()
                       if kind != "of" and not kind.startswith("name_")))

    prev = tokens[b - 1]
    if prev.text in spec.connectors.get("of", ()):
        return b < 2 or not date_word(tokens[b - 2])
    return not date_word(prev)


def _noun_homograph_veto(tokens, match, spec) -> bool:
    """True for a one-word reading of a word in ``marker_noun_homograph.voc``
    right after a word in ``marker_noun_determiner.voc``.

    Portuguese "mar" is the abbreviation of "março" and the noun "sea".  A
    month takes no article, so "o mar", "do mar" and "ao mar" are the sea.
    Dutch "morgen" is "tomorrow" and the land unit: "zijn morgen weiland".
    A word in ``marker_noun_homograph_capital.voc`` is the noun only with a
    capital and one ASCII space after the determiner: German "einen Morgen
    Wiese", but the adverb "ich brauche einen morgen" and the sentence start
    "ich hole meinen. Morgen um 10".  A folded article counts by its word: "einen Morgen" is a
    determiner, the numeral "um eins morgen" is not.
    """
    words = spec.connectors.get("noun_homograph")
    b, e = match.span
    if not words or e - b != 1 or b == 0 or tokens[b].text not in words:
        return False
    if tokens[b].text in spec.connectors.get("noun_homograph_capital", ()) and (
            not tokens[b].cap or not tokens[b].one_space_before
            or all(w.cap for w in tokens if w.raw.isalpha())):
        return False
    determiners = spec.connectors.get("noun_determiner", frozenset())
    prev = tokens[b - 1]
    return prev.text in determiners or prev.spelled in determiners


#: the reasons the caller of ``extract_timespan`` refuses
_refused: ContextVar[frozenset] = ContextVar("refused_reasons",
                                             default=frozenset())


#: ``(pieces, reasons, refused)`` of each reading with reasons that the
#: current :func:`~chronologia.extract.reading.read` met: the offsets of the
#: words it claims, its reasons, and whether ``refuse`` dropped it.  A range
#: takes the reasons of the readings its bounds keep from it.
_marks: ContextVar[Optional[list]] = ContextVar("reason_marks", default=None)


def _mark(tokens, consumed, reasons, refused=False) -> None:
    marks = _marks.get()
    if marks is not None and reasons:
        marks.append((consumed_pieces(tokens, consumed), frozenset(reasons),
                      refused))


def _composed_reasons(resolved, consumed) -> frozenset:
    """The reasons of every match in ``resolved`` that ``consumed`` covers."""
    return frozenset().union(*(m.reasons for m, _ in resolved
                               if consumed.issuperset(range(*m.span))))


def _refused_reason_veto(tokens, match, spec) -> bool:
    """True for a reading with a refused reason, and for any reading that
    takes part of the day, month or year run of a refused place name
    ("avenida 25 de abril de 1974"), so that no part of the name is read."""
    refused = _refused.get()
    if not refused:
        return False
    span = set(range(*match.span))
    if match.reasons & refused:
        _mark(tokens, span, match.reasons & refused, True)
        return True
    if Reason.LOCATION_NAME not in refused:
        return False
    of = spec.connectors.get("of", ())
    first = match.span[0]
    if not is_date_part(tokens[first], spec):
        return False
    while first > 0 and not tokens[first].break_before:
        if is_date_part(tokens[first - 1], spec):
            first -= 1
        elif (first > 1 and tokens[first - 1].text in of
                and is_date_part(tokens[first - 2], spec)):
            first -= 2
        else:
            break
    if follows_place_noun(tokens, first, spec):
        _mark(tokens, span, {Reason.LOCATION_NAME}, True)
        return True
    return False


def _reasons(tokens, match, spec) -> frozenset:
    """The reasons the neighbour tokens give ``match``."""
    return frozenset(reason for rule, reason in _REASON_RULES
                     if rule(tokens, match, spec))


def _with_reasons(tokens, match, spec):
    """``match`` with the reasons of :func:`_reasons` added."""
    if not _REASON_RULES:
        return match
    extra = _reasons(tokens, match, spec)
    return replace(match, reasons=match.reasons | extra) if extra else match


def _reason_flag(tokens, spec):
    """The ``flag`` of :meth:`ConstructionMatcher.match`; ``None`` when no
    rule can give a reason, so the matcher skips the pass."""
    if not _REASON_RULES:
        return None
    return lambda m: _with_reasons(tokens, m, spec)


def _candidate_veto(tokens, match, spec, endpoint=False) -> bool:
    """Combined pre-selection veto: readings whose surrounding context makes
    them the WRONG parse ("the new year" is the period not the holiday; a
    non-clause-final "be" is the verb not the era; a plain year stranding a
    capitalized "BE"/"AM" is a declined era, not a confident year; "in year"
    stranding a bare "0" is the original stranding hole reopened for the
    one value SMALLYEAR refuses; a bare Scandinavian "jul" is Christmas, not
    the month of July; Spanish/Galician "mañana" after "antes"/"después" is
    "tomorrow", not "[in] the morning").  Applied before the overlap contest
    so the shorter correct reading (a year_ref, a named_day, or nothing)
    survives.
    """
    return (_refused_reason_veto(tokens, match, spec)
            or _new_year_definite_article_veto(tokens, match, spec)
            or _bare_be_trailing_veto(tokens, match, spec)
            or _stray_capitalized_be_veto(tokens, match, spec)
            or _stray_capitalized_am_veto(tokens, match, spec)
            or _stray_year_zero_veto(tokens, match, spec)
            or _month_holiday_collision_veto(tokens, match, spec)
            or _relday_daypart_homograph_veto(tokens, match, spec)
            or _participle_season_veto(tokens, match, spec)
            or _every_season_veto(tokens, match, spec)
            or _season_modifier_veto(tokens, match, spec)
            or _concessive_season_veto(tokens, match, spec)
            or _cued_day_veto(tokens, match, spec)
            or (not endpoint and _homograph_veto(tokens, match, spec))
            or _num_preamble_named_day_idiom_veto(tokens, match, spec)
            or _subday_named_day_idiom_veto(match, spec)
            or _stranded_year_veto(tokens, match, spec)
            or _skip_one_idiom_veto(tokens, match, spec)
            or _part_marker_veto(tokens, match, spec)
            or _bare_holiday_modifier_veto(tokens, match, spec)
            or _indefinite_frame_veto(tokens, match, spec)
            or _noun_homograph_veto(tokens, match, spec))


#: connectors that mark the holiday next to them as a time ("on/at/during
#: christmas", Turkish postposed "noel'de").  ``holiday_cue`` holds the time
#: prepositions a locale has in no other connector ("pour noël").
_HOLIDAY_TIME_CONNECTORS = ("on", "at", "in", "during", "holiday_cue")
#: connectors that are a time cue only when they are not also the genitive
#: "of" (French "de" is both "from" and "of").
_HOLIDAY_BOUND_CONNECTORS = ("for_date", "before", "after", "until", "since",
                             "from", "to")


#: the most tokens a query that ends on a holiday name has ("when is easter")
_HOLIDAY_QUERY_TOKENS = 4


def _holiday_cues(spec):
    def union(names):
        return frozenset().union(*(spec.connectors.get(n, frozenset())
                                   for n in names))
    of = spec.connectors.get("of", frozenset())
    cues = (union(_HOLIDAY_TIME_CONNECTORS)
            | (union(_HOLIDAY_BOUND_CONNECTORS) - of)
            | frozenset(spec.rel_markers))
    return cues, of, union(("before", "after"))


#: the most tokens between a holiday name and a weekday-question phrase
#: after it ("christmas falls on which day of the week")
_HOLIDAY_QUESTION_GAP = 3


#: the most tokens between a holiday name and the article before a weekday
#: ("christmas is on a friday")
_HOLIDAY_SUBJECT_GAP = 2


def _habitual_holiday_veto(tokens, match, spec) -> bool:
    """True for a bare holiday name after a plain time preposition in a clause
    with a word of ``marker_habitual_adverb.voc``.

    "o bacalhau nunca falta na consoada" states a custom, not the date of the
    next Christmas Eve.  A name with a year, a demonstrative or an offset has
    more slots than HOLIDAY, or a word of "of" or a relative marker after it,
    and keeps its reading, as does a name after "para", an adverb followed by a word of
    ``marker_habitual_adverb_follow.voc`` ("nunca mais"), a clause with the
    adverb in another clause and an utterance with a number.
    """
    adverbs = spec.connectors.get("habitual_adverb")
    if not adverbs or match.construction != "holiday_ref" or set(match.slots) != {"HOLIDAY"}:
        return False
    cues = spec.connectors.get("on", frozenset()) | spec.connectors.get("in", frozenset())
    i = match.slots["HOLIDAY"].index - 1
    # "na consoada" is one cue word; "em a consoada" has an article after it
    if i >= 0 and tokens[i].text not in cues and tokens[i].text in spec.connectors.get("article", ()):
        i -= 1
    if i < 0 or tokens[i].text not in cues:
        return False
    # a number may be a clock time or a date that the clause then dates
    if any(c.isdigit() for t in tokens for c in t.text):
        return False
    first, last = match.span
    # "natal de 2018", "consoada deste ano": the year or relative word that
    # follows is composed onto the holiday
    if last < len(tokens) and (tokens[last].text in spec.connectors.get("of", ())
                               or tokens[last].text in spec.rel_markers):
        return False
    while first > 0 and not tokens[first].break_before:
        first -= 1
    while last < len(tokens) and not tokens[last].break_before:
        last += 1
    after = spec.connectors.get("habitual_adverb_follow", frozenset())
    return any(t.text in adverbs and not (k + 1 < len(tokens) and tokens[k + 1].text in after)
               for k, t in enumerate(tokens[first:last], first))


def _holiday_weekday_question(tokens, match, spec) -> bool:
    """Whether the holiday name is the subject of a question about its day:
    "is christmas on a saturday", "onko uudenvuodenaatto torstaina",
    "Weihnachten ist an einem Freitag".

    A weekday or a relative date word ("este año") follows the name in its
    clause, and the weekday stands just after the name, or an indefinite
    article stands before it.  A name inside an object ("play christmas music on
    friday") or after the weekday ("remind me on friday about christmas")
    stays a noun modifier.
    """
    start, end = match.span
    if _has_weekday_question_phrase(tokens, start, end, spec):
        return True
    for k in range(end, len(tokens)):
        if k > end and tokens[k].break_before:
            return False
        if not (tokens[k].text in spec.weekdays
                or (tokens[k].text in spec.rel_markers and k + 1 < len(tokens)
                    and tokens[k + 1].text in spec.units)):
            continue
        prev = tokens[k - 1]
        # "repas de noël vendredi": a name after "of" modifies a noun
        of = spec.connectors.get("of", frozenset())
        after_of = tokens[start].text in of or (
            start > 0 and tokens[start - 1].text in of)
        # the number fold reads Swedish "en torsdag" as "1 torsdag"
        # at most a verb and a preposition stand between the name and the
        # article: "the christmas party is on a friday" is about the party
        subject = k - 1 - end <= _HOLIDAY_SUBJECT_GAP
        return not after_of and (
            k == end
            or (subject and (prev.text in spec.connectors.get("indef", frozenset())
                             or (prev.is_number and prev.value == 1))))
    return False


def _has_weekday_question_phrase(tokens, start, end, spec) -> bool:
    """Whether a phrase that asks for a weekday ("what day of the week",
    "چه روزی از هفته") stands in the clause of the holiday name at
    tokens[start:end]."""
    texts = [t.text for t in tokens]
    question_words = spec.connectors.get("question_word", frozenset())
    for phrase in spec.connectors.get("weekday_question", ()):
        words = phrase.split()
        n = len(words)
        for i in range(len(texts) - n + 1):
            if texts[i:i + n] != words:
                continue
            # "what day of the week is christmas": a name before the phrase
            # ends its clause; after it, only a verb, a preposition and a question
            # word stand between ("christmas falls on which day"), never a noun
            # ("what day of the week is the christmas party").
            if i < start:
                if end < len(tokens) and not tokens[end].break_before:
                    continue
            elif i - end > _HOLIDAY_QUESTION_GAP:
                continue
            lo, hi = (i + n, start) if i < start else (end, i)
            if any(tokens[k].break_before for k in range(lo + 1, hi + 1)
                   if k < len(tokens)):
                continue
            # "any day of the week" states no question; a question word
            # must stand in the clause of the phrase.
            first, last = min(i, start), max(i + n, end)
            while first > 0 and not tokens[first].break_before:
                first -= 1
            while last < len(tokens) and not tokens[last].break_before:
                last += 1
            if any(texts[k] in question_words for k in range(first, last)):
                return True
    return False


def _is_day_month_name(name, spec) -> bool:
    """True for a holiday surface that is a day and a month ("25 de abril")."""
    words = name.split()
    return words[0].isdigit() and any(w in spec.months for w in words[1:])


def _year_follows(tokens, end, spec) -> bool:
    """True when a four-digit year stands at ``end``, or after one "of" word."""
    if end < len(tokens) and tokens[end].text in spec.connectors.get("of", ()):
        end += 1
    return (end < len(tokens) and tokens[end].is_number
            and len(tokens[end].text) == 4 and tokens[end].text.isdigit())


def _bare_holiday_modifier_veto(tokens, match, spec) -> bool:
    """True for a bare holiday name with no time cue next to it.

    A holiday name with no preposition of time, no relative marker and no
    year is a noun modifier, not a date: "the christmas spirit", "chanson
    de noël", "ovos de páscoa".  The cue stands just before the name, or
    before its article ("on the easter weekend"), or before an "of" that
    follows an offset word or a part of the day ("antes do natal", "le
    matin du 14 juillet"), or just after the name, for
    a locale with postpositions.  A name that ends a short query ("when
    is easter", "jul") with no "of" before it or stands before a part of the day ("christmas
    morning") is kept.
    A name made with a weekday or the word for
    day ("easter sunday", "dia de natal") names a day as a weekday does and
    needs no cue; so does a name that is a day and a month ("25 de abril")
    with a year after it, where it is a date; without a year it may be a
    street or a bridge.
    """
    if match.construction != "holiday_ref":
        return False
    if any(k != "HOLIDAY" for k in match.slots):
        return False
    if any(w in spec.weekdays or spec.units.get(w) == "day"
           for w in match.slots["HOLIDAY"].text.split()):
        return False
    if _holiday_weekday_question(tokens, match, spec):
        return False
    cues, of, offsets = _holiday_cues(spec)
    end = match.span[1]
    i = match.slots["HOLIDAY"].index - 1
    # "chanson de noël à la radio": a name after a genitive particle that
    # follows a content noun modifies that noun, so a cue after the name
    # belongs to the noun phrase
    if (i > 0 and tokens[i].text in spec.connectors.get("genitive", ())
            and tokens[i - 1].text
            in spec.connectors.get("holiday_noun_veto", ())):
        return True
    if (_is_day_month_name(match.slots["HOLIDAY"].text, spec)
            and _year_follows(tokens, end, spec)):
        return False
    if end == len(tokens):
        if (len(tokens) <= _HOLIDAY_QUERY_TOKENS
                and (i < 0 or tokens[i].text not in of)):
            return False
    elif (tokens[end].text in cues or tokens[end].text in spec.dayparts
          or tokens[end].text in spec.connectors.get("holiday_postcue", ())):
        return False
    # a range or recurrence endpoint is a slice whose connector ("from",
    # "antes") stands before it, outside the slice
    sliced = tokens[0].char_start > 0
    if i < 0:
        return not sliced
    prev = tokens[i].text
    if prev in cues:
        return False
    if i == 0:
        # "de navidad" is the bound a recurrence cut from "antes de navidad"
        return not (sliced or prev in of)
    before = tokens[i - 1].text
    if prev in spec.connectors.get("article", frozenset()):
        if before in cues:
            return False
    return not (prev in of and (before in offsets or before in spec.dayparts))


#: the "for <duration>" bound marker vocabulary, keyed by spec identity so a
#: repeat call for the same language does not recompile the alternation. The
#: WORDS come from ``spec.connectors["recur_for"]`` (``marker_recur_for.voc``)
#: -- the recurrence grammar's own "for" bound ("every monday for 3 weeks") --
#: reused here rather than adding a parallel marker family for the same word.
_FOR_PATTERN_CACHE = {}


def _for_marker_pattern(spec):
    key = id(spec)
    pat = _FOR_PATTERN_CACHE.get(key)
    if pat is None:
        # Each surface is matched as its WHOLE (possibly multi-word) phrase --
        # never split into individual words. Russian's marker is the
        # two-word "в течение" ("during"); flattening it to {"в", "течение"}
        # let the bare preposition "в" ("at"/"in", also the clock's own "в 9
        # часов" and any other leading "в") stand in for the whole marker:
        # "в следующий вторник вечером в 9
        # часов" (Tuesday evening at 9) had its leading, unrelated "в"
        # misread as the duration bound and swallowed the entire rest of the
        # sentence as a bogus 9-HOUR duration. Joining each surface's own
        # words with a literal space (not "\s+": a vocabulary surface is
        # exactly the words it lists, not an arbitrary-whitespace pattern)
        # keeps a multi-word marker atomic.
        surfaces = _conn_surfaces(spec, "recur_for", ("for",))
        alts = sorted({" ".join(re.escape(w) for w in tup)
                       for tup in surfaces if tup},
                      key=len, reverse=True)
        alt = "|".join(alts)
        pat = re.compile(rf"\b(?:{alt})\b", re.IGNORECASE)
        _FOR_PATTERN_CACHE[key] = pat
    return pat


def _extend_clock_for_duration(span, remainder, tokens, consumed, text, engine):
    """Extend a resolved PINPOINT clock-start span by a trailing bare
    "for <duration>": "next monday at 9am for 2 hours" ends at
    11:00, not a minute after 9am with "for 2 hours" stranded.

    Fires ONLY when the resolved span is exactly the minute-wide span a
    single clock_time -- alone or composed onto a date via
    :func:`~chronologia.extract.resolver.compose_date_clock` -- always
    produces.  A span that is a whole day/week wide ("on monday for 2
    hours") is left untouched: the duration stays stranded in the
    remainder rather than being composed onto a guessed reading, per the
    repo's refusal-over-silently-wrong convention (see
    ``test_nl_duration_range_not_timespan.py``) -- there is no single
    unambiguous way to fold "for 2 hours" onto a whole day.

    The duration TAIL is re-read from the ORIGINAL ``text`` (via a fresh
    marker search restricted to the *uncovered* -- not already
    matcher-consumed -- character positions), never from the already-
    rendered ``remainder`` string: :func:`~chronologia.extract.pipeline.
    render_remainder` slices a maximal run of index-consecutive unconsumed
    tokens by ``[run[0].char_start : run[-1].char_end]``, which silently
    truncates whenever the number-fold leaves a narrower-charspan token
    (e.g. "hour") positioned in the stream after a wider one that already
    covers its characters (e.g. "an hour and a half" folding to a
    ``1.5``-valued token spanning the whole phrase, plus a residual
    "hour" token nested inside it) -- exactly the shape "an hour and a
    half" folds to.  Re-deriving the tail from ``text`` sidesteps that
    unrelated pre-existing rendering quirk instead of inheriting it; the
    PREFIX (the leftover before the marker) is unaffected by the quirk --
    it is text ``remainder`` renders correctly -- so it is still read from
    ``remainder``.

    An utterance names one duration bound, so the LAST marker occurrence in
    each string is used (the tail search additionally skips any marker
    that falls inside a construction's own already-consumed characters,
    e.g. a marker surface that happens to double as part of the resolved
    date/clock's own vocabulary). The tail after the marker must START
    with a bare fixed-width duration reading -- if it does not (a spurious
    "for" that names no duration at all), the slice is left untouched, no
    end is fabricated. Any further trailing text the duration reading does
    not itself consume ("... for 2 hours to discuss the budget") is kept,
    appended after the pre-marker prefix, so an embedded sentence loses
    nothing. An explicit-end range ("9am to 11am on monday") never reaches
    this function: it is composed by :func:`_extract_range`, which returns
    before the SINGLE core (and this call) ever runs, so its own
    end-of-minute convention is untouched.
    """
    if not remainder or not remainder.strip():
        return span, remainder
    if span.end - span.start != timedelta(minutes=1):
        return span, remainder
    spec = engine.spec
    pat = _for_marker_pattern(spec)
    rem_matches = list(pat.finditer(remainder))
    if not rem_matches:
        return span, remainder
    covered = [(t.char_start, t.char_end) for t in tokens
               if t.index in consumed and t.char_start is not None
               and t.char_end is not None]

    def _is_covered(pos):
        return any(a <= pos < b for a, b in covered)

    # The marker must sit STRICTLY AFTER every character the resolved
    # clock/date span itself consumed -- never before, never inside. A
    # leading, unrelated marker occurrence ("в следующий вторник..." where
    # the stray leading "в" is a bare preposition, not this span's duration
    # bound) must never be read as extending an already-resolved span whose
    # own text comes later; ``_is_covered`` alone only excludes positions
    # actually inside a consumed token, which a marker sitting BEFORE the
    # whole consumed run would still pass.
    last_consumed_end = max((e for _s, e in covered), default=0)
    text_matches = [m for m in pat.finditer(text)
                    if m.start() >= last_consumed_end and not _is_covered(m.start())]
    if not text_matches:
        return span, remainder
    from chronologia.extract.nseries import _duration_core
    for rm, tm in zip(reversed(rem_matches), reversed(text_matches)):
        tail = text[tm.end():]
        if not tail.strip():
            continue
        got = _duration_core(tail, engine)
        if got is None:
            continue
        prefix = remainder[:rm.start()].strip()
        suffix = got.remainder.strip()
        new_remainder = (prefix + " " + suffix).strip() if suffix else prefix
        return DateSpan(span.start, span.start + got.duration), new_remainder
    return span, remainder


def _point_result(text, tokens, span, consumed, rep, engine, anchor):
    """``(span, remainder)`` of the point reading ``extract_timespan`` answers
    with, or ``None`` when one of its checks refuses it.

    ``span``, ``consumed`` and ``rep`` are the composed winner of the folded
    ``tokens``; the five vetoes of :func:`_core_veto` run first.
    """
    if _core_veto(tokens, consumed, rep, engine, anchor, text):
        return None
    consumed = set(consumed)
    # A bare "before X" / "after X" (no magnitude) left the direction
    # word stranded beside an otherwise-complete "X" -- see
    # _bare_direction_span for why this is a post-hoc check on the core's
    # own resolution rather than an independent pre-scan.
    bare_dir = _bare_direction_span(tokens, span, consumed, engine.spec, anchor)
    if bare_dir == "veto":
        return None
    if bare_dir is not None:
        span, consumed = bare_dir
    # veto a reference governed by a leading negation/exclusion particle: a
    # trigger reachable across only the skippable run immediately before the span
    # (a whole-prefix scan would falsely veto a trigger in another clause).
    if _exclusion_governing_veto(tokens, consumed, text, engine.spec):
        return None
    if _bare_hour_in_sentence(tokens, consumed, engine.spec, text):
        return None
    # Impossible-date veto (residue-veto design, #244): a stranded
    # "<number> of ..." fragment in the remainder -- a day-of-month qualifier
    # the core could not bind because the day is impossible (a 32nd, the 29th
    # of a non-leap February, the Nth day of a year that is too short) -- is
    # proof the reading is incomplete.  Rather than fabricate a broader
    # plausible span (the whole month or year) and drop the day, refuse the
    # parse.
    #
    # The trigger is an UNCONSUMED numeral immediately followed by an
    # UNCONSUMED "of" connector.  Two shapes veto:
    #   * the "of" abuts the winning span (its next token was consumed) -- the
    #     day qualifier was trying to bind to the very span that won
    #     ("the 32nd of February 2017" -> "February 2017" + "the 32nd of");
    #   * the fragment stands alone but does NOT itself resolve to a valid
    #     date ("the 29th of February" in a non-leap year).
    # A stranded but VALID date (a second mention, "... al 5 de junio de 2020")
    # resolves on its own and is left in the remainder untouched.
    if _impossible_date_veto(tokens, consumed, text, engine, anchor,
                             rep.construction == "relative_offset",
                             rep.construction in _DAY_WINNERS):
        return None
    if _clock_half_read(tokens, consumed, engine.spec):
        return None
    if _clock_minutes_stranded(tokens, consumed, span, engine.spec):
        return None
    if (engine.spec.guards.get("day_and_clock_apart")
            and _day_and_clock_apart(tokens, consumed, rep, engine, text)):
        return None
    consumed = _fold_day_label(tokens, consumed, engine.spec)
    span, consumed = _fold_day_early(tokens, span, consumed, engine.spec)
    consumed = _fold_date_article(tokens, consumed, engine.spec, span)
    remainder = render_remainder(text, [t for t in tokens
                                        if t.index not in consumed])
    # A half-open span whose start falls before the datetime era (year <= 0)
    # but whose end lands on a representable year projects to (None, date) --
    # a malformed None-start span.  When such a partial parse also strands
    # text (an era-year phrase the core could not fully consume, e.g.
    # "in the year 1 BC"), the reading is untrustworthy: refuse it cleanly
    # rather than surface the broken half-open span.
    if (remainder.strip()
            and span.start_datetime is None
            and span.end_datetime is not None):
        return None
    span, remainder = _extend_clock_for_duration(
        span, remainder, tokens, consumed, text, engine)
    return span, remainder


def _make_resolve_ref(tokens, engine, anchor, enable, jurisdiction, text,
                      scale_mode="short"):
    """Build the composed-reference resolver threaded into the post-passes.

    A post-pass (business-day / anchored-offset / week-of) locates its
    reference by a flat position-keyed scan of the resolved-match list, which
    only sees *matcher-native* references.  This callback is the additive
    fallback for a reference that is itself a **composed** construction (an
    offset "the monday after christmas", an nth-weekday-of-month, ...): it
    recurses the token slice starting at ``start`` through the single-span
    core -- the identical path a whole utterance takes -- and returns
    ``(start_datetime, consumed_positions)`` where ``consumed_positions`` are
    indices into the *original* ``tokens`` stream, or ``None``.

    The recursion re-folds its slice, so the core hands back slice-local,
    zero-based consumed positions; these are mapped back to original-stream
    positions by character extent (a folded slice preserves each token's
    ``char_start``/``char_end``), so the outer remainder stays correct even
    when the fold merged tokens.
    """
    if text is None:
        return None

    def resolve_ref(start):
        sub = tokens[start:]
        if not sub:
            return None
        folded = fold_tokens(sub, engine.spec, text)
        core = _resolve_core(folded, engine, anchor, enable, jurisdiction, text,
                             scale_mode)
        if core is None:
            return None
        span, consumed_local = core
        intervals = [(folded[i].char_start, folded[i].char_end)
                     for i in consumed_local
                     if i < len(folded) and folded[i].char_start is not None]
        orig = set()
        for op in range(start, len(tokens)):
            ot = tokens[op]
            if ot.char_start is None or ot.char_end is None:
                continue
            if any(cs <= ot.char_start and ot.char_end <= ce
                   for cs, ce in intervals):
                orig.add(op)
        return span.start, orig

    return resolve_ref


#: sub-day offset units -- a ``relative_offset`` bound to one of these is
#: already a clock-level point ("2 saat əvvəl" == an hour-wide span, not a
#: day), so :func:`_compose` never treats it as a composable date; only a
#: day-or-coarser offset ("3 gün əvvəl") is a whole day a trailing clock can pin a minute on.
_SUBDAY_OFFSET_UNITS = frozenset({"second", "minute", "hour"})


def _offset_is_day_or_coarser(match, spec) -> bool:
    """True when a ``relative_offset`` match's bound unit is day-or-coarser
    (day, week, month, year, ...) rather than second/minute/hour."""
    usg_tok = match.slots.get("USG")
    if usg_tok is not None:
        kind = spec.singular_units.get(usg_tok.text)
    else:
        unit_tok = match.slots.get("UNIT")
        kind = spec.units.get(unit_tok.text) if unit_tok is not None else None
    return kind is not None and kind not in _SUBDAY_OFFSET_UNITS


#: Day constructions whose night band follows the day's evening (ru "завтра
#: ночью", "в среду ночью"): a day named relative to the anchor or by its
#: weekday.  A calendar date keeps its own small hours ("ночью 5 июня").
_NIGHT_AFTER_DAYS = frozenset({"named_day", "weekday_ref"})


def _is_whole_year(span) -> bool:
    s, e = span.start, span.end
    return ((s.month, s.day, s.hour, s.minute) == (1, 1, 0, 0)
            and (e.year, e.month, e.day, e.hour, e.minute)
            == (s.year + 1, 1, 1, 0, 0))


def _fold_dated_holiday_years(resolved, engine, tokens):
    """Give each holiday named by a day and a month ("25 de abril") the year
    that follows it, with or without "de": "25 de abril de 1974" is 1974-04-25,
    whatever else the sentence holds."""
    spec = engine.spec
    of = spec.connectors.get("of", ())
    out = list(resolved)
    for hm, hr in resolved:
        if (hm.construction != "holiday_ref" or "YEAR" in hm.slots
                or not _is_day_month_name(hm.slots["HOLIDAY"].text, spec)):
            continue
        end = hm.span[1]
        gap = [end] if end < len(tokens) and tokens[end].text in of else []
        for ym, yr in out:
            if (ym.span[0] == end + len(gap)
                    and ym.construction != "holiday_ref"
                    and _is_whole_year(yr.value)):
                folded = engine.resolver.holiday_in_year(
                    hm, yr.value.start.year,
                    sorted(set(yr.consumed) | set(gap) | set(hr.consumed)))
                if folded is not None:
                    out = [(hm, folded) if m is hm else (m, r)
                           for m, r in out if m is not ym]
                break
    return out


def _fold_year_holiday(resolved, engine, tokens):
    """Fold a whole-year reading into the one holiday beside it: "this year
    at christmas", "quest'anno a natale" name that year's christmas, not the
    year.  The two stand in one sentence."""
    resolved = _fold_dated_holiday_years(resolved, engine, tokens)
    years = [(m, r) for m, r in resolved if _is_whole_year(r.value)
             and m.construction != "holiday_ref"]
    holidays = [(m, r) for m, r in resolved if m.construction == "holiday_ref"
                and "YEAR" not in m.slots and "REL_MARKER" not in m.slots]
    if len(years) != 1 or len(holidays) != 1:
        return resolved
    (ym, yr), (hm, hr) = years[0], holidays[0]
    lo, hi = sorted((ym.span, hm.span))
    if any(tokens[i].sentence_break_before for i in range(lo[1], hi[0] + 1)):
        return resolved
    folded = engine.resolver.holiday_in_year(
        hm, yr.value.start.year,
        sorted(set(yr.consumed) | set(hr.consumed)))
    if folded is None:
        return resolved
    return [(hm, folded) if m is hm else (m, r)
            for m, r in resolved if m is not ym]


#: Longest span a day-sized frame may have; a clock joins only a frame this short.
_ONE_DAY_FRAME = timedelta(hours=36)


def _is_this_day(match, spec) -> bool:
    """True for "this day" ("ce jour"): the anchor's own day, a date a clock may narrow."""
    return (match.construction == "rel_period"
            and spec.units.get(match.slots["UNIT"].text) == "day"
            and spec.rel_markers[match.slots["REL_MARKER"].text] == 0)


def _compose(resolved, engine, tokens, anchor=None, text=None):
    """Pick the single winning reading from the post-passed ``resolved`` matches.

    Returns ``(res, label_consumed, rep)``:

    * a lone date + lone clock compose (the minute-wide clock placed on the day
      the date names): "june 5th at 3pm";
    * a lone daypart + lone date compose (the band narrows the day the date
      names): "yesterday morning";
    * a bare weekday next to a lone LITERAL calendar date is a LABEL on it
      ("Monday, March 2"): the date is authoritative -- it becomes the date the
      clock/daypart composes onto (and wins outright otherwise) and the
      weekday's tokens are folded into ``label_consumed`` so the label never
      strands.  ``weekday_ref`` is itself a composable date (so "Monday at 3pm"
      takes a clock), so a genuine date+weekday pair shows up as one weekday and
      one NON-weekday date;
    * otherwise the earliest match in text order wins.

    ``rep`` is the match that best represents the winner -- used by
    :func:`extract_candidates` to score the composed reading -- so the two
    public APIs never disagree on the composed primary.
    """
    spec = engine.spec
    resolved = _fold_year_holiday(resolved, engine, tokens)
    resolved, apposed = _fold_apposed_weekday(resolved, spec, tokens, text)
    if resolved is None:
        return None, set(), None
    resolved, counted = _fold_count_weekday(resolved, spec, tokens, text)
    if resolved is None:
        return None, set(), None
    apposed |= counted
    clocks = [(m, r) for m, r in resolved if m.construction == "clock_time"]
    # an offset is a day only to a clock or daypart in its own sentence;
    # beside a weekday or a date it stays a separate reading
    pins = [m for m, _r in resolved
            if m.construction in ("clock_time", "daypart_ref")]

    def _same_sentence(a, b):
        (lo, hi) = sorted((a.span, b.span))
        return not any(tokens[i].sentence_break_before
                       for i in range(lo[1], hi[0] + 1))

    # "the morning after next" is a band of its day, so a clock beside it may
    # contradict the band and is left unread; "the week before last" is a
    # period, so no clock lands on it
    dates = [(m, r) for m, r in resolved
             if (m.construction in _COMPOSABLE_DATES
                 or m.construction == "relative_offset"
                 or (_is_this_day(m, spec)
                     and any(m.span[1] == p.span[0] or p.span[1] == m.span[0]
                             for p in pins)))
             and (m.construction != "relative_offset"
                  or (_offset_is_day_or_coarser(m, spec)
                      and any(_same_sentence(m, p) for p in pins)))
             and not (m.construction in ("after_next", "before_last")
                      and ("DAYPART" in m.slots
                           or (m.slots.get("UNIT") is not None
                               and spec.units.get(m.slots["UNIT"].text)
                               != "day")))]
    dayparts = [(m, r) for m, r in resolved
                if m.construction == "daypart_ref"]
    weekdays = [(m, r) for m, r in resolved
                if m.construction == "weekday_ref"]
    non_weekday_dates = [(m, r) for m, r in dates
                         if m.construction != "weekday_ref"]
    named_days = [(m, r) for m, r in resolved if m.construction == "named_day"]
    subday_offsets = [(m, r) for m, r in resolved
                      if m.construction == "relative_offset"
                      and not _offset_is_day_or_coarser(m, spec)]
    # Composition is only legitimate when the two parts are ADJACENT -- a lone
    # clock/daypart/weekday-label folds onto a date only if nothing unrelated
    # sits between them.  Otherwise a distant time bleeds across arbitrary text
    # ("since monday and also 10:00" must NOT read Monday 10:00; "from A to B
    # and also 10:00" must not collapse to that clock).  A token between the two
    # spans is allowed only when it is itself consumed by one of the resolved
    # matches (the daypart in "monday morning at 3pm") or is a bare glue
    # connector (at / on / of / the -- the clock usually already absorbs "at").
    # Glue = function words that legitimately join a date to a time within one
    # reference (at / on / of / the, a daypart preposition like Spanish "por la
    # mañana", French "du" in "le matin du 3 mars").  A surface is glue if it
    # belongs to ANY connector key that is not a pure SEPARATOR -- the
    # conjunctions and range words that join two DISTINCT references (and / or /
    # to / from / between / until / since).  Keyed this way, a preposition that
    # doubles as a separator surface (French "du" is also "from", Catalan "al"
    # is also "to") stays glue via its non-separator sense, while "and"/"y" --
    # which appear ONLY under a separator key -- correctly break adjacency.
    _glue = {s for _k, _vals in spec.connectors.items()
             if _k not in _SEPARATOR_KEYS and _k != "length_noun"
             for s in _vals}
    _covered = set(apposed)
    for m, _r in resolved:
        _covered.update(range(*m.span))
    _length_nouns = spec.connectors.get("length_noun", frozenset())
    _of = spec.connectors.get("of", frozenset())

    def _is_length(m):
        # "jornada de 8h" (an eight-hour day): a length noun + "of" + a
        # bare count with no article is a length, not a clock.
        i = m.span[0]
        return (m.construction == "clock_time" and i >= 2
                and tokens[i].text[:1].isdigit()
                and tokens[i - 1].text in _of
                and tokens[i - 2].text in _length_nouns)

    def _adjacent(a, b):
        if _is_length(a) or _is_length(b):
            return False
        (lo, hi) = sorted((a.span, b.span))
        gap = [i for i in range(lo[1], hi[0])
               if i not in _covered and tokens[i].text not in _glue]
        # "tomorrow's meeting at 9": the noun a possessive day modifies sits
        # between the day and its clock.
        if gap == [lo[1]] and tokens[lo[1] - 1].text.endswith(_POSSESSIVE):
            return True
        return not gap

    _separators = {s for _k in _SEPARATOR_KEYS
                   for s in spec.connectors.get(_k, ())} - _glue
    _clock_at = (spec.connectors.get("at", frozenset())
                 | spec.connectors.get("at_with_unit", frozenset()))

    def _clock_time_marked(clk):
        # "à 21 heures", "um 9 Uhr", "at 10 am", "huit heures et quart": a
        # bare "8 heures" is also a length ("je dors 8 heures"), and a clock
        # whose "at" word stays unread is no sure time.
        has_at = bool({t.text for t in tokens[clk.span[0]:clk.span[1]]}
                      & _clock_at)
        if "CLOCK" in clk.slots and not has_at:
            # "8h" without an "at" word is a count of hours, not "8:00"
            tok = clk.slots["CLOCK"]
            if ":" not in text[tok.char_start:tok.char_end]:
                return False
        return (has_at
                or any(k in clk.slots
                       for k in ("MINUTE", "FRACTION", "CLOCK")))

    def _singular_at_hour(clk):
        # "mañana cambia a la 2, gracias": the singular article ("a la") only
        # times the hour one, so "a la 2" is a count or a name, not 02:00
        hour = clk.slots.get("HOUR")
        return (hour is not None and set(clk.slots) == {"HOUR"}
                and hour.index == clk.span[1] - 1 and hour.value != 1
                and tokens[hour.index - 1].text in spec.singular_at)

    def _fronted(day, clk):
        # "ce soir, on se retrouve à 21 heures": a day or day part times the
        # one clock later in its clause.  The clock must close that clause
        # (a break or the end follows it, or a word of ``clock_tails``), or a
        # report opens at it ("Monday he said at 3 o'clock he left").  Only
        # the word after the day may carry a break, and none may precede
        # the clock.
        start, end = clk.span
        if not (day.span[1] < start and _clock_time_marked(clk)
                and start - day.span[1] <= _FRONTED_GAP
                and _same_sentence(day, clk) and not _is_length(clk)
                and not tokens[start].break_before
                and not _singular_at_hour(clk)):
            return False
        if end < len(tokens) and _is_zone_abbreviation(tokens[end]):
            end += 1
        if end < len(tokens) and not (
                tokens[end].break_before
                or tokens[end].text in spec.clock_tails):
            return False
        # another date between them owns the clock ("dinner in six days at 10 pm")
        if any(day.span[1] <= d.span[0] and d.span[1] <= start
               for d, _ in eff_dates):
            return False
        return not any(
            tokens[i].text in _separators
            or tokens[i].text in spec.contrast_words
            or tokens[i].text in spec.subordinators
            or (i > day.span[1] and tokens[i].break_before)
            for i in range(day.span[1], start))

    def _fronted_small_hour(dp, clk):
        # "tonight I sleep at 3": a bare small hour that the night holds as
        # 03:00 has no 15:00 in the night, so the clock stays apart from the
        # part of the day.  A pinned hour (am/pm, 24-hour, zone) is not bare.
        clk_match, clk_res = clk
        end = clk_match.span[1]
        hour = clk_res.value.start.hour
        if (clk_match.slots.get("MERIDIEM") is not None
                or (end < len(tokens) and _is_zone_abbreviation(tokens[end]))
                or not 0 < hour < 12):
            return False
        name = spec.dayparts[dp[0].slots["DAYPART"].text]
        return (_daypart_pm_side(name) and _hour_in_daypart(name, hour)
                and not _hour_in_daypart(name, hour + 12))

    _articles = frozenset(spec.connectors.get("article", ()))
    _in_words = spec.connectors.get("in", frozenset())

    def _framed_by_in(m):
        # "in summer ...", "no verão ...": the season is a frame.  "de verão"
        # and "summer concert" use it as a modifier of a noun.
        return tokens[m.span[0]].text in _in_words

    def _composition_glue(a, b):
        """Uncovered glue tokens strictly BETWEEN two composing matches
        ("morning **of** the day after tomorrow"), plus a lone leading
        article that opens the earlier match's own phrase ("**the**
        morning of ..."), when composition actually succeeds.

        A daypart/clock-onto-date composition consumes both matches'
        own token spans (see :func:`compose_date_clock` /
        :func:`compose_date_daypart`) but never touched the connector
        stitching them together -- it was "adjacent" (composition-eligible)
        without being "claimed", so the glue surfaced in the remainder as a
        dangling word ("the of").  Once the two parts genuinely fuse into
        one reading, the connector -- and the article that opens the
        composing phrase, if nothing else needs it -- belong to that one
        reading, not to the leftover text.
        """
        (lo, hi) = sorted((a.span, b.span))
        glue = {i for i in range(lo[1], hi[0])
                if i not in _covered and tokens[i].text in _glue}
        if not _adjacent(a, b):
            # a fronted pair leaves the words of its clause in the remainder
            glue = set()
        lead = lo[0] - 1
        if (lead >= 0 and lead not in _covered
                and tokens[lead].text in _articles):
            glue.add(lead)
        return glue

    def _label_agrees(date, weekday):
        """A weekday beside a numbered day of the month ("o dia 20, quinta")
        must name that day's weekday, or it is no label on it."""
        if date[0].construction != "month_day_ref":
            return True
        lo, hi = weekday[0].span
        named = {spec.weekdays[t.text] for t in tokens[lo:hi]
                 if t.text in spec.weekdays}
        return date[1].value.start.weekday() in named

    label_consumed = set()
    if (len(weekdays) == 1 and len(non_weekday_dates) == 1
            and non_weekday_dates[0][0].construction
            in _WEEKDAY_LABELABLE_DATES
            and _adjacent(non_weekday_dates[0][0], weekdays[0][0])
            and _label_agrees(non_weekday_dates[0], weekdays[0])):
        eff_dates = non_weekday_dates
        label_consumed = set(range(*weekdays[0][0].span))
        # The article in front of a labelled date ("le lundi 3 juillet") opens
        # the whole date, not the weekday alone, so it goes with the label.
        lead = min(weekdays[0][0].span[0], non_weekday_dates[0][0].span[0]) - 1
        if (lead >= 0 and lead not in _covered
                and tokens[lead].text in _articles):
            label_consumed.add(lead)
    else:
        eff_dates = dates
        # a later date does not take the band off the first date when it
        # touches it, and the first date stays the reading: "mañana por la mañana ... el domingo"
        if len(dayparts) == 1 and not clocks and len(dates) > 1:
            touching = [d for d in dates if _adjacent(d[0], dayparts[0][0])]
            if len(touching) == 1 and touching[0] is dates[0]:
                eff_dates = touching
    # A week-of-widened date is a seven-day span, not a day: composing a
    # pinpoint clock (or a daypart band) onto it would silently collapse the
    # week back to one minute (or one band) on its Monday and swallow the clock
    # tokens whole -- "the week of June 15 at 3pm" would read 2018-06-11 15:00
    # with an empty remainder, discarding the week.  Refuse the composition so
    # the week stands and the clock/daypart stays UNCOMPOSED in the remainder
    # (a non-empty remainder honestly signals the un-placed time).
    _week = len(eff_dates) == 1 and eff_dates[0][1].week_widened
    glue_consumed = set()
    # "at 7:03 tomorrow evening": the day part names the half of the day for
    # the clock across the date between them.  The join holds only when the
    # shifted hour lies inside the band and is not midnight, which would
    # belong to the next day ("at 2 tomorrow night", "at 12 tomorrow night").
    _clock_date_daypart = (
        len(clocks) == 1 and len(dayparts) == 1 and len(eff_dates) == 1
        and clocks[0][0].slots.get("MERIDIEM") is None
        and clocks[0][0].span[1] <= eff_dates[0][0].span[0]
        and eff_dates[0][0].span[1] <= dayparts[0][0].span[0]
        and _adjacent(clocks[0][0], eff_dates[0][0])
        and _adjacent(eff_dates[0][0], dayparts[0][0])
        and not tokens[eff_dates[0][0].span[0]].break_before
        and not tokens[dayparts[0][0].span[0]].break_before)
    if _clock_date_daypart:
        _name = spec.dayparts[dayparts[0][0].slots["DAYPART"].text]
        _joined = compose_daypart_clock(clocks[0][1], dayparts[0][1], _name,
                                        False, False, anchor)
        _clock_date_daypart = (_joined is not None
                               and _hour_in_daypart(
                                   _name, _joined.value.start.hour))
    # "half past seven at night": a day part right after a clock that has no
    # am/pm of its own sets the half of the day and keeps the minutes.
    _clock_then_daypart = (
        len(clocks) == 1 and len(dayparts) == 1
        and all(d[0].span[1] <= clocks[0][0].span[0] for d in eff_dates)
        and len(eff_dates) <= 1
        and clocks[0][0].slots.get("MERIDIEM") is None
        and clocks[0][0].span[1] <= dayparts[0][0].span[0]
        and _clock_time_marked(clocks[0][0])
        and _adjacent(clocks[0][0], dayparts[0][0])
        and _same_sentence(clocks[0][0], dayparts[0][0])
        and "REL_MARKER" not in dayparts[0][0].slots
        and not tokens[dayparts[0][0].span[0]].break_before)
    if _clock_then_daypart:
        _name = spec.dayparts[dayparts[0][0].slots["DAYPART"].text]
        _clock_then_daypart = compose_daypart_clock(
            clocks[0][1], dayparts[0][1], _name, False, False,
            anchor) is not None
    if (not _week and len(clocks) == 1 and len(dayparts) == 1
            and (_clock_date_daypart or _clock_then_daypart
                 or (dayparts[0][0].span[1] <= clocks[0][0].span[0]
                     and (_adjacent(dayparts[0][0], clocks[0][0])
                          or _fronted(dayparts[0][0], clocks[0][0]))))):
        # A day-part word PRECEDING an explicit clock ("evening at 9") is a
        # meridiem HINT on it, not a competing reading: the two must
        # COMPOSE, with the clock as the pinpoint, rather than one silently
        # winning and stranding the other.  Deliberately
        # ORDER-SENSITIVE: the postposed genitive forms ("9 vecara") already
        # fuse into the clock's own MERIDIEM slot at match time and never
        # reach here as a separate daypart_ref match, while a bare POSTPOSED
        # daypart word after a clock ("half nine at night") is a distinct,
        # already-decided construction boundary (see
        # test_half_nine_at_night_unchanged) that this fix must not disturb.
        dp_match, dp_res = dayparts[0]
        clk_match, clk_res = clocks[0]
        dp_name = engine.spec.dayparts[dp_match.slots["DAYPART"].text]
        has_meridiem = clk_match.slots.get("MERIDIEM") is not None
        # EXPLICIT-today day-part ("this evening" -- REL_MARKER "this", or a
        # lexically-fused bare word like "tonight"/"vanavond") must anchor
        # TODAY with no future-roll; a bare, non-explicit day-part ("evening
        # at 3") keeps the clock's own roll-to-tomorrow rule (R117).
        dp_rel_tok = dp_match.slots.get("REL_MARKER")
        dp_is_this = (dp_rel_tok is not None
                      and engine.spec.rel_markers.get(dp_rel_tok.text) == 0)
        dp_is_today_word = (dp_match.slots["DAYPART"].text
                            in engine.spec.daypart_today_words
                            | engine.spec.daypart_yesterday_words)
        force_today = dp_is_this or dp_is_today_word
        merged_clock = compose_daypart_clock(clk_res, dp_res, dp_name,
                                             has_meridiem, force_today,
                                             anchor)
        if merged_clock is None:
            # A genuine contradiction ("morning at 9pm") -- decline the
            # whole reading rather than guess a winner (R57 convention).
            return None, set(), None
        glue_consumed = _composition_glue(dp_match, clk_match)
        if len(eff_dates) == 1 and _adjacent(eff_dates[0][0], dp_match):
            day_res = eff_dates[0][1]
            if daypart_follows_evening(dp_name) \
                    and eff_dates[0][0].construction in _NIGHT_AFTER_DAYS:
                # the night after the named day's evening
                day_res = compose_date_daypart(day_res, dp_res, dp_name,
                                               after_evening=True)
            # "tomorrow at 2 at night" puts the clock on the day itself
            small_night_hour = (
                not (eff_dates[0][0].span[1] <= clk_match.span[0]
                     < dp_match.span[0])
                and eff_dates[0][0].construction in _NIGHT_AFTER_DAYS
                and not daypart_follows_evening(dp_name)
                and _small_night_hour(dp_name, merged_clock.value.start.hour))
            res = compose_date_clock(day_res, merged_clock)
            if small_night_hour and not (
                    not _daypart_wraps_midnight(dp_name)
                    and day_res.value.start.datetime().date() == anchor.date()
                    and res.value.start.datetime() >= anchor.replace(tzinfo=None)):
                # the small hours after the evening that the day names
                res = compose_date_clock(day_res, merged_clock, True)
            rep = eff_dates[0][0]
            glue_consumed |= _composition_glue(eff_dates[0][0], dp_match)
            glue_consumed |= _composition_glue(eff_dates[0][0], clk_match)
        else:
            res = merged_clock
            rep = clk_match
    elif (not _week and len(clocks) == 1 and len(eff_dates) == 1
            and (_adjacent(eff_dates[0][0], clocks[0][0])
                 or (not (len(dayparts) == 1 and len(clocks) == 1
                          and dayparts[0][0].span[1] <= clocks[0][0].span[0]
                          and _fronted_small_hour(dayparts[0], clocks[0]))
                     and eff_dates[0][1].value.end - eff_dates[0][1].value.start
                     <= _ONE_DAY_FRAME
                     and _fronted(eff_dates[0][0], clocks[0][0])))):
        clk_match, clk_res = clocks[0]
        # "at 2 tonight tomorrow": the small hours of the named day's night
        # fall on the day after it.
        meridiem = clk_match.slots.get("MERIDIEM")
        night_after = (meridiem is not None
                       and meridiem.text in spec.night_meridiems
                       and meridiem.text in spec.daypart_today_words
                       and clk_res.value.start.hour < 6)
        res = compose_date_clock(eff_dates[0][1], clk_res, night_after)
        rep = eff_dates[0][0]
        glue_consumed = _composition_glue(eff_dates[0][0], clk_match)
    elif (not _week and len(dayparts) == 1 and len(eff_dates) == 1
            and not clocks
            and _adjacent(eff_dates[0][0], dayparts[0][0])):
        name = engine.spec.dayparts[dayparts[0][0].slots["DAYPART"].text]
        res = compose_date_daypart(
            eff_dates[0][1], dayparts[0][1], name,
            after_evening=eff_dates[0][0].construction in _NIGHT_AFTER_DAYS)
        rep = eff_dates[0][0]
        glue_consumed = _composition_glue(eff_dates[0][0], dayparts[0][0])
    elif (len(clocks) == 1 and len(eff_dates) == 1
            and eff_dates[0][0].construction == "season_ref"
            and not _framed_by_in(eff_dates[0][0])
            and _clock_time_marked(clocks[0][0])
            and _day_in_span(clocks[0][1].value, eff_dates[0][1].value)):
        # a season is a frame, not a day: the marked clock inside it is the
        # finer reading ("the summer concert starts at 18:00")
        rep, res = clocks[0]
    elif label_consumed and not clocks and not dayparts:
        rep, res = eff_dates[0]
    elif (len(named_days) == 1 and len(subday_offsets) == 1
            and not clocks and not dayparts
            and _adjacent(named_days[0][0], subday_offsets[0][0])):
        # A sub-day counted offset keeps the anchor clock ("today in an
        # hour" is the anchor plus an hour).  "Today" is loose speech near
        # midnight, so an offset that crosses it still stands.  Any other
        # named day contradicts the offset ("tomorrow in an hour"), even
        # when the offset lands on it, so the reading is declined whole.
        day_match, day_res = named_days[0]
        off_match, off_res = subday_offsets[0]
        if spec.named_days[day_match.slots["DAY_WORD"].text] != 0:
            return None, set(), None
        res = off_res
        rep = off_match
        glue_consumed = (set(day_res.consumed)
                         | _composition_glue(day_match, off_match))
    else:
        rep, res = min(resolved, key=lambda mr: mr[0].span[0])
    res = _roll_bare_weekday_time(res, rep, anchor)
    return res, label_consumed | glue_consumed | apposed, rep


def _fold_apposed_weekday(resolved, spec, tokens, text):
    """A weekday after a named day names the same day, or no day.

    In "amanhã domingo" or "tomorrow, sunday" the weekday is an apposition:
    an "aposto" is a "Nome ou locução nominal que se junta a outro nome para
    melhor o caracterizar" (Priberam s.v. "aposto", 5).  When the two agree
    the weekday folds into the day word's reading and does not strand.  When
    they disagree ("amanhã segunda-feira" said on a Saturday) the phrase
    names no single day, and the reading is refused.  Only a bare weekday
    (no next/last marker) directly after one day word is an apposition.

    A weekday before the day word is not folded.  In de, nl, da and nb,
    "morgen" after a weekday names its morning: "Dienstagmorgen" is "Morgen
    des Dienstags" (Duden s.v. "Dienstagmorgen"), so "dienstag morgen" is
    Tuesday morning, and es "martes mañana" reads the same way.  A sentence
    end between the two words also stops the fold: "vou amanhã. segunda-feira
    trabalho" names tomorrow.

    Returns ``(resolved, consumed)``: the matches without the folded weekday
    and the weekday's token positions, or ``(None, set())`` on a refusal.
    """
    days = [(m, r) for m, r in resolved if m.construction == "named_day"]
    weekdays = [(m, r) for m, r in resolved
                if m.construction == "weekday_ref"
                and m.slots.get("REL_MARKER") is None]
    if len(days) != 1 or len(weekdays) != 1:
        return resolved, set()
    (day_match, day_res), (wd_match, _wd_res) = days[0], weekdays[0]
    if wd_match.span[0] < day_match.span[0]:
        return resolved, set()
    between = [tokens[i].text for i in range(day_match.span[1], wd_match.span[0])]
    if any(t not in (",",) for t in between):
        return resolved, set()
    if text is not None and _sentence_boundary_between(
            text, tokens[day_match.span[1] - 1].char_end,
            tokens[wd_match.span[0]].char_start):
        return resolved, set()
    wd_tok = wd_match.slots.get("WEEKDAY") or wd_match.slots["WEEKDAYFULL"]
    if day_res.value.start.weekday() != spec.weekdays[wd_tok.text]:
        return None, set()
    return ([(m, r) for m, r in resolved if m is not wd_match],
            set(range(*wd_match.span)))


#: The endings of a possessive noun.
_POSSESSIVE = ("'s", "\u2019s")

#: Most words between a day and the clock that closes its clause.
_FRONTED_GAP = 16

#: Connector keys that join two distinct references.
_SEPARATOR_KEYS = frozenset({"and", "or", "to", "from", "between", "until",
                             "since"})


def _is_zone_abbreviation(token):
    """Three to five letters written in capitals inside a mixed-case text
    ("CET", "GMT"), as a zone follows a clock."""
    return token.upper and 3 <= len(token.raw) <= 5 and token.raw.isalpha()


def _day_in_span(day, span):
    """True when the calendar day of ``day`` lies in ``span``."""
    d = (day.start.year, day.start.month, day.start.day)
    return ((span.start.year, span.start.month, span.start.day) <= d
            < (span.end.year, span.end.month, span.end.day))


#: Offset units whose count reaches a calendar week.
_WEEK_COUNT_UNITS = frozenset({"week", "fortnight"})

#: Connector keys whose words may stand between a count and its weekday
#: ("in two weeks on friday", "daqui a uma semana, na sexta-feira").  A
#: deadline ("by friday"), a clause ("que sexta-feira") or a list word is no
#: part of one date.
_COUNT_WEEKDAY_LINKS = ("on", "article", "date_article")


def _fold_count_weekday(resolved, spec, tokens, text):
    """A weekday beside a count names that weekday in the period the count
    reaches, or no day.

    "daqui a uma semana sexta-feira" is the Friday of the calendar week one
    week on, with the week starting on the locale's ``week_start``; "há uma
    semana sexta-feira" is the Friday of the calendar week one week back.
    "daqui a um mês sexta-feira" and "daqui a um ano sexta-feira" are the
    first Friday on or after the day the count reaches.  A count of days
    reaches one day, so the weekday is an apposition to it, as in "amanhã,
    domingo" (an "aposto" is a "Nome ou locução nominal que se junta a outro
    nome para melhor o caracterizar", Priberam s.v. "aposto", 5): when it is
    not that day's weekday, the phrase names no day and is refused.  A
    weekday before a count of days is not folded, as a weekday before a day
    word is not ("sexta-feira amanhã"), so the count stays in the remainder.
    Otherwise the weekday belongs to the date in either order ("sexta-feira
    daqui a uma semana"), so it never strands.

    Only a bare weekday (no next/last marker) next to a day-or-coarser count
    folds, with nothing but link words between them ("in two weeks on
    friday") and no sentence end.  Another date in the same text, a written
    one ("sexta-feira daqui a uma semana, 30 de outubro"), a day word
    ("amanhã ou daqui a duas semanas sexta-feira") or a holiday, outranks
    the count wherever it stands, so the count is not folded and stays in
    the remainder.  A past count of months or years has
    no reading here and keeps the count, with the weekday in the remainder.

    Returns ``(resolved, consumed)``: the matches with the weekday holding
    the folded day and the count removed, and the count's and the glue's
    token positions; ``(None, set())`` on a refusal.
    """
    offsets = [(m, r) for m, r in resolved
               if m.construction == "relative_offset"
               and _offset_is_day_or_coarser(m, spec)]
    weekdays = [(m, r) for m, r in resolved
                if m.construction == "weekday_ref"
                and m.slots.get("REL_MARKER") is None]
    if len(offsets) != 1 or len(weekdays) != 1:
        return resolved, set()
    (off_match, off_res), (wd_match, wd_res) = offsets[0], weekdays[0]
    (lo, hi) = sorted((off_match.span, wd_match.span))
    # A word that can join two references ("e", "and") never joins the count
    # to its weekday, even where the locale also lists it as a link.
    links = ({s for key in _COUNT_WEEKDAY_LINKS
              for s in spec.connectors.get(key, ())}
             - {s for key in _SEPARATOR_KEYS
                for s in spec.connectors.get(key, ())})
    between = range(lo[1], hi[0])
    if any(tokens[i].text not in links for i in between):
        return resolved, set()
    if text is not None and _sentence_boundary_between(
            text, tokens[lo[1] - 1].char_end, tokens[hi[0]].char_start):
        return resolved, set()
    if any(m.construction in _COMPOSABLE_DATES
           for m, _r in resolved if m is not wd_match):
        return resolved, set()
    usg_tok = off_match.slots.get("USG")
    unit = (spec.singular_units[usg_tok.text] if usg_tok is not None
            else spec.units[off_match.slots["UNIT"].text])
    sign = spec.directions[off_match.slots["MARKER"].text]
    wd_tok = wd_match.slots.get("WEEKDAY") or wd_match.slots["WEEKDAYFULL"]
    target = spec.weekdays[wd_tok.text]
    reached = off_res.value.start
    reached = AstroDate(reached.year, reached.month, reached.day)
    if unit in _WEEK_COUNT_UNITS:
        week = _week_span(reached, spec.conventions.week_start).start
        day = week + timedelta(days=(target - week.weekday()) % 7)
    elif unit == "day":
        if wd_match.span[0] < off_match.span[0]:
            return resolved, set()
        if reached.weekday() != target:
            return None, set()
        day = reached
    elif unit in ("month", "year") and sign > 0:
        day = reached + timedelta(days=(target - reached.weekday()) % 7)
    else:
        return resolved, set()
    folded = replace(wd_res, value=DateSpan(day, day + timedelta(days=1),
                                            wd_res.value.basis))
    rest = [(m, folded if m is wd_match else r) for m, r in resolved
            if m is not off_match]
    return rest, set(range(*off_match.span)) | set(between)


def _roll_bare_weekday_time(res, rep, anchor):
    """A bare weekday's time that has already passed moves on one week.

    A bare weekday said on that weekday names the anchor's own day ("tuesday"
    on a Tuesday), because a span that contains the anchor is the current
    one.  A clock or a day part placed on that day is a narrower span: when
    it ends at or before the anchor it is no longer ahead, so the next
    occurrence of the same weekday and time is meant ("tuesday at 10am" said
    on a Tuesday at 13:04 is the next Tuesday at 10:00).  Only a reading on
    the anchor's own day moves: "the second-to-last friday" names a past day
    on purpose.
    """
    if (anchor is None or rep is None or rep.construction != "weekday_ref"
            or rep.slots.get("REL_MARKER") is not None):
        return res
    # A zoned clock ("at 3:30 utc+2") is compared on its wall clock, as the
    # anchor carries no zone.
    start = res.value.start.replace(tzinfo=None)
    end = res.value.end.replace(tzinfo=None)
    today = AstroDate.from_datetime(anchor.replace(hour=0, minute=0, second=0,
                                                   microsecond=0))
    if start < today or end > AstroDate.from_datetime(anchor):
        return res
    week = timedelta(days=7)
    return replace(res, value=DateSpan(res.value.start + week,
                                       res.value.end + week,
                                       res.value.basis))


_spoken_hours: ContextVar[bool] = ContextVar("spoken_hours", default=False)


def reads_spoken_hours(fn):
    """Run ``fn`` with the spoken hour kept as spoken.

    A recurrence pin ("daily at 7" is ``BYHOUR=7``) names an hour of the day,
    not an instant, so no twelve-hour reading is chosen for it.
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = _spoken_hours.set(True)
        try:
            return fn(*args, **kwargs)
        finally:
            _spoken_hours.reset(token)
    return wrapper


_DIGIT_CLOCK = re.compile(r"([1-9]|1[01]):[0-5]\d")


def _decides_half(meridiem, match, spec):
    """Whether a meridiem slot names the half of the day for its clock.

    A noon word ("mittags") names it only for twelve: "zwölf Uhr mittags" is
    noon, and beside any other hour the clock reads as if it stood alone.
    """
    if meridiem is None:
        return False
    if meridiem.text not in spec.noon_meridiems:
        return True
    hour = match.slots.get("HOUR")
    return hour is not None and hour.is_number and hour.value == 12


def _lone_spoken_hour(res, rep, anchor, spec, tokens, matches, text=None):
    """A lone spoken hour takes the next of its two twelve-hour readings.

    An hour 1 to 12 said with no am/pm word and no part of the day is
    whichever of h and h + 12 comes next at or after the anchor: "at 8" said
    at 15:00 is 20:00, "at 8" said at 06:00 is 08:00, and "at 12" said at
    15:00 is the midnight that follows.  Only a clock that is the whole
    reading is read so, and only when no part of the day or meridiem match
    resolves anywhere in the utterance, even one the reading leaves over ("at
    10 o'clock in the morning").  Speech recognition writes a spoken "three
    thirty" as "3:30", so a digit clock h:mm with an hour 1 to 11 and no
    leading zero reads the same way; "03:30", "12:30", "15:30" and an hour
    written with the letter "h", a dotted clock and a clock folded from spelled
    numbers are as written.  The word "today" names no
    part of the day, so "at 3:30 today" and "today at 5" take their reading
    from the same day (the written hour when both readings have passed);
    any other day word keeps the written hour.  24-hour hours are untouched,
    whatever fraction follows.  An am or pm word the locale lists for a half of
    the day decides that half only when it stands beside the clock, even
    unjoined: a pm word pins the pm reading, an am or night word keeps the
    written hour.  A word that is also the adverb "late" (es, pt, gl "tarde")
    decides nothing when another word of its clause comes before it: "llego
    tarde a las 6:30" is late.
    """
    if (_spoken_hours.get()
            or anchor is None or rep is None
            or any(m.construction == "daypart_ref"
                   or _decides_half(m.slots.get("MERIDIEM"), m, spec)
                   for m in matches)
            or not spec.construction_flags.get(
                "clock_time", {}).get("prefer_future", False)):
        return res
    today = False
    clock_match = rep
    if rep.construction == "named_day" or _is_this_day(rep, spec):
        # "at 3:30 today": the day word is the representative of the pair
        clocks = [m for m in matches if m.construction == "clock_time"]
        today = (len(clocks) == 1
                 and (_is_this_day(rep, spec)
                      or ("DAY_WORD" in rep.slots
                          and spec.named_days.get(
                              rep.slots["DAY_WORD"].text) == 0)))
        if not today:
            return res
        clock_match = clocks[0]
    if clock_match.construction != "clock_time" or "ZONE" in clock_match.slots:
        return res
    hour = clock_match.slots.get("HOUR")
    clock = clock_match.slots.get("CLOCK")
    if hour is not None:
        if (not hour.is_number or not 1 <= hour.value <= 12
                or re.search(r"\d\s*[h:]", (hour.raw or "").lower())
                or (hour.index + 1 < len(tokens)
                    and tokens[hour.index + 1].text == "h")):
            return res
    elif (clock is None or not _DIGIT_CLOCK.fullmatch(clock.raw)
          or clock.char_start is None or text is None
          or unicodedata.normalize(
              "NFKC", text[clock.char_start:clock.char_end]).lower() != clock.raw):
        return res
    if clock is not None and any(t.text.replace(".", "") in ("am", "pm")
                                 for t in tokens):
        # a locale with no am/pm vocabulary leaves the word over
        return res
    # Only the first word past the clock's glue words on each side can decide
    # the half: "tarde" in another clause ("no quiero llegar tarde") means
    # late.  A word a match covers was read as something else (es "mañana").
    covered = {i for m in matches for i in range(*m.span)}
    glue = set().union(*(spec.connectors.get(name, ()) for name in (
        "at", "clock_lead", "oclock", "hours", "clock_of", "of", "article",
        "s")))
    n = len(tokens)
    meridiem_words = []
    for step in (-1, 1):
        i = clock_match.span[0] - 1 if step < 0 else clock_match.span[1]
        while 0 <= i < n and tokens[i].text in glue:
            i += step
        if (not 0 <= i < n or tokens[i].index in covered
                or tokens[i].text not in spec.meridiems
                or tokens[i].text in spec.noon_meridiems):
            continue
        if (step < 0 and i > 0 and not tokens[i].break_before
                and tokens[i].text in spec.late_meridiems):
            # after another word of its clause the word is the adverb "late"
            # ("llego tarde a las 6:30"); the noun opens its clause ("tarde a
            # las 4:30") or a part-of-the-day match reads it ("de tarde")
            continue
        meridiem_words.append(tokens[i].text)
    if meridiem_words and (
            not all(spec.meridiems[w] == 12 for w in meridiem_words)
            or any(w in spec.night_meridiems for w in meridiem_words)):
        # an am word, a night word, or a mix keeps the written hour
        return res
    pm = bool(meridiem_words)
    read = set(range(*clock_match.span)) | (set(range(*rep.span))
                                             if today else set())
    if set(res.consumed) != read:
        return res
    start = res.value.start
    if start.hour > 12 or (start.hour == 12
                           and spec.conventions.lone_twelve_noon):
        return res
    midnight = anchor.replace(hour=0, minute=0, second=0, microsecond=0)
    tod = timedelta(hours=start.hour % 12, minutes=start.minute,
                    seconds=start.second)
    options = [midnight + tod + timedelta(hours=12)]
    if not pm:
        options.insert(0, midnight + tod)
    if not today:
        options.append(options[0] + timedelta(days=1))
    later = [t for t in options if t >= anchor]
    if not later:
        return res
    moment = AstroDate.from_datetime(min(later))
    return replace(res, value=DateSpan(moment, moment + (
        res.value.end - res.value.start), res.value.basis))


def _resolve_core(tokens, engine, anchor, enable=(), jurisdiction=None,
                  text=None, scale_mode="short", endpoint=False):
    """The single-span resolution over an already-tokenized stream.

    :func:`_compose_core` and then :func:`_core_veto`, returning ``(span,
    consumed)`` where ``consumed`` is the set of claimed token positions (the
    caller renders the remainder from the unconsumed ones).  A range endpoint
    resolves through the *identical* path a whole utterance does, from a
    re-based slice of the same stream.
    """
    resolved, winner = _compose_core(tokens, engine, anchor, enable,
                                     jurisdiction, text, scale_mode,
                                     endpoint=endpoint)
    if winner is None:
        return None
    res, consumed, rep = winner
    if _core_veto(tokens, consumed, rep, engine, anchor, text):
        return None
    _mark(tokens, consumed, _composed_reasons(resolved, consumed))
    return res.value, consumed


#: The constructions that name a part of a named month (ruling 1).
_MONTH_PART_CONSTRUCTIONS = frozenset({
    "month_fuzzy", "half_period", "quarter_of_month", "weekend_of_month",
    "scoped_ordinal"})

#: The connector kinds that may follow a lone marker after the month of a
#: part ("fin janvier dernier à Paris"): words that start another temporal or
#: prepositional phrase, never a word the marker could qualify as a noun.
_MARKER_FOLLOW_KINDS = ("at", "to", "until", "since", "and", "from", "in",
                        "during", "between", "before", "after")


def _part_marker_veto(tokens, match, spec) -> bool:
    """True for a part of a month whose year marker cannot be a year marker.

    A part of a month reads a marker after its month as the month's year
    ("fin janvier dernier", "late january last year").  No clause break may
    stand inside that phrase: "fin janvier, dernier délai" closes the date at
    the comma.  A lone marker word ("dernier", "pasado", "próximo") is also an
    adjective or a participle, and before another word it qualifies that word:
    "dernier délai" (final deadline), "dernière minute", "pasado el plazo"
    (past the deadline).  So a lone marker reads as the year only at the end of
    its clause, before a subject or object pronoun that opens the next clause
    ("fin janvier dernier je suis parti"), or before a word that opens another
    phrase (a preposition or a conjunction the locale lists, never an
    article).
    """
    if match.construction not in _MONTH_PART_CONSTRUCTIONS:
        return False
    month_tok = match.slots.get("MONTH")
    if month_tok is None:
        return False
    tail = tokens[month_tok.index + 1:match.span[1]]
    # one order takes the marker on either side of the year word ("last
    # year", "del año que viene"): a year word needs exactly one marker
    if ("YEAR" not in match.slots and "GYEAR" not in match.slots
            and any(t.text in spec.connectors.get("year_word", ())
                    for t in tail)
            and sum(t.text in spec.rel_markers for t in tail) != 1):
        return True
    rel_tok = match.slots.get("REL_MARKER")
    if rel_tok is None or rel_tok.index <= month_tok.index:
        return False
    if any(tokens[i].break_before
           for i in range(month_tok.index + 1, match.span[1])):
        return True
    if rel_tok.index != month_tok.index + 1 or match.span[1] != rel_tok.index + 1:
        return False                                # a year phrase
    # a lone marker agrees with the month, a masculine noun in the Romance
    # locales: "dernière" in "fin janvier dernière je pense" or "pasada" in
    # "enero pasada la fecha" qualifies the next word (marker_month_marker.voc)
    agree = spec.connectors.get("month_marker")
    if agree and rel_tok.text not in agree:
        return True
    nxt = match.span[1]
    if nxt >= len(tokens) or tokens[nxt].break_before:
        return False
    word = tokens[nxt].text
    # a subject or object pronoun opens the next clause ("fin janvier
    # dernier je suis parti", "j'étais"): the locale's
    # ``marker_year_marker_follow.voc``, elided forms matched as a prefix
    follow = spec.connectors.get("year_marker_follow", frozenset())
    if word in follow or any(
            w[-1:] in "'’" and len(w) > 1 and word.startswith(w)
            for w in follow):
        return False
    articles = (spec.connectors.get("article", frozenset())
                | spec.connectors.get("defart", frozenset()))
    return word in articles or not any(
        word in spec.connectors.get(kind, ()) for kind in _MARKER_FOLLOW_KINDS)


class _WholeRefusal(tuple):
    """The empty ``resolved`` of :func:`_compose_core` when the utterance as a
    whole has no reading, so no runner-up stands either (fr "lundi en huit à
    10h": the clock has no day to land on)."""


WHOLE_REFUSAL = _WholeRefusal()


def _compose_core(tokens, engine, anchor, enable=(), jurisdiction=None,
                  text=None, scale_mode="short", whole=False,
                  endpoint=False):
    """Match, resolve and post-pass ``tokens``, then compose the winner.

    Returns ``(resolved, winner)``: the post-passed ``(match, resolution)``
    pairs, and the winner as ``(resolution, consumed, representative
    match)`` or ``None``.  ``whole`` marks the whole utterance, where a bare
    month after "since" names the one that has begun (:func:`_since_month`);
    a range endpoint follows the range rules instead.  ``endpoint`` marks a
    range endpoint slice: the range connector is the time cue that keeps a
    homograph date word ("von Juni bis August").
    """
    resolved = []
    refused = []
    veto = lambda m: _candidate_veto(tokens, m, engine.spec, endpoint)   # noqa: E731
    flag = _reason_flag(tokens, engine.spec)
    for match in engine.matcher.match(tokens, veto, flag):
        # construction-group gate: a construction tagged ``"group": <g>`` in
        # lang.json is OFF unless ``g`` is in ``enable``.  The raw-Latin date
        # formulas live in the ``"classical"`` group -- unambiguous everyday
        # surfaces carry no group and are always on.
        group = engine.spec.construction_flags.get(
            match.construction, {}).get("group")
        if group is not None and group not in enable:
            continue
        res = engine.resolver.resolve(match, anchor, scale_mode, jurisdiction)
        # fr "lundi en huit" said on a Thursday names a day the dictionaries
        # disagree on; a clock or day part beside it ("lundi en huit à 10h")
        # has no day to land on, so the whole utterance refuses rather than
        # timing the anchor's day.
        if res is None and match.construction == "day_week_idiom":
            return WHOLE_REFUSAL, None
        if res is None and "BDAY" in match.slots and (
                "MONTH" in match.slots or engine.spec.units.get(
                    match.slots["SCOPE_UNIT"].text) == "month"):
            refused.append(match)
        if res is not None:
            if whole:
                res = replace(res, value=_since_month(
                    match, res.value, tokens, engine, anchor, scale_mode))
            resolved.append((match, res))
    # A week idiom that no reading of the idiom claims ("jeudi prochain en
    # huit", the second idiom of "vendredi en huit ou en quinze", "en huit
    # manches" after a day) names a day the other readings would only miss:
    # the utterance refuses rather than read the bare day.
    claimed = {i for m, _r in resolved if m.construction == "day_week_idiom"
               for i in range(*m.span)}
    if any(i not in claimed
           and week_idiom_state(tokens, i, engine.spec) in ("ok", "open")
           for i in range(len(tokens))):
        return WHOLE_REFUSAL, None
    # business-day counting ("in 5 business days", "the next working day",
    # "3 working days after christmas"); jurisdiction scopes the holiday lookup.
    # Runs before the anchored-offset pass so a "N working days after <date>"
    # phrase composes on the resolved reference here, rather than being read as
    # a bare "N days after <date>" unit offset.
    resolve_ref = _make_resolve_ref(tokens, engine, anchor, enable,
                                     jurisdiction, text, scale_mode)
    resolved = apply_business_days(tokens, resolved, engine.spec, anchor,
                                   jurisdiction, resolve_ref, refused)
    # mixed-grain offset compound ("in 3 months and 2 days"): fold every
    # further "[and|,] NUM UNIT" chunk into the leading relative_offset match
    # BEFORE the anchored-offset pass, so a stranded calendar/fixed tail is
    # never mistaken for its own "N units after <ref>" pre-amble.
    resolved = apply_compound_offset(tokens, resolved, engine.spec, anchor)
    # anchored arithmetic: rewrite a date reference carrying a stranded
    # "N units after"/"the weekday before" pre-amble (composition on the
    # already-resolved reference), then synthesise any anchor-relative
    # ordinal-count phrase ("3 fridays from now") the bare matcher missed.
    resolved = apply_anchored_offset(tokens, resolved, engine.spec)
    count = apply_ordinal_count(tokens, engine.spec, anchor)
    if count is not None:
        claimed = set(range(*count[0].span))
        resolved = [(m, r) for m, r in resolved
                    if not any(i in claimed for i in range(*m.span))]
        resolved.append(count)
    if not resolved:
        return resolved, None
    # widen a date carrying the locale's "week of" marker to its whole week
    resolved = _apply_week_of(tokens, resolved, engine.spec)
    res, label_consumed, rep = _compose(resolved, engine, tokens, anchor,
                                        text)
    if res is None:
        # A day-part+clock meridiem contradiction ("morning at 9pm") --
        # _compose declined the whole reading rather than pick a winner.
        return resolved, None
    return resolved, (res, set(res.consumed) | label_consumed, rep)


def _indefinite_daypart_phrase(tokens, consumed, text, spec):
    """The token indices of the indefinite daypart phrase that a season,
    daypart or clock reading sits next to, or ``None`` when there is none.

    Hindi "सर्दियों की एक सुबह" and Kabyle "yiwet n tṣebḥit n tegrest" are
    "one winter morning": the marker makes the morning indefinite, so the
    phrase names no date.  The test reads the written surface, because the
    number fold turns the marker into 1.  It looks from three tokens before
    the consumed tokens to three tokens after them, and lets one word stand
    between the marker and the daypart ("एक धुंधली सुबह", "yiwet n tṣebḥit").
    A marker behind an "at" word is a clock hour ("ɣef yiwet n tmeddit").
    A locale with no ``marker_indef_daypart.voc`` is untouched.
    """
    indef = spec.connectors.get("indef_daypart")
    if not indef or not consumed:
        return None

    # "One day" opening a story names no date: Kabyle "deg yiwen wass"
    # (Hanoteau 1906, "iioun ouass", "Un jour").  The shapes are a locale
    # fact (``marker_story_opener.voc``).
    # The opener either ends on the reading ("deg yiwen wass") or stands
    # right before it ("yiwen wass deg ccetwa", one day in winter).
    opener = spec.connectors.get("story_opener")
    if opener:
        ends = set(consumed) | {min(consumed) - 1}
        for i in ends:
            if i >= 2 and all(tokens[k].char_start is not None
                              for k in (i - 2, i)):
                said = " ".join(text[tokens[k].char_start:tokens[k].char_end]
                                .lower() for k in range(i - 2, i + 1))
                if said in opener:
                    return frozenset(range(i - 2, i + 1))

    # ``marker_indef_daypart_noun.voc`` holds daypart nouns that are not
    # daypart readings, such as German "Morgen", which also means tomorrow.
    # They count only when written with a capital: "morgen" is tomorrow.
    nouns = spec.connectors.get("indef_daypart_noun", frozenset())

    def part(t):
        return (t.text in spec.dayparts or t.text in spec.meridiems
                or (t.text in nouns and t.char_start is not None
                    and text[t.char_start].isupper()))
    if not any(tokens[i].text in spec.seasons or tokens[i].text in spec.months
               or part(tokens[i]) for i in consumed):
        return None
    at = spec.connectors.get("at", frozenset())
    n = len(tokens)
    for k in range(max(0, min(consumed) - 3), min(n, max(consumed) + 4)):
        t = tokens[k]
        if (t.char_start is not None
                and text[t.char_start:t.char_end].lower() in indef
                and not (k > 0 and tokens[k - 1].text in at)):
            for j in range(k + 1, min(n, k + 3)):
                if part(tokens[j]):
                    return frozenset(range(k, j + 1))
    return None


def _indefinite_daypart_veto(tokens, consumed, text, spec) -> bool:
    """True for a reading next to an indefinite daypart phrase (see
    :func:`_indefinite_daypart_phrase`)."""
    return _indefinite_daypart_phrase(tokens, consumed, text, spec) is not None


def _core_veto(tokens, consumed, rep, engine, anchor, text):
    """Whether the composed winner strands a tail that shows it is the wrong
    reading of an unsupported compound."""
    if text is not None and _indefinite_daypart_veto(tokens, consumed, text,
                                                     engine.spec):
        return True
    # Trailing-scope veto: a bare relative-period reading ("os últimos dias" =
    # "the last days") that strands an unbound "of? <SCOPE_UNIT>" tail ("do ano",
    # "roku") is the unsupported "last <plural-unit> of <period>" compound.  The
    # plural unit already vetoed the scoped_ordinal reading it apes; refusing the
    # leftover relative reading restores the honest None that en and the ten
    # other locales already return (see _trailing_scope_veto).
    if (rep.construction == "rel_period"
            and _trailing_scope_veto(tokens, consumed, engine.spec)):
        return True
    # A bare weekend reading ("weekend"/"the last N weekends") that strands an
    # unbound "of the Nth month" scope tail is the unsupported ordinal-month
    # weekend compound (see _stranded_ordinal_scope_veto) -- refuse rather
    # than surface the anchor-relative weekend with the scope phrase dropped.
    if (rep.construction in ("weekend_ref", "rel_span_weekend")
            and _stranded_ordinal_scope_veto(tokens, consumed, engine.spec)):
        return True
    # A present-anchored rel_span/rel_period/rel_span_quarter reading that
    # strands an unbound "from <date>" explicit-anchor tail is the
    # unsupported "N units/quarters from <date>" compound (see
    # _stranded_explicit_anchor_veto) -- refuse rather than surface a
    # present-day span with the intended anchor dropped.
    if (text is not None
            and rep.construction in ("rel_span", "rel_period", "rel_span_quarter")
            and _stranded_explicit_anchor_veto(tokens, consumed, text,
                                               engine.spec, anchor)):
        return True
    # A bare ``calendar_date`` reading (a NAMED month, with or without a
    # year) that strands a leading "ORD half/quarter of?" prefix it could
    # not bind is the unsupported "first half of LEAP february 2028" shape
    # -- an interposed word between "of" and the month reopens #658's
    # stranding leak from a different angle (see
    # _stranded_fraction_prefix_veto) -- refuse rather than surface the
    # too-wide bare-month span with the fraction ordinal dropped.
    if (rep.construction == "calendar_date"
            and _stranded_fraction_prefix_veto(tokens, consumed, engine.spec)):
        return True
    # A century/millennium scoped_ordinal reading that strands a token
    # beside its ORD slot is a partially-folded compound spelled ordinal
    # ("abad kedua puluh" = twentieth, read as 2nd with "puluh" stranded) --
    # refuse rather than surface the wrong century (see
    # _stranded_compound_ordinal_veto).
    if (rep.construction == "scoped_ordinal"
            and _stranded_compound_ordinal_veto(tokens, rep, engine.spec)):
        return True
    return False


@dataclass(frozen=True)
class Candidate:
    """One plausible reading the matcher considered, with its confidence.

    Not just the selected winner: :func:`extract_candidates` surfaces the
    runner-up parses the matcher already enumerated (before the longest-span /
    precedence overlap resolution collapses them to one), each carrying the
    :attr:`confidence` score that ranks it.

    * ``span`` -- the :class:`~chronologia.astrodate.DateSpan` this reading
      resolves to;
    * ``remainder`` -- the text left over once this reading claims its tokens;
    * ``confidence`` -- the deterministic score in ``(0, 1]``
      (see :mod:`chronologia.extract.confidence`); **not** a probability;
    * ``construction`` -- the trace name of the construction that matched
      (``"calendar_date"``, ``"weekday_ref"``, ...);
    * ``char_span`` -- the half-open ``[start, end)`` offsets into the ``text``
      passed in, before any normalisation, from the first to the last character
      this reading consumed, so ``text[start:end]`` is the phrase it read.  Words
      the reading left over between those two ends stay in ``remainder`` and
      inside the span.  ``None`` only when no consumed token has a position;
    * ``reasons`` -- the :class:`~chronologia.Reason` values that say why the
      confidence is low; empty for a sure reading, and no part of equality.
    """

    span: DateSpan
    remainder: str
    confidence: float
    construction: str
    char_span: Optional[Tuple[int, int]] = None
    reasons: frozenset = field(default=frozenset(), compare=False)


@reports_impossible
def extract_candidates(
        text: str,
        lang: str = "en",
        anchor: Optional[datetime] = None,
        limit: int = 5,
        scale: Optional[str] = None,
        *,
        refuse: frozenset = frozenset(),
) -> List[Candidate]:
    """Every plausible parse the matcher considered, ranked by confidence.

    Where :func:`extract_timespan` returns only the single selected reading,
    this exposes the **runner-ups** the matcher already enumerated -- each
    candidate the backtracking walk produced before the longest-span /
    precedence overlap resolution discards the losers -- resolved and scored.

    Returns up to ``limit`` :class:`Candidate` (highest confidence first, ties
    broken by earlier text position then longer span).  The list is empty when
    nothing temporal was found.  ``anchor`` is the "now" relative phrases
    resolve against (default: the wall clock).

    ``impossible`` is ``"none"`` (default) or ``"raise"``.  With ``"raise"`` a
    phrase naming a date the calendar rejects ("29 February 2017") raises
    :class:`~chronologia.ImpossibleDateError` in place of an empty list; a call
    that finds a candidate returns its usual list.

    ``refuse`` is a set of :class:`~chronologia.Reason`, as in
    :func:`extract_timespan`: no candidate has one of these reasons.

    ``text`` must be a ``str``; anything else raises :class:`TypeError`.
    Text that names nothing temporal, the empty string included, returns an
    empty list.
    """
    from chronologia.extract.reading import read
    require_text(text, "extract_candidates")
    anchor = anchor or datetime.now()
    if isinstance(anchor, datetime):
        anchor = anchor.replace(tzinfo=None)
    token = _refused.set(frozenset(refuse))
    try:
        with capture() as found:
            readings = read(text, lang, anchor, scale=scale)
    finally:
        _refused.reset(token)
    refused = [r.chars for r in found if r.chars is not None]
    engine = _timespan_engine(lang)
    scored = []
    seen = set()
    range_reading = None
    for got in readings:
        if got.kind == "span":
            # a bare "now" or "new year" is extract_timespan's own reading
            if got.construction in ("date_range", "open_range"):
                range_reading = got
            continue
        # the composed winner is ranked and told apart over every token it
        # claims, not over the one match that represents it
        at = ((min(got.claimed), max(got.claimed) + 1) if got.primary
              else got.match.span)
        key = (got.construction, at, got.span)
        if key in seen:
            continue
        seen.add(key)
        # a word spent on a refused date reads nothing else
        if got.chars is not None and any(lo < got.chars[1] and got.chars[0] < hi
                                         for lo, hi in refused):
            continue
        # skip a reading governed by a leading negation/exclusion particle
        # ("not tomorrow"): the excluded reference is not a positive date.  The
        # SAME bounded governing-region logic as the single-winner path, so the
        # two public APIs agree on which readings are vetoed.
        if _exclusion_governing_veto(got.tokens, got.claimed, text,
                                     engine.spec):
            continue
        # the same impossible-date veto extract_timespan applies to the single
        # winner: a candidate that strands an impossible day-of-month numeral
        # ("the ides of march 44 BC" -> roman_date + a stranded "44 BC") is a
        # fabricated reading extract_timespan refuses, so it must not be surfaced
        # here either -- otherwise the two public APIs disagree on the top answer.
        if _impossible_date_veto(got.tokens, got.claimed, text, engine, anchor,
                                 got.construction == "relative_offset",
                                 got.construction in _DAY_WINNERS):
            continue
        # rank: the composed PRIMARY (extract_timespan's own selected reading)
        # is first so the two APIs agree on the top answer; then confidence, a
        # composed reading ahead of the bare partial it was built from, earlier
        # text position, and longer span.
        rank = (0 if got.primary else 1, -got.confidence,
                0 if got.selected else 1, at[0], at[0] - at[1])
        scored.append((rank, Candidate(got.span, got.remainder, got.confidence,
                                       got.construction, got.chars,
                                       got.reasons)))
    # A range or open range ("june 5 to june 12", "since 2019") is
    # extract_timespan's own answer, which the matcher never enumerates: it is
    # the PRIMARY candidate, and a single candidate with the same span is
    # dropped so the same span is not shown twice.
    if range_reading is not None:
        rspan = range_reading.span
        # the range's confidence reflects ITS OWN support: the strongest
        # endpoint reading that falls WITHIN its span -- never the strongest
        # unrelated construction elsewhere in the text (a trailing ISO literal
        # the range does not even consume must not launder its score in).
        within = [c for _, c in scored
                  if _within(c.span, rspan)]
        rconf = round(max([c.confidence for c in within], default=0.9)
                      * branch_prior(range_reading.construction)
                      * min((REASON_CONFIDENCE[r]
                             for r in range_reading.reasons), default=1.0), 4)
        # endpoints strictly inside the range stay as runner-ups
        scored = [(rk, c) for rk, c in scored
                  if not _same_span(c.span, rspan)]
        # rank the range STRICTLY first (-1): it must beat a meridiem-blind
        # subtractive clock_time reading of the same phrase ("5 to 9 am") that
        # would otherwise tie on confidence and win by insertion order.
        scored.append(((-1,), Candidate(rspan, range_reading.remainder, rconf,
                                        range_reading.construction,
                                        range_reading.chars,
                                        range_reading.reasons)))
    scored.sort(key=lambda e: e[0])
    if scored and scored[0][1].reasons:
        # the reading extract_timespan returns moves ahead of the weak
        # primary
        got = _yielded_reading(text, lang, anchor, None, (), scale,
                               frozenset(refuse))
        plain = next((e for e in scored[1:]
                      if got is not None and not got.reasons
                      and e[1].span == got.span), None)
        if plain is not None:
            scored.remove(plain)
            scored.insert(0, plain)
    return [c for _, c in scored[:limit]]


#: the rules that give a reading a reason from its neighbour tokens:
#: ``(predicate, reason)``, where ``predicate(tokens, match, spec) -> bool``
_REASON_RULES = (
    (_habitual_holiday_veto, Reason.HABITUAL),
    (_name_cue_veto, Reason.PROPER_NAME),
    (_capital_name_veto, Reason.PROPER_NAME),
)
