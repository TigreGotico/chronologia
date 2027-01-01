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
import json
import os
import re
import threading
import unicodedata
from contextvars import ContextVar
from datetime import MAXYEAR, MINYEAR, datetime, timedelta
from dataclasses import dataclass, field, replace
from typing import Dict, List, NamedTuple, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan, WideDuration
from chronologia.langtag import resolve_tag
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
                                         _connector_span,
                                         alarm_marker_span, follows_place_noun,
                                         is_date_part, ranks_day,
                                         is_alarm_bare_range,
                                         joins_no_hours,
                                         week_idiom_state)
from chronologia.extract.model import (LangSpec, Reason, Resolution, Token)
from chronologia.extract.normaliser import TemporalNormaliser
from chronologia.extract.numfold_roman import _candidate_value
from chronologia.extract.pipeline import (consumed_extent, consumed_pieces,
                                          fold_tokens, join_extents,
                                          opens_after_night, prematch_tokens,
                                          render_remainder, require_text)
from chronologia.extract.resolver import (DATE_CONSTRUCTIONS, Resolver,
                                              _daypart_band,
                                              _daypart_pm_side,
                                              _daypart_wraps_midnight,
                                              _small_night_hour,
                                              _hour_in_daypart,
                                              compose_date_clock,
                                              compose_date_daypart,
                                              compose_daypart_clock,
                                              ends_named_day,
                                              evening_or_night_word,
                                              daypart_follows_evening,
                                              _WEEK_START, _week_span)
from chronologia.extract.tokenizer import (Tokenizer, _ISO, _NUMDATE_ANY,
                                           _SLASHFRAC)
from chronologia.extract.vetoes import (
    _MONTH_PART_CONSTRUCTIONS,
    _REASON_RULES,
    _SENTENCE_ENDS,
    _SUBDAY_OFFSET_UNITS,
    _candidate_veto,
    _core_veto,
    _exclusion_governing_veto,
    _impossible_date_veto,
    _is_day_month_name,
    _mark,
    _marks,
    _opens_minutes_to,
    _refused,
    _sentence_boundary_between,
    counts_days,
    part_of_day_clock,
    persistive_until_today)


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
        anchor = anchor.replace(tzinfo=None)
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
            clk_match, clk_res = clocks[0]
            merged = compose_date_clock(
                dates[0][1], clk_res,
                ends_named_day(self.spec, clk_match, clk_res))
            second = clk_match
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


@functools.lru_cache(maxsize=None)
def _region_conventions(code: str) -> dict:
    """The ``region_conventions`` block of ``locale/<code>/lang.json``."""
    path = os.path.join(LOCALE_DIR, code, "lang.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("region_conventions", {})


def _timespan_engine(lang: str) -> "DateTimeEngine":
    """Return the memoised :class:`DateTimeEngine` for ``lang``.

    Lazy and cached: the locale is loaded and compiled on first use and never
    again.  Raises :class:`NotImplementedError` for languages that have no
    engine locale data (``chronologia/locale/<code>/lang.json``).
    """
    region = resolve_tag(lang)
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
    region_conv = _region_conventions(code).get(region[len(code) + 1:], {})
    hemisphere_override = region_conv.get("hemisphere")
    season_year_override = region_conv.get("season_year")
    cache_key = (region if dmy_override is not None or week_override is not None
                 or number_lang is not None or hemisphere_override is not None
                 or season_year_override is not None
                 else code)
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
            if hemisphere_override is not None:
                conv = replace(conv, hemisphere=hemisphere_override)
            if season_year_override is not None:
                conv = replace(conv, season_year=season_year_override)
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
    key = resolve_tag(lang)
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
    "business_days", "weekday_count", "weekday_after_next", "weekend_after_next",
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


def _match_bound_at(tokens, i, surfaces, spec):
    """:func:`_match_conn_at`, but the article that ends a connector goes to
    the day after it: "ata o día 7" is "ata" and "o día 7".

    Only for a language whose day with no month needs its article
    (``closed_orders``)."""
    k = _match_conn_at(tokens, i, surfaces)
    if (k > 1 and i + k < len(tokens)
            and "closed_orders" in spec.construction_flags.get(
                "month_day_ref", {})
            and (tokens[i + k].text in spec.connectors.get("day_label", ())
                 or tokens[i + k].is_number and tokens[i + k - 1].text
                 in spec.connectors.get("day_article", ()))
            and [t.text for t in tokens[i:i + k - 1]] in surfaces):
        return k - 1
    return k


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
        k = _match_bound_at(tokens, p, to_surf, spec)
        # an English default that the language spells as a number is the
        # number: Danish "klokken to" is two o'clock
        if k == 1 and tokens[p].text not in own \
                and fold_tokens((tokens[p],), spec, text)[0].is_number:
            k = 0
        # the "до" of "до н. э." and the "a" of "a. C." are parts of the mark
        if k and (_connector_span("bc", tokens, p, spec)
                  or (len(tokens[p].text) == 1 and tokens[p].trailing_dot)):
            k = 0
        # "at ten minutes to six" is one clock time, "in 10 minutes to call" is not
        if k and spec.minutes_to_after \
                and tokens[p - 1].text in spec.connectors.get("minute", ()) \
                and (_names_hour(tokens[p + k:p + k + 1], spec, text)
                     or any(t.text in spec.clock_landmarks for t in tokens[p + k:p + k + 1])):
            count = p - 2
            while count > left_start and tokens[count - 1].is_number:
                count -= 1
            if _opens_minutes_to(tokens, count, spec):
                k = 0
        if k == 1 and _is_start_clock(tokens, left_start, p, to_surf, spec):
            k = 0
        if k and p + k < n:                       # word connector, right non-empty
            if not _ntolast_interior(tokens, p, k, spec, text):
                return p, k
        # ru "2-3 дня" is two or three days
        if _dash_between(tokens, p, text) and not (
                spec.counted_meridiems and p + 1 < n
                and tokens[p + 1].text in spec.meridiems
                and tokens[p - 1].text not in spec.meridiems):
            return p, 0                           # right is tokens[p:]
    return None


def _is_start_clock(tokens, left_start, p, to_surf, spec):
    """Whether the "to" word at ``p`` is the "at" of the start: "du 5 juin à 9h
    jusqu'au 6 juin".  A day with no hour stands before it, only the words of a
    clock stand between it and the next "to" word, and an end follows that."""
    words = spec.connectors
    start = tokens[left_start:p]
    day = next((i for i, t in enumerate(start) if _is_day_word(t, spec)
                or t.text in spec.named_days or t.is_number and i and
                start[i - 1].text in words.get("day_article", ())), None)
    if tokens[p].text not in words.get("at", ()) or day is None:
        return False
    # "dalle 9 di sabato alle 18 fino a giugno": the start has its hour
    numbers = sum(t.is_number or t.text[:1].isdigit() for t in start[:day])
    if numbers > any(w in spec.months for w in start[day].text.split()):
        return False
    numbered = start[day].is_number and not any(
        t.text in spec.months for t in start[day + 1:])
    of_clock = frozenset().union(
        spec.clock_landmarks, spec.clock_fractions, spec.meridiems,
        *(words.get(name, ()) for name in ("article", "oclock", "of", "and")))
    hour = None
    for i in range(p + 1, len(tokens) - 1):
        t = tokens[i]
        if t.break_before:
            return False
        k = _match_bound_at(tokens, i, to_surf, spec) if hour else 0
        if k:
            return _is_range_end(tokens, i + k, hour, spec, any(
                w.text in spec.weekdays for w in start), numbered)
        if (t.is_number or t.mention is not None or t.text[:1].isdigit()
                or t.text in spec.clock_landmarks):
            hour = hour or i
        elif t.text not in of_clock:
            return False
    return False


def _is_range_end(tokens, i, hour, spec, weekday, numbered):
    """Whether the words from ``i`` name the end of a range whose start has its
    clock at ``hour``: a date with its month, a weekday when the start has a
    ``weekday`` too, a clock, or a number and a clock when the start is a
    ``numbered`` day.  "au 8 rue des Lilas" and "al 3 piano" do not."""
    words = spec.connectors
    marks = words.get("oclock", ())
    glue = frozenset().union(
        marks, *(words.get(name, ())
                 for name in ("article", "at", "date_lead")))
    first = i
    while i < len(tokens) and tokens[i].text in glue:
        i += 1
    if i < len(tokens) and tokens[i].text in spec.weekdays:
        if weekday:
            return True
        i += 1
    if i >= len(tokens):
        return False
    t = tokens[i]
    if t.text in spec.clock_landmarks or re.match(r"\d+:\d", t.text):
        return True
    if not t.is_number:
        return False
    rest = list(tokens[i + 1:i + 4])
    # "hasta el 26 a las 10", and not "au 8 à 2 minutes de la gare"
    if rest and (rest[0].text in marks or rest[0].text in words.get("at", ())
                 and any(w.is_number for w in rest[1:])
                 and (numbered or tokens[i - 1].text
                      in words.get("day_article", ()))):
        return True
    if rest and rest[0].char_start == t.char_end:   # "1er juin"
        del rest[0]
    elif rest and rest[0].text in words.get("of", ()):
        del rest[0]
    if rest and rest[0].text in spec.months:
        return True
    # a bare number is an hour behind the word that the start has before its
    # hour: "a las 9 hasta las 18"
    return (i > first and tokens[i - 1].text == tokens[hour - 1].text
            and tokens[hour + 1].text not in marks)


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


def _with_hour_lead(lead, sub, spec):
    """The range end ``sub`` behind an "at" word, when ``lead``, the word
    before it, holds the article of its hour: "dalle 9 del 5 giugno" starts at
    "alle 9 del 5 giugno".  With no such word the number beside the date is no
    clock."""
    if not {lead.text, f"{lead.text} {sub[0].text}"} & spec.hour_leads:
        return sub
    at = min(spec.hour_leads & spec.connectors["at"])
    return (replace(lead, text=at, raw=at), *sub)


def _day_before_range(text, prefix_tok, engine, anchor):
    """The day that the words before a range's lead name.

    "monday between 10 and 11 am", "in two days a meeting from 8 to 10": the
    first date in them is one whole day.  The result is ``(day, last)``:
    ``day`` is ``None`` or ``(midnight of that day, the tokens that name it,
    the tokens before them, the tokens after them)``, and ``last`` is the
    offset where the first date of ``prefix_tok`` ends.  The words that open
    the day fold as they do for any date (:func:`_fold_date_article`): "on
    monday" takes its "on", and the "on" of "turn the lights on tomorrow"
    stays with the verb."""
    folded = fold_tokens(tuple(prefix_tok), engine.spec, text)
    core = _resolve_core(folded, engine, anchor, text)
    if core is None:
        return None, None
    span, consumed = core
    last = max(t.char_end for t in folded if t.index in consumed)
    start, end = span.start_datetime, span.end_datetime
    if start is None or end is None or end - start != timedelta(days=1):
        return None, last
    midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
    # a count of days starts at the time of the anchor
    if start.time() not in (midnight.time(), anchor.time()):
        return None, last
    consumed = _fold_day_label(folded, consumed, engine.spec)
    consumed = _fold_date_article(folded, consumed, engine.spec, span)
    claimed = [p for p, t in enumerate(folded) if t.index in consumed]
    # no other word sits inside the day
    if not claimed or claimed != list(range(claimed[0], claimed[-1] + 1)):
        return None, last
    end = claimed[-1] + 1
    return (midnight, folded[claimed[0]:end], folded[:claimed[0]],
            folded[end:]), last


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
    core = _resolve_core(folded, engine, anchor, text)
    if core is None:
        return False
    span, consumed = core
    if span.end - span.start >= timedelta(days=1):
        return False
    return all(t.index in consumed
               for t in folded if t.char_start is not None)


def _frame_band(text, frame, engine, anchor, after):
    """The band a slice names when it is a whole daypart reference, else None.

    A slice with a number or a month names a date, not a daypart, and so does a
    weekday right ``after`` the range.

    "heute Nachmittag", "esta tarde", "this afternoon": the slice resolves in
    full to a span of two hours or more and less than one day.
    """
    spec = engine.spec
    if any(t.is_number or t.text in spec.months
           or after and t.text in spec.weekdays for t in frame):
        return None
    got = _range_endpoint(text, frame, engine, anchor)
    if got is None or got[1]:
        return None
    span = got[0]
    if not timedelta(hours=2) <= span.end - span.start < timedelta(days=1):
        return None
    return span


def _fit_band(span, band):
    """``span`` moved onto the day of ``band`` so that it starts inside it, or
    else ends inside it: da "fra 9 til 11 i morgen formiddag", where
    "formiddag" opens at 10:00.

    A bare hour reads the first twelve-hour half; the band picks the half.
    The band end is inclusive: CLDR closes some afternoons at 17:00, and
    speakers still say "this afternoon from five".  Returns ``None`` when
    neither half fits the band or the span is half a day or longer.
    """
    if span.end - span.start >= timedelta(hours=12):
        return None
    moved = _rebase(span, band.start)
    halves = [DateSpan(moved.start + shift, moved.end + shift)
              for shift in (timedelta(0), timedelta(hours=12))]
    for half in halves:
        if band.start <= half.start <= band.end:
            return half
    for half in halves:
        # the end is one minute behind the last clock
        if band.start <= half.end - timedelta(minutes=1) <= band.end:
            return half
    return None


_MAX_RANGE_WORDS = 12
_WEEK_PHRASE_WORDS = 4
_TAIL_DATE_WORDS = 4
#: a clock says its hour in the first words of a range bound
_CLOCK_LEAD_WORDS = 4


def _on_24_hour_clock(sub, hour, spec):
    """Whether the words of a clock bound that reads as ``hour`` pin its half
    of the day: an am/pm word, or an hour written past 12 ("14:00", "halb
    23")."""
    return any(t.text in spec.meridiems or hour > 12 and (
        int(t.text.split(":")[0]) if _CLOCK_LITERAL.fullmatch(t.text)
        else t.value if t.is_number else None) in (hour, hour + 1)
        for t in sub)


def _words_at(tokens, pieces):
    """The ``tokens`` that stand at one of the offsets ``pieces``."""
    return [t for t in tokens if t.char_start is not None
            and any(a <= t.char_start and t.char_end <= b for a, b in pieces)]


def _half_is_open(sub, hour, spec):
    """Whether the words of a clock that reads as ``hour`` leave its half of the
    day open: "8:00" and "half past eight", but not "8 pm", "08:00", "20:00",
    "24:00" or "noon"."""
    fixed = {*spec.dayparts, *spec.clock_landmarks}
    return not (_on_24_hour_clock(sub, hour, spec)
                or any(t.text in fixed or t.text.startswith(("0", "24"))
                       for t in sub)
                or any(p in fixed for p in _phrases(sub)))


def _names_part_of_day(word, spec):
    """Whether ``word`` is an evening or the like, not an am/pm in two letters."""
    return word in spec.dayparts or word in spec.meridiems \
        and sum(map(str.isalpha, word)) > 2


def _next_face(span, start):
    """The clock ``span`` at the first time after ``start`` that a dial with
    twelve hours shows it: "8:00" after 18:30 is 20:00."""
    half = timedelta(hours=12)
    moved = _rebase(span, start)
    while moved.start <= start:
        moved = DateSpan(moved.start + half, moved.end + half)
    while moved.start - half > start:
        moved = DateSpan(moved.start - half, moved.end - half)
    return moved


def _starts_before(span, band):
    """Whether the clocks of ``span`` start before the part of the day ``band``
    opens."""
    span, band = _align_awareness(span, band)
    return span.start < band.start


def _ends_in_band(tokens, read, spec):
    """Whether only small words stand between the range ``read`` and the part of
    the day right behind ``tokens``.  In "from 10 to 18, saturday from 10 to 2 |
    in the afternoon" the word is of another range."""
    small = {w for key in ("at", "article", "of", "in", "date_lead")
             for w in spec.connectors.get(key, ())}
    return all(t.text in small for t in tokens if t.char_start >= read[2][1])


def _read_framed(text, tokens, engine, anchor, scale_mode, band, after=False):
    """``(span, read)``: the clock range of ``tokens`` moved into ``band``, whose
    word is right ``after`` the end or before the range."""
    read = _extract_plain_range(text, tokens, engine, anchor, scale_mode,
                                in_band=True)
    if read is None or not all(
            b is not None and b.span.end - b.span.start < timedelta(days=1)
            for b in read[3:5]):
        return None
    folded = fold_tokens(tuple(tokens), engine.spec, text)
    # "la tarde | del viernes de 4 a 6": the range has a day of its own
    if _names_day(_read_words(folded, read), engine.spec):
        return None
    # "tonight from 9:30 to 1 CET": the band is on the clock of the range
    bounds, band = _align_awareness(read[0], band)
    span = _fit_band(bounds, band)
    last = _align_awareness(read[4].span, band)[0]
    right = _words_at(folded, read[4].pieces)
    if span is not None and not after \
            and any(t.text in engine.spec.meridiems for t in right) \
            and span.end.hour != last.end.hour:
        # "friday evening from 7 to 9 am": the end keeps its own half
        span = None
    left = _words_at(folded, read[3].pieces)
    of_day = _starts_on_days(tokens, left, engine.spec)
    if _hour_24(folded, last, read[4].pieces) \
            and _bare_hour_pos(left, engine.spec) is not None:
        # "friday evening from 8 to 24:00": the end is the midnight that ends
        # the day of the band
        first = _fit_band(_align_awareness(read[3].span, band)[0], band)
        return None if first is None else (DateSpan(
            first.start, _rebase(last, first.start + timedelta(days=1)).end),
            read)
    if span is None:
        span = None if after or of_day else _from_band(
            folded, read, bounds, band, engine.spec)
        return None if span is None else (span, read)
    if not (after or of_day) and span.start < band.start:
        # "friday evening from 10 to 7": 22:00 is in the evening too
        span = _from_band(folded, read, bounds, band, engine.spec) or span
    parts = engine.spec.meridiems.keys() | engine.spec.dayparts
    # ca "de 8 del matí a 10 | de la nit": the start keeps its own half
    if any(t.text in parts for t in left) \
            and span.start != _rebase(bounds, band.start).start:
        return None
    # "from 1 in the afternoon to 3 | in the afternoon": the start has its own
    # half, so the word is of the end and names no day.  A range that is over
    # is the one of the next day
    if after and span.start >= band.start \
            and any(t.text in engine.spec.meridiems for t in left) \
            and span.end.replace(tzinfo=None) <= anchor.replace(tzinfo=None):
        return None
    end = _rebase(last, band.start).start
    if end.hour >= 13 and span.start != _rebase(bounds, band.start).start:
        pinned = any(_on_24_hour_clock(
            _words_at(folded, bound.pieces),
            bound.span.start.hour, engine.spec) for bound in read[3:5])
        # the band moves no pinned bound, and an end inside the band of its
        # own word is in its half already ("de 8 a 5 de la tarde")
        if pinned or after and band.start <= end <= band.end:
            return None
    return span, read


def _starts_on_days(tokens, left, spec) -> bool:
    """Whether the start ``left`` of the range ``tokens`` is a day of the month
    and no clock: "la nuit | du 24 à 23h", or pt "a noite | de 24 para 25 às
    23h", whose two numbers also read as 24:00 less 25 minutes."""
    joins = spec.connectors.get("day_range_to", ())
    return bool(left) and left[0].is_number and bool(
        _match_conn_at(tokens, 0, _conn_surfaces(spec, "day_range_from", ()))
        or any(a.text in joins and b.is_number for a, b in zip(left, left[1:])))


def _from_band(folded, read, bounds, band, spec):
    """The range ``read`` of ``folded`` with only its start in the ``band`` in
    front of it: "friday morning from 6:30 to 8 pm", "friday night from 11:30
    to 6:00".  ``None`` when the start is not in the band."""
    first, last = (_align_awareness(b.span, band)[0] for b in read[3:5])
    left, right = (_words_at(folded, bound.pieces) for bound in read[3:5])
    minute = timedelta(minutes=1)
    if not first.end - first.start == last.end - last.start == minute:
        return None
    half, day = timedelta(hours=12), timedelta(days=1)
    first = _rebase(first, band.start)
    # "friday evening from 10": an evening lasts until midnight
    midnight = band.start.replace(hour=0, minute=0, second=0) + day
    until = max(band.end, midnight) if band.start.hour >= 17 else band.end
    if not _half_is_open(left, first.start.hour, spec):
        # "friday evening from 7 pm to 9 am"
        span = _rebase(bounds, band.start)
        return span if band.start <= span.start <= until else None
    start = next((at for shift in (-half, timedelta(0), half)
                  if band.start <= (at := first.start + shift) <= until), None)
    if start is None:
        return None
    end = _next_face(last, start) if _half_is_open(
        right, last.start.hour, spec) else _roll_after(
            _rebase(last, start), start, day)
    return DateSpan(start, end.end)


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
    days = set(spec.named_days) - set(spec.meridiems)
    bands = {}      # a frame's band does not depend on the lead
    by_words = {}   # and the same words read the same at each place
    for i in range(n):
        if not _match_conn_at(tokens, i, leads):
            continue
        frames = [(i - k, i) for k in (5, 4, 3, 2, 1) if i >= k]
        frames += [(j, j + k) for j in range(i + 2, n) for k in (4, 3, 2, 1)
                   if j + k <= n]
        for lo, hi in frames:
            if not any(lo <= m < hi for m in marks):
                continue
            after = lo > i
            if (lo, hi) not in bands:
                frame = (text[tokens[lo].char_start:tokens[hi - 1].char_end],
                         after)
                if frame not in by_words:
                    by_words[frame] = _frame_band(
                        text, tokens[lo:hi], engine, anchor, after)
                bands[lo, hi] = by_words[frame]
            band = bands[lo, hi]
            if band is None:
                continue
            # "at night tomorrow", da "i | morgen" (tomorrow): the day after
            # the range, not a band
            if after and any(
                    " ".join(t.text for t in tokens[m:hi]) in days
                    and not tokens[m].break_before
                    for m in (lo - 1, *range(lo + 1, hi))):
                continue
            got = stop = None
            closed = False
            if after:
                got = _read_framed(text, tokens[i:lo], engine, anchor,
                                   scale_mode, band, after=True)
                stop = hi
                if got is not None and _starts_before(got[0], band) \
                        and not _ends_in_band(tokens[i:lo], got[1], spec):
                    continue
                # "from 9:00 to 18:00 on friday, | from 10 to 3 in the
                # afternoon on saturday": the range in front is the first one
                if got is not None and i and _starts_before(got[0], band) \
                        and _extract_plain_range(text, tokens[:i], engine,
                                                 anchor, scale_mode):
                    return None
            else:
                # a daypart before the lead: the range is the shortest slice
                # that reads, grown while it reads the same clocks and leaves
                # no word; a zone after the end belongs to the range.
                for end in range(i + 3, min(n, i + _MAX_RANGE_WORDS) + 1):
                    read = _read_framed(text, tokens[i:end], engine, anchor,
                                        scale_mode, band)
                    if got is not None:
                        if read is None or read[1][1] != got[1][1]:
                            break
                        longer, shorter = _align_awareness(read[0], got[0])
                        if longer != shorter:
                            break
                    if read is not None:
                        got, stop = read, end
                # "friday morning from 6:30 to 8 | in the evening": the word
                # behind the end is the half of the end.  In "from 7 to 9 |
                # morning run saturday" it is of the next phrase
                for end in range(stop + 1, min(n, stop + 4) + 1) if got else ():
                    word = tokens[end - 1]
                    if word.break_before:
                        break
                    closed = (end == stop + 1 and word.text in spec.dayparts
                              and (_more_words_behind.get() if end == n
                                   else not tokens[end].break_before))
                    if closed:
                        break
                    if word.text in words:
                        read = _read_framed(text, tokens[i:end], engine, anchor,
                                            scale_mode, band)
                        if read is not None and not read[1][1]:
                            got, stop = read, end
            if got is None:
                continue
            if after:
                dated = _range_before_day(text, tokens, i, hi, engine, anchor,
                                          scale_mode)
                if dated is not None:
                    return dated
            span, rest = got[0], got[1][1]
            right = got[1][4]
            if _starts_before(span, band):
                # the word tells only the half of the day: "am 5. Juli | abends
                # von 5 bis 7", "from 11 am to 1 in the afternoon | every
                # friday" leave a day over, and the clocks read without the word
                if any(_names_day(fold_tokens(tuple(part), spec, text), spec)
                       for part in (tokens[:i if after else lo],
                                    tokens[stop:])):
                    return None
                if after:
                    right = right._replace(
                        pieces=right.pieces + consumed_pieces(tokens[lo:hi]))
                # "from 9 to 11 | in the morning" names no day: a range that is
                # over is tomorrow, one that runs is on the day of its clocks.
                # da "fra 5 til 7 | i | aften" names today, as "i dag" does
                frame, now = tokens[lo:hi], anchor.replace(tzinfo=None)
                this = {name.split()[0] for name, day in spec.named_days.items()
                        if day == 0 and " " in name}
                if (after and span.start.replace(tzinfo=None) <= now
                        and tokens[lo - 1].text not in this
                        and not _names_day(frame, spec)
                        and not any(p in spec.rel_markers
                                    or p in spec.daypart_today_words
                                    for p in _phrases(frame))):
                    if span.end.replace(tzinfo=None) <= now:
                        span = _rebase(span, span.start + timedelta(days=1))
                    else:
                        plain = _extract_plain_range(
                            text, tokens[i:hi], engine, anchor, scale_mode)
                        span = _rebase(span, (plain or got)[0].start)
            tail = render_remainder(text, list(tokens[stop:]))
            if not after and stop < n and not closed:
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
                    got[1][3], right)
    return None


def _second_range(text, tokens, engine, anchor):
    """Where the day of a second range starts: "tomorrow from 14:00 to 16:00 |
    friday from 9 to 11".  The first range has a day directly before it, or
    no date before it at all and a clause mark only before this day.  If not,
    the day can belong to either range and the answer is ``None``."""
    spec = engine.spec
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    joints = _conn_surfaces(spec, "to", _RANGE_TO) \
        + _conn_surfaces(spec, "until", ())
    openers = [(j, k) for j in range(len(tokens))
               if (k := _match_conn_at(tokens, j, leads))]
    front = None
    for j, k in openers[1:]:
        numbers = _cardinals_folded(tokens[j + k:j + k + 4], spec, text)
        # "в пятницу с 10 утра до 18:00"
        joint = 2 if (len(numbers) > 1
                      and numbers[1].text in spec.meridiems) else 1
        if not (numbers and numbers[0].is_number
                and _match_conn_at(numbers, joint, joints)):
            continue
        if front is None:
            front = _day_before_range(text, tokens[:openers[0][0]], engine,
                                      anchor)
            # "monday to friday from 9 to 5, saturday from 10 to 2"
            if front[1] is not None and (front[0] is None or front[0][3]):
                return None
        for i in range(max(openers[0][0] + 1, j - _TAIL_DATE_WORDS), j):
            # "from 9 to 11, on friday, from 2 to 4 people": the first range
            if front[0] is None and (not tokens[i].break_before
                                     or tokens[j].break_before):
                continue
            day = _range_endpoint(text, tokens[i:j], engine, anchor)
            if (day is not None and not day[1]
                    and day[0].end - day[0].start == timedelta(days=1)):
                return i
    return None


#: the most words in the hours of a range of days, with their "from"
_HOURS_WORDS = 10


def _hours_of_days(text, tokens, engine, anchor, scale_mode):
    """Where the hours or the count of a range of days start and end, the
    period behind them, and whether they are cut off: "monday to friday | from
    9 to 5 | next week".  The span is the range of days, and the hours stay in
    the remainder."""
    spec = engine.spec
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    to_word = _find_conn(tokens, _conn_surfaces(spec, "to", _RANGE_TO)
                         + _conn_surfaces(spec, "until", ()))
    if to_word is None:
        return None
    for j in range(sum(to_word) + 1, len(tokens) - 2):
        k = _match_conn_at(tokens, j, leads)
        if not k or j + k >= len(tokens):
            continue
        hour = tokens[j + k]
        if not (hour.is_number or hour.mention is not None
                or hour.text[:1].isdigit()
                or hour.text in spec.clock_landmarks):
            continue
        days = _extract_undated_range(text, tokens[:j], engine, anchor,
                                      scale_mode)
        if (days is None or days[2][1] != tokens[j - 1].char_end
                or not _is_whole_days(days[0])):
            # one reading: a long text can hold many such leads
            return None

        def period_behind(end):
            # "from 9 to 5. the week of june 15 we are closed"
            # a number of pl "od 9 do 17. W lipcu" keeps its dot
            if any(t.break_before or t.sentence_break_before
                   for t in tokens[j + 1:end + 1]):
                return None
            return _clause_date(text, tokens[end:], engine, anchor)

        end = _count_end(text, tokens, j, spec)
        if end is not None:
            period = period_behind(end)
            # "from 3 to 6 people in 2028" stays with its year
            return j, end, period, period is None
        # hours with no date of their own are hours of the anchor's day: "from 1
        # june to 30 june" and "from 9 am tomorrow to 5 pm friday" are dates.
        # At 14:00 "from 9 to 5" is tomorrow, so the hours are read at midnight
        midnight = anchor.replace(hour=0, minute=0, second=0, microsecond=0)

        def hours_of(words):
            hours = _extract_range(text, words, engine, midnight, scale_mode)
            if hours is None or not all(_is_sub_day(end.span)
                                        for end in hours[3:5]):
                return None
            start, end = hours[0].start_datetime, hours[0].end_datetime
            if (start.date() != anchor.date()
                    or end - start > timedelta(days=1, minutes=1)):
                return None
            return hours
        # the longest hours: "from 9 am to 5 pm | next week"
        for end in range(min(len(tokens), j + _HOURS_WORDS) - 1, j + k + 2, -1):
            period = period_behind(end)
            hours = period and hours_of(tokens[j:end])
            if hours and hours[2][1] == tokens[end - 1].char_end:
                return j, end, period, hours_of(tokens[j:]) is not None
        return (j, None, None, True) if hours_of(tokens[j:]) else None
    return None


def _count_end(text, tokens, start, spec):
    """Where the count that opens ``tokens[start:]`` ends, or ``None``: "from 3
    to 6 people | next week"."""
    words = fold_tokens(tuple(tokens[start:]), spec, text)
    if any(t.char_start is None for t in (*words, *tokens[start:])):
        return None     # a word that another range end lent
    # the fold takes the "a" out of oc "2 a 4"
    words = tuple(sorted(words + tuple(
        t for t in tokens[start:] if not any(
            w.char_start <= t.char_start < w.char_end for w in words)),
        key=lambda t: t.char_start))
    numbers = [i for i, t in enumerate(words) if t.is_number][:2]
    if len(numbers) < 2 or numbers[1] + 1 == len(words):
        return None
    noun = words[numbers[1] + 1]
    if noun.text not in spec.counted_noun \
            or not joins_no_hours(words, numbers[1], spec):
        return None
    return next(i for i in range(start, len(tokens))
                if tokens[i].char_end == noun.char_end) + 1


def _clause_date(text, tokens, engine, anchor):
    """The date of a day or longer in the clause that opens ``tokens``, and
    where the clause ends: a clause mark, an "and" or one more range."""
    spec = engine.spec
    stops = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN) \
        + _conn_surfaces(spec, "and", _RANGE_AND)
    end = next((i for i, t in enumerate(tokens)
                if i and t.break_before or _match_conn_at(tokens, i, stops)),
               len(tokens))
    if not end:
        return None
    date = _resolve_core(fold_tokens(tuple(tokens[:end]), spec, text), engine,
                         anchor, text)
    return None if date is None or _is_sub_day(date[0]) else (date[0], end)


def _is_whole_days(span):
    """Whether ``span`` is more than one whole day."""
    start, end = span.start_datetime, span.end_datetime
    return (start is not None and end is not None
            and start.time() == end.time() == datetime.min.time()
            and end - start > timedelta(days=1))


def _extract_range(text, tokens, engine, anchor, scale_mode="short"):
    """The range of ``tokens``, on the day that frames it."""
    cut = _second_range(text, tokens, engine, anchor)
    if cut is None:
        hours = _hours_of_days(text, tokens, engine, anchor, scale_mode)
        if hours is not None:
            start, end, period, cuts = hours
            wide = None if period is None else _days_of_period(
                text, tokens, start, end, period, engine, anchor, scale_mode)
            if wide is not None:
                return wide
            cut = start if cuts else None
    if cut is not None:
        got = _extract_range(text, tokens[:cut], engine, anchor, scale_mode)
        if got is not None:
            rest = render_remainder(text, list(tokens[cut:]))
            return got[0], f"{got[1]} {rest}".strip(), *got[2:]
    # the undated reading comes first: the first refusal names the impossible
    # date of the sentence
    memo = {}
    undated = _extract_undated_range(text, tokens, engine, anchor, scale_mode,
                                     memo)
    return (_extract_dated_range(text, tokens, engine, anchor, scale_mode,
                                 undated, memo) or undated)


def _days_of_period(text, tokens, start, end, period, engine, anchor,
                    scale_mode):
    """The range of days in the period behind its hours or its count,
    ``tokens[start:end]``: "monday to friday from 9 to 5 next week".  ``None``
    when the days do not join the period, or start before it ("... in july",
    said in June)."""
    period, stop = period
    lo, hi = tokens[start].char_start, tokens[end - 1].char_end
    # spaces in place of the hours: the days and the period stand together
    got = _extract_range(text[:lo] + " " * (hi - lo) + text[hi:],
                         tokens[:start] + tokens[end:end + stop], engine,
                         anchor, scale_mode)
    first = period.start.replace(hour=0, minute=0, second=0, microsecond=0)
    if period.end - period.start == timedelta(days=7):
        # "in two weeks", said on a Wednesday, is seven days from a Wednesday
        first = _week_span(first, engine.spec.conventions.week_start).start
    if (got is None or not _is_whole_days(got[0]) or got[0].start < first
            or not got[2][0] < tokens[start].char_start
            or got[2][1] <= tokens[end].char_start):
        return None
    rest = render_remainder(
        text, list(tokens[start:end] + tokens[end + stop:]))
    return got[0], f"{got[1]} {rest}".strip(), *got[2:]


def _extract_dated_range(text, tokens, engine, anchor, scale_mode, undated,
                         memo):
    """A range of two clocks on the day in front of it, or ``None``:
    "monday between 10 and 11 am", "in two days a meeting from 8 to 10".

    ``undated`` is the range that the whole of ``tokens`` reads, and ``memo``
    holds the readings of its slices."""
    spec = engine.spec
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    joints = _conn_surfaces(spec, "to", _RANGE_TO) \
        + _conn_surfaces(spec, "until", ()) \
        + _conn_surfaces(spec, "to_clock", ()) \
        + _conn_surfaces(spec, "and", _RANGE_AND)
    # the words near the first range: up to the next lead or clause mark
    past = next((j for j, t in enumerate(tokens)
                 if undated is not None and t.char_start >= undated[2][1]),
                len(tokens))
    end = next((j for j in range(past, len(tokens))
                if tokens[j].break_before or _match_conn_at(tokens, j, leads)),
               len(tokens))
    # a date after the range is not part of it: the whole text reads it so
    if past < end < len(tokens):
        near = fold_tokens(tuple(tokens[past:end]), spec, text)
        date = _resolve_core(near, engine, anchor, text)
        if date is not None:
            used = _fold_date_article(near, date[1], spec, date[0])
            first = min(t.char_start for t in near if t.index in used)
            end = next(j for j, t in enumerate(tokens)
                       if t.char_end > first)
    withs = spec.connectors.get("with", ())
    dated = known = None
    # the first range of the text is the one that is dated
    for i in range(1, past):
        k = _match_conn_at(tokens, i, leads)
        # a lead such as "de" is common in prose, and the day before it is
        # costly to read: a clock and a joint must follow
        if not k or i + k >= len(tokens):
            continue
        last = min(i + _MAX_RANGE_WORDS, len(tokens))
        if not (any(_match_conn_at(tokens, j, joints)
                    for j in range(i + k + 1, last))
                or _TIGHT_DASH.search(text, tokens[i + k].char_start,
                                      tokens[last - 1].char_end)):
            continue
        # ru "с" is "with" too: "с Анной | с 8 до 10" has no clock at its first
        clock_end = next((j for j in range(i + k, last)
                          if tokens[i].text in withs
                          and _match_conn_at(tokens, j, leads)),
                         i + k + _CLOCK_LEAD_WORDS)
        if not any(t.is_number or t.text in spec.clock_landmarks
                   or any(c.isdigit() for c in t.text)
                   for t in fold_tokens(tuple(tokens[i + k:clock_end]), spec,
                                        text)):
            continue
        day, date_end = _day_before_range(text, tokens[:i], engine, anchor)
        # the first date of the text is the one that is read, and it is
        # complete when the words up to one more lead add nothing to it
        if date_end is not None and date_end == known:
            break
        known = date_end
        # "tomorrow I am off, | monday from 9 to 5": the clause of the range
        # has its own date
        clause = max((j for j in range(1, i) if tokens[j].break_before),
                     default=0)
        if clause and date_end is not None \
                and date_end <= tokens[clause].char_start:
            own, _ = _day_before_range(text, tokens[clause:i], engine, anchor)
            if own is not None:
                day = (*own[:2], (*tokens[:clause], *own[2]), own[3])
        if day is None:
            continue
        start, used, rest, apart = day
        # "friday a meeting | in the evening from 7 to 9": the range opens at
        # the part of the day that says its half
        at = i
        if undated is not None and _is_sub_day(undated[0]) \
                and used[-1].char_end < undated[2][0] < tokens[i].char_start:
            part = next(j for j, t in enumerate(tokens)
                        if t.char_start >= undated[2][0])
            words = tokens[part:i]
            # "friday I leave this evening from 7 to 9" has two days
            if _has_own_day(words, spec):
                continue
            # not the "from" of "friday I return from Paris, open from 7 to 9"
            if any(t.text in spec.dayparts for t in words) \
                    and not any(t.break_before
                                for t in tokens[part + 1:i + 1]):
                at = part
                apart = [t for t in apart if t.char_start < undated[2][0]]
        got = _range_on_day(text, tokens[at:end], engine, anchor, start,
                            scale_mode, memo)
        # the last lead with a day wins: "domingo de ramos de 9 a 11" has the
        # lead word in the name of its day
        dated = None
        if (got is not None and _is_clock_pair(text, tokens[i:], got, spec)
                and (not apart
                     or (_is_read_at(undated, got)
                         or _has_clock_word(text, tokens[i:], got, spec))
                     and not _is_excluded_or_bound(text, rest, used, spec)
                     and _is_range_of_day(text, used, apart, tokens[at:], got,
                                          engine, anchor))):
            span, rem, ext, left, right = got
            before = render_remainder(text, [*rest, *apart])
            if end < len(tokens):
                a, b = tokens[end - 1], tokens[end]
                # an unread word before the cut keeps its comma
                unread = rem.endswith(text[a.char_start:a.char_end])
                rem += (text[a.char_end:b.char_start] if unread else " ") \
                    + render_remainder(text, list(tokens[end:]))
            dated = (span, f"{before} {rem.strip()}".strip(),
                     join_extents(ext, consumed_extent(used)), left, right)
    return dated


def _is_read_at(undated, got):
    """Whether the text gives the clock range ``got`` without its day too."""
    return (undated is not None and undated[2] == got[2]
            and _is_sub_day(undated[0]))


def _has_clock_word(text, tokens, got, spec):
    """Whether a word of the range ``got`` says that its numbers are clocks:
    "de 6 a 8 de la tarde", "de 14h à 16h", but not "de 5 a 7"."""
    joints = {w for key, words in (
        ("from", _RANGE_FROM), ("between", _RANGE_BETWEEN), ("to", _RANGE_TO),
        ("until", ()), ("to_clock", ()), ("and", _RANGE_AND))
        for surface in _conn_surfaces(spec, key, words) for w in surface}
    pieces = got[3].pieces + got[4].pieces
    words = [t for t in fold_tokens(tuple(tokens), spec, text)
             if t.char_end <= got[2][1] and not t.is_number
             and t.text not in joints]
    read = [t for t in words
            if any(a <= t.char_start and t.char_end <= b for a, b in pieces)]
    # an unread word names what is counted: "from exit 5 to exit 7"
    return bool(read) and all(
        t in read or t.text in spec.connectors.get("article", ())
        for t in words)


def _is_excluded_or_bound(text, before, day, spec):
    """Whether the words ``before`` the ``day`` leave it out or make it a
    bound: "every day except monday", "until friday"."""
    tokens = (*before, *day)
    until = _conn_surfaces(spec, "until", _RANGE_UNTIL)
    # sv "till och med på fredag" is "even on friday"
    if day[0].text in spec.connectors.get("date_lead", ()):
        until = [words for words in until if len(words) == 1]
    marks = (_unambiguous_lead(spec, _conn_surfaces(spec, "from", _RANGE_FROM))
             + until
             + _conn_surfaces(spec, "since", _RANGE_SINCE)
             + _conn_surfaces(spec, "before", ())
             + _conn_surfaces(spec, "after", ())
             + [[w] for w in spec.exclusion_bound_guards])
    texts = [t.text for t in before]
    return (any(texts[-len(words):] == words for words in marks)
            or _exclusion_governing_veto(tokens, {t.index for t in day}, text,
                                         spec))


def _is_range_of_day(text, day, apart, tokens, got, engine, anchor):
    """Whether the range ``got`` that opens ``tokens`` is on the ``day`` that
    the words ``apart`` keep from it: "tomorrow | I have a meeting | from 6 to
    8 pm".  It is where one clock is, and no other date is near."""
    # "closed on sunday, open from 9 to 5": the comma after a day that does not
    # open the text ends its clause
    if apart[0].break_before and text[:day[0].char_start].strip():
        return False
    size = sum(t.char_start < got[2][1] for t in tokens)
    # de "von 14:00 bis 16:00 | Uhr"
    size += (size < len(tokens) and tokens[size].text
             in engine.spec.connectors.get("oclock", ()))
    # ru "с" is "from", "since" and "with": "встреча с Анной с 8 до 10"
    joins = ("and", "or", "to", "between", "until") \
        if "with" in engine.spec.connectors else _SEPARATOR_KEYS
    return (_closes_clause_of((*apart, *tokens), 0, len(apart),
                              len(apart) + size, engine.spec, joins)
            and all(_resolve_core(fold_tokens(tuple(part), engine.spec, text),
                                  engine, anchor, text) is None
                    for part in (apart, tokens[size:])))


def _is_clock_pair(text, tokens, got, spec):
    """Whether the range ``got`` that opens ``tokens`` is a pair of clocks.

    A lead that also means "of" opens other phrases too. "mañana de 3 a 5
    personas" counts people: two bare numbers are clocks only when they end
    the clause. A number that no bound reads ("das 9 às 12 e das 14 às 18")
    is in a second range."""
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    if _match_conn_at(tokens, 0, _unambiguous_lead(spec, leads)):
        return True
    folded = fold_tokens(tuple(tokens), spec, text)
    inside = [t for t in folded if t.char_end <= got[2][1]]
    pieces = got[3].pieces + got[4].pieces
    # with a start that has no words, the numbers of both bounds are left over
    if got[3].pieces and any(
            t.is_number and not any(a <= t.char_start and t.char_end <= b
                                   for a, b in pieces) for t in inside):
        return False
    after = folded[len(inside):]
    joints = {w for c in leads + _conn_surfaces(spec, "to", _RANGE_TO)
              + _conn_surfaces(spec, "until", ()) for w in c}
    return (not after or after[0].break_before
            or any(not t.is_number and t.text not in joints for t in inside))


def _range_on_day(text, tokens, engine, anchor, start, scale_mode, memo=None):
    """The range that opens ``tokens`` read on the day that begins at
    ``start``, or ``None`` when an end has a day of its own."""
    alone = _extract_undated_range(text, tokens, engine, anchor, scale_mode,
                                   memo)
    if alone is None or alone[2][0] != tokens[0].char_start:
        return None
    spec = engine.spec
    read = _read_words(fold_tokens(tuple(tokens), spec, text), alone)
    # "this afternoon" moves with the anchor and still means today, and a clock
    # range can drop the weekday of its end
    own_day = _has_own_day(read, spec)
    clocks = _is_sub_day(alone[3].span) and _is_sub_day(alone[4].span)
    s0, e0 = alone[0].start_datetime, alone[0].end_datetime
    if s0 is None or e0 is None:
        return None
    # wall clock: an end may carry a zone ("to 3:30 utc+2"), the day not
    s0, e0 = s0.replace(tzinfo=None), e0.replace(tzinfo=None)
    today = anchor.replace(hour=0, minute=0, second=0, microsecond=0,
                           tzinfo=None)
    if (clocks and not own_day and s0.hour
            and timedelta(0) <= s0 - today < timedelta(days=2)
            and _pins_clocks(read, alone, spec)):
        # the anchor chooses only the day of these clocks
        return _moved(alone, start - today - timedelta(days=(s0 - today).days))
    again = _extract_undated_range(text, tokens, engine, start, scale_mode,
                                   memo)
    if again is None:
        return None
    s, e = again[0].start_datetime, again[0].end_datetime
    if s is None or e is None:
        return None
    s, e = s.replace(tzinfo=None), e.replace(tzinfo=None)
    # an end that does not move with the anchor ("from now", "on friday") is on
    # a day of its own; "saturday from 24:00" starts on the midnight that ends
    # the day
    if (not start <= s <= start + timedelta(days=1) or e - e0 != s - s0
            or (s - s0) % timedelta(days=1)):
        return None
    # a range of dates keeps its own: "friday from june 5 to june 12"
    if not clocks and s != s0:
        return None
    return None if own_day and s != s0 else again


def _has_own_day(words, spec):
    """Whether ``words`` name a day or a part of the day of the anchor."""
    return _names_day(words, spec) or any(
        p in spec.rel_markers and p not in spec.clock_dirs
        for p in _phrases(words))


def _pins_clocks(read, got, spec):
    """Whether the words ``read`` of the clock range ``got`` say which half of
    the day each clock is in: a part of the day that leaves no word unread, or
    a 24-hour clock or an am/pm word on both."""
    if not got[1] and any(t.text in spec.dayparts for t in read):
        return True
    return all(_on_24_hour_clock(
        [t for t in read if any(a <= t.char_start and t.char_end <= b
                                for a, b in bound.pieces)],
        bound.span.start.hour, spec) for bound in got[3:5])


def _moved(got, shift):
    """The range ``got`` moved by ``shift``, a number of whole days."""
    span, left, right = (DateSpan(s.start + shift, s.end + shift)
                         for s in (got[0], got[3].span, got[4].span))
    return (span, *got[1:3], got[3]._replace(span=left),
            got[4]._replace(span=right))


def _range_before_day(text, tokens, lo, hi, engine, anchor, scale_mode):
    """The range ``tokens[lo:hi]`` on the day right after it, or ``None``:
    "from 10 to 12 at night on friday"."""
    if hi == len(tokens) or tokens[hi].break_before:
        return None
    spec = engine.spec
    leads = _conn_surfaces(spec, "from", _RANGE_FROM) \
        + _conn_surfaces(spec, "between", _RANGE_BETWEEN)
    small = {w for key in ("article", "of", "on")
             for w in spec.connectors.get(key, ())}
    # the day may follow a small word: "da tarde de amanhã", pl "w piątek w
    # przyszłym tygodniu"
    skip = tokens[hi].text in small
    for at, end in [(at, end) for end in range(
                        min(len(tokens), hi + _MAX_RANGE_WORDS), hi, -1)
                    for at in range(hi, min(hi + skip + 1, end))]:
        day = _range_endpoint(text, tokens[at:end], engine, anchor)
        if day is None or day[1]:
            continue
        start = day[0].start_datetime
        if start is None or day[0].end - day[0].start != timedelta(days=1):
            if skip and at == hi:
                continue
            return None
        # "from 9 to 5 | saturday from 10 to 3": the day of the next range
        if _match_conn_at(tokens, end, leads):
            behind = _extract_plain_range(
                text, tokens[end:end + _MAX_RANGE_WORDS], engine, anchor,
                scale_mode)
            if behind is not None and behind[2][0] == tokens[end].char_start:
                return None
        # de "am freitag | den 7. juli 2017": the date tells which friday
        for t in tokens[end:]:
            if t.text in spec.months:
                return None
            if not t.is_number and t.text not in small:
                break
        # "in 3 days" starts at the time of the anchor
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        got = _range_on_day(text, tokens[lo:hi], engine, anchor, start,
                            scale_mode)
        if got is None:
            return None
        span, rem, ext, left, right = got
        rem = " ".join(p for p in (
            render_remainder(text, list(tokens[:lo])), rem,
            render_remainder(text, list(tokens[end:]))) if p)
        return span, rem, join_extents(ext, day[4]), left, right
    return None


def _read_words(folded, got):
    """The words of the range ``got`` after its lead: the first word of ca "des
    de" is also short for "desembre"."""
    # a start that reads only the "vanmiddag" lent by the end has no words
    first = got[3].pieces[0][0] if got[3].pieces else got[2][0]
    return [t for t in folded
            if first <= t.char_start and t.char_end <= got[2][1]]


def _names_day(tokens, spec):
    """Whether ``tokens`` name a day: "saturday", "tomorrow", "in 3 hours".  A
    word that is also a part of the day (es "de la mañana") is read as that
    part, except as the first word (es "mañana a las 9")."""
    counts = set(spec.connectors.get("in", ())) - {
        w for key in ("at", "article") for w in spec.connectors.get(key, ())}
    days = set(spec.named_days) - set(spec.meridiems)
    return (any(_is_day_word(t, spec)
                or i and t.text.isdigit() and tokens[i - 1].text in counts
                for i, t in enumerate(tokens))
            or any(p in days for p in _phrases(tokens))
            or any(t.text in spec.named_days for t in tokens[:1]))


def _is_day_word(token, spec):
    """Whether ``token`` holds a weekday or a month.  A folded holiday is one
    token of more words: "14 juillet"."""
    return any(w in spec.weekdays or w in spec.months
               for w in token.text.split())


def _phrases(tokens):
    """The word sequences of ``tokens`` up to three words long."""
    words = [t.text for t in tokens]
    return {" ".join(words[i:j]) for i in range(len(words))
            for j in range(i + 1, min(i + 3, len(words)) + 1)}


def _plain_words(text):
    """The words of ``text`` in lower case, with no accents."""
    bare = (c for c in unicodedata.normalize("NFD", text.lower())
            if not unicodedata.combining(c))
    return re.findall(r"\w+", "".join(bare))


def _says_part_of_day(text, spec):
    """Whether ``text`` holds a trace of a word for a part of the day or for
    midnight, also inside a word or with an ending: "nightly", de
    "freitagnacht", cs "každou noc".  A named day is no trace: es "mañana"."""
    midnights = [w for w, minute in spec.clock_landmarks.items() if minute != 720]
    phrases = {tuple(_plain_words(phrase))
               for phrase in (*spec.dayparts, *spec.meridiems, *spec.tonight_words,
                              *spec.daypart_today_words, *midnights)}
    said = _plain_words(text)
    days = {" ".join(_plain_words(day)) for day in spec.named_days}
    for phrase in phrases:
        name = max(phrase, key=len)
        if len(name) == 1:  # "a.m."
            if f" {' '.join(phrase)} " in f" {' '.join(said)} ":
                return True
            continue
        stem = name[:-2] if len(name) > 5 else name[:-1]
        for word in said:
            if word not in days and (
                    word == name or len(stem) > 2 and stem in word
                    or len(word) > 2 and name.startswith(word)
                    and len(name) - len(word) < 3):
                return True
    return False


_WRITTEN_12 = re.compile(r"12[:.][0-5]\d")
_WRITTEN_1_TO_11 = re.compile(r"([1-9]|1[01])[:.][0-5]\d")


def _write_clock(tokens, i, clock, spec):
    """Put ``clock`` in the list ``tokens`` for the hour at ``i`` and its hour
    word."""
    behind = i + 1 < len(tokens) and tokens[i + 1].text \
        in spec.connectors.get("oclock", ())
    tokens[i:i + 1 + behind] = [replace(
        tokens[i], text=clock, raw=clock, is_number=False, value=None,
        mention=None, spelled="", char_end=tokens[i + behind].char_end)]


def _from_noon(text, tokens, engine, anchor, scale_mode, got):
    """The range ``got``, or its reading from noon where a bare 12 begins it, a
    bare hour from 1 to 11 ends it, and ``text`` names no part of the day:
    "from 12 to 1".  "12h", "02:00" and "03" are on the 24-hour clock."""
    if got is None or got[3] is None or got[4] is None:
        return got
    start, end = got[3].span.start, got[4].span.start
    if start.hour not in (0, 12) or not 0 < end.hour < 12:
        return got
    spec = engine.spec
    folded = fold_tokens(tuple(tokens), spec, text)

    def hour_in(bound, hour, written):
        return next((i for i, t in enumerate(folded)
                     if any(lo <= t.char_start < hi for lo, hi in bound.pieces)
                     and (t.is_number and t.value == hour
                          and text[t.char_start] != "0"
                          or spec.clock_landmarks.get(t.text) == hour * 60
                          or written.fullmatch(text[t.char_start:t.char_end]))),
                    None)
    first = hour_in(got[3], 12, _WRITTEN_12)
    last = hour_in(got[4], end.hour, _WRITTEN_1_TO_11)
    if first is None or last is None or _says_part_of_day(text, spec):
        return got
    later = list(folded)
    # the end first: a clock takes the hour word behind it, "12 heures"
    for i, hour, bound in (last, end.hour + 12, end), (first, 12, start):
        minute = 0 if folded[i].is_number else bound.minute
        _write_clock(later, i, f"{hour}:{minute:02d}", spec)
    noon = _extract_plain_range(text, tuple(later), engine, anchor, scale_mode)
    return noon if noon is not None and noon[1] == got[1] \
        and noon[0].start.hour == 12 \
        and noon[0].end.hour == got[0].end.hour + 12 else got


def _from_morning(text, tokens, engine, anchor, scale_mode, got):
    """The range ``got``, or its reading from the morning where an afternoon
    word behind it gave its half of the day to a start later than the end: nl
    "van 9 tot 5 uur 's middags" is 9:00 to 17:00, not 21:00 to 17:00."""
    if got is None or got[3] is None or got[4] is None:
        return got
    start, end = got[3].span.start.hour, got[4].span.start.hour
    if not 18 <= start < 24 or not 12 <= end <= 18 or start <= end:
        return got
    spec = engine.spec
    folded = list(fold_tokens(tuple(tokens), spec, text))
    left, right = ([i for i, t in enumerate(folded)
                    if any(lo <= t.char_start < hi for lo, hi in bound.pieces)]
                   for bound in got[3:5])

    def halves(bound):
        return [folded[i].text for i in bound
                if folded[i].text in spec.meridiems or folded[i].text in spec.dayparts]

    def bare(bound, hour):
        return next((i for i in bound if folded[i].is_number
                     and folded[i].value == hour), None)
    first = bare(left, start - 12)
    if first is None or bare(right, end - 12 or 12) is None or halves(left) \
            or not halves(right) or any(evening_or_night_word(spec, word)
                                        for word in halves(right)):
        return got
    before = f" {' '.join(_plain_words(text[:folded[first].char_start]))} "
    if any(evening_or_night_word(spec, word)
           and f" {' '.join(_plain_words(word))} " in before
           for word in (*spec.dayparts, *spec.meridiems)):
        return got
    _write_clock(folded, first, f"{start - 12}:00", spec)
    early = _extract_plain_range(text, tuple(folded), engine, anchor, scale_mode)
    # the words of the bounds, not the rest: "de winkel is open van 9 tot 5
    # uur 's middags" loses the words in front in the reading from 21:00
    return early if early is not None \
        and [bound and bound.pieces for bound in early[3:5]] \
        == [bound.pieces for bound in got[3:5]] \
        and early[0].start.hour == start - 12 \
        and early[0].end.hour == got[0].end.hour else got


def _extract_undated_range(text, tokens, engine, anchor, scale_mode, memo=None):
    """The range of ``tokens``, moved into the band of a daypart that frames
    it; of two readings with the same span, the one that leaves less unread."""
    plain = _extract_plain_range(text, tokens, engine, anchor, scale_mode, memo)
    plain = _from_morning(text, tokens, engine, anchor, scale_mode, plain)
    got = _extract_daypart_range(text, tokens, engine, anchor, scale_mode)
    if got is None:
        return _from_noon(text, tokens, engine, anchor, scale_mode, plain)
    if plain is None or plain[0] != got[0]:
        return got
    return min(plain, got, key=lambda read: len(read[1]))


def _extract_plain_range(text, tokens, engine, anchor, scale_mode="short",
                         memo=None, in_band=False):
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
    # the from-lead scan below, the lead branches and the reading on a named
    # day fold and compose the same slices more than once
    memo = {} if memo is None else memo

    def folded(sub):
        sub = tuple(sub)
        if sub not in memo:
            memo[sub] = _cardinals_folded(sub, spec, text)
        return memo[sub]

    def fold(sub):
        return fold_tokens(tuple(sub), spec, text)

    def clock_range(left_tok, right_tok):
        if _is_bare_pair(left_tok, right_tok, spec):
            number = right_tok[_bare_hour_pos(right_tok, spec, (1, 24))]
            # the fold can join both numbers ("twenty and two")
            words = folded(tokens)
            if any(t.char_start == number.char_start
                   and joins_no_hours(words, i, spec, in_band)
                   for i, t in enumerate(words)):
                return None
        key = (anchor, tuple(left_tok), tuple(right_tok))
        if key not in memo:
            memo[key] = _compose_clock_range(text, left_tok, right_tok,
                                             engine, anchor, shared_day,
                                             names_date, past_midnight)
        return memo[key]

    def past_midnight(left_tok, right_tok):
        start, end = endpoint(left_tok), borrowed(right_tok)
        dated = _names_day(right_tok, spec)
        if start is not None and not dated:
            # "from yesterday 11 pm to 6": the hour of the day of the start
            end = following(right_tok, start[0].start, _variant_endpoint) or end

        def bound(sub):
            return end if sub is right_tok else endpoint(sub)
        got = _compose_range(left_tok, right_tok, bound, borrowed, spec,
                             lambda sub: None, monthly, previous, daily,
                             following=following, holding=holding,
                             shared_day=shared_day, ends_day=ends_day,
                             hour_24=hour_24, dates_end_only=dates_end_only,
                             fold=fold)
        # "from 11 pm to 6 yesterday" starts today at 11 pm: no such range
        if got is not None and dated \
                and got[0].start - end[0].start > timedelta(days=1):
            return None
        return got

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
    # "dall'una" is a lead and "all'una" a joint: the short form is one only
    # before its hour
    for word, _hour in (p.split() for p in spec.hour_leads
                        & {f"{a.text} {b.text}" for a, b in zip(tokens, tokens[1:])}):
        if word in at_words:
            to_surf.append([word])
            lead_required.add(word)
        else:
            from_surf.append([word])
    fraction_marker_words = (set(spec.connectors.get("half", ()))
                             | set(spec.connectors.get("quarter_word", ())))

    def hour_led(lead_at, lead, p, k):
        # The two ends around the lead and the joint at ``p``.  "alle" joins
        # two hours only after a start that "dalle" opens; after "dal 5
        # giugno" or "da oggi" it is the clock of the start.  An end gets its
        # "at" word back when the sentence is one range: one hour at each end,
        # and a date at one of them or both.  An hour with no day stays bare.
        left, right = tokens[lead_at + lead:p], tokens[p + k:]
        led = lead and _with_hour_lead(tokens[lead_at + lead - 1], left, spec)
        hours = spec.connectors.get("oclock", ())
        if lead and led != left and left[-1].text in hours:
            # pt "das 22 horas às 6 da manhã", "das 9 horas às 17 horas"
            if any(t.text in hours for t in right):
                right = _with_hour_lead(tokens[p + k - 1], right, spec)
            return led, right
        if (not lead or led == left
                or any(t.text in spec.hour_leads for t in left + right)
                or not any(ep and names_date(side, ep[5], ep[0])
                           for side, ep in ((left, endpoint(left)),
                                            (right, endpoint(right))))):
            return left, right
        if any(_is_day_word(t, spec) or t.text in spec.named_days
               for t in left):
            left = led
        return left, _with_hour_lead(tokens[p + k - 1], right, spec)

    def endpoint(sub):
        key = (anchor, tuple(sub))
        if key not in memo:
            memo[key] = _range_endpoint(text, sub, engine, anchor,
                                        scale_mode=scale_mode)
        return memo[key]

    def previous(sub, start, bound):
        return _latest_reading(
            lambda at: _range_endpoint(text, sub, engine, at,
                                       scale_mode=scale_mode),
            anchor, start, bound)

    def following(sub, start, resolve=None):
        # the endpoint read from the day its range starts
        if not MINYEAR <= start.year <= MAXYEAR:
            return None
        at = anchor.replace(year=start.year, month=start.month, day=start.day,
                            hour=0, minute=0, second=0, microsecond=0)
        return _range_endpoint(text, sub, engine, at, resolve=resolve,
                               scale_mode=scale_mode)

    def holding(sub, start, end, ending):
        # the latest reading of a yearly endpoint before ``start``, when it
        # makes a range that holds the anchor and does not end earlier in the
        # month it starts in
        now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        for back in range(1, 9):
            if not MINYEAR <= start.year - back <= MAXYEAR:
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

    def daily(sub, days=2):
        # an endpoint that names no day: read two days later, it is the same
        # clock two days later (a weekday or a holiday moves by a week, a
        # year, or not at all).  Seven days later a weekday moves with it too,
        # and only a date does not
        here = endpoint(sub)
        try:
            other = anchor + timedelta(days=days)
        except OverflowError:
            # the last days of the calendar: read that much earlier
            other = anchor - timedelta(days=days)
        there = _range_endpoint(text, sub, engine, other,
                                scale_mode=scale_mode)
        return (here is not None and there is not None
                and abs(there[0].start - here[0].start) == timedelta(days=days))

    def names_date(sub, pieces, span):
        return _names_date(sub, pieces, span, endpoint, daily)

    def shared_day(left_tok, left_pieces, right_tok, right_span, pieces):
        return _shared_day(folded(left_tok), left_pieces, folded(right_tok),
                           right_span, pieces, endpoint, spec)

    def ends_day(sub, span):
        return _ends_day(text, sub, engine, anchor, span, dated=True)

    def dates_end_only(sub, kind, pieces):
        return _dates_end_only(folded(sub), kind, pieces, spec)

    def hour_24(sub, bound):
        return _hour_24(folded(sub), bound.span, bound.pieces)

    def after_daypart(lead_at, left_tok, right_tok, got):
        # "friday evening from 8 to 24:00": the 8 belongs to the evening
        return (lead_at > 0 and tokens[lead_at - 1].text in spec.dayparts
                and _bare_hour_pos(folded(left_tok), spec) is not None
                and hour_24(right_tok, got[4]))

    def ends_in_evening(left_tok, right_tok, got):
        """``got`` with its end moved into the afternoon or the evening that it
        starts in: "this evening until 9:30" ends at 21:30.

        Behind an evening only an end from 9 to 11 moves: "until 7:30" can also
        end a night shift.  The next day stays when the end is before the start
        ("this afternoon at 3 until 2:30"), when it is past ("this evening until 9:30"
        said at 22:00), and when the end has more words than its clock, because
        an unread one can name a day: "jusqu'à 9 heures le lendemain"."""
        start, end = got[3].span.start, got[4].span.start
        parts = [name for t in folded(left_tok)
                 if (name := spec.dayparts.get(t.text)) is not None
                 and _daypart_pm_side(name) and not _hour_in_daypart(name, 1)]
        in_afternoon = all(_hour_in_daypart(name, 15) for name in parts)
        if (not parts or not _crosses_midnight(got[0])
                or got[0].end - got[0].start >= timedelta(days=1)
                or not _is_sub_day(got[4].span) or hour_24(right_tok, got[4])
                or not (0 if in_afternoon else 9) <= end.hour < 12
                or start.hour >= end.hour + 12 or _more_words_behind.get()):
            return got
        words = folded(right_tok)
        words = words[:next((i for i, t in enumerate(words) if i and t.break_before), len(words))]
        clock = next((i for i in range(1, len(words) + 1)
                      if (at := endpoint(words[:i])) and not at[1]
                      and (at[0].start.hour, at[0].start.minute) == (end.hour, end.minute)), None)
        if (clock is None
                or words[clock:] and words[clock].text not in spec.connectors.get("and", ())):
            return got
        words = words[:clock]
        if (_names_day(words, spec)
                or any(t.text in spec.meridiems or t.text in spec.dayparts
                       or t.text.startswith("0")
                       or spec.units.get(t.text) == "day" for t in words)):
            return got
        span = DateSpan(got[0].start, got[0].end - timedelta(hours=12))
        now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        if span.end.replace(tzinfo=None) <= now < got[0].end.replace(tzinfo=None):
            return got
        return (span, *got[1:])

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
                                         holding=holding,
                                         shared_day=shared_day,
                                         ends_day=ends_day,
                                         hour_24=hour_24,
                                         dates_end_only=dates_end_only,
                                         fold=fold)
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
                   | set(spec.connectors.get("article", ()))
                   | set(spec.connectors.get("oclock", ())))
    for i in range(n - 2):
        k = _match_conn_at(tokens, i, from_surf)
        if not k:
            continue
        split = _first_to_split(tokens, i + k, clock_to, text, spec)
        if split is None:
            continue
        p, sk = split
        left_tok, right_tok = hour_led(i, k, p, sk)
        # "de comer unha mazá e ás cinco": a terminator that only joins hours
        # needs one right after the lead
        if sk and not _match_bound_at(tokens, p, to_surf, spec):
            first = next((t for t in folded(left_tok)
                          if t.is_number or t.text not in clock_words), None)
            if first is None or not (
                    first.is_number or first.text[0].isdigit()
                    or first.text in spec.clock_landmarks):
                continue
        # two written clocks after "du" or a day name ("lundi de 10h à 11h")
        # are a range
        written = i and (
            tokens[i].text in spec.connectors.get("written_range_from", ())
            or tokens[i - 1].text in spec.weekdays
            or tokens[i - 1].text in spec.named_days) and all(
            len(side) == 1 and _WRITTEN_CLOCK.fullmatch(side[0].text)
            for side in (folded(left_tok), folded(right_tok)))
        if i and not written:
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
        if i and not written \
                and not all(t.is_number or t.text in clock_words for t in left):
            continue
        right = folded(right_tok)
        if i and not written \
                and not all(t.is_number or t.text in clock_words for t in right):
            continue
        got = None if written else clock_range(left, right)
        # "das 14h às 16h": two written clocks
        if written or got is None and i == 0 and all(
                end is not None
                and end[0].end - end[0].start == timedelta(minutes=1)
                for end in (endpoint(left_tok), endpoint(right_tok))):
            got = _compose_range(left_tok, right_tok, endpoint, borrowed, spec,
                                 bare_of, monthly, previous, daily,
                                 following=following, holding=holding,
                                 shared_day=shared_day,
                                 ends_day=ends_day, hour_24=hour_24,
                                 dates_end_only=dates_end_only,
                                 fold=fold, in_band=in_band)
        if got is None:
            continue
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

    def names_company(at, k):
        """Whether the lead means "with": ru "созвон с Петей завтра в 10 до 11"
        has words between "с" and the start of the range."""
        split = _first_to_split(tokens, at + k, to_surf, text, spec)
        if split is None or not all(t.text in spec.connectors.get("with", ())
                                    for t in tokens[at:at + k]):
            return False
        start = endpoint(tokens[at + k:split[0]])
        return (start is not None
                and start[4][0] > tokens[at + k].char_start)

    def end_is_days(at, left_tok, p, k, right_tok):
        """Whether an end counts days: "3 дня до пятницы"."""
        if not spec.counted_meridiems:
            return False
        left = tokens[:at] + fold_tokens(tuple(left_tok), spec, text)
        right = fold_tokens(tuple(right_tok), spec, text)
        # "с понедельника по 3 дня" is three days each
        known = left if k == 0 or tokens[p].text in {
            *spec.connectors.get("until", ()), *spec.connectors.get("and", ())
        } else ()
        # "от 3 дня рождения до пятницы"
        return (counts_days(left, at, spec, (), right)
                or counts_days(right, 0, spec, known, ()))

    def sure_start(p, k):
        """The start of a range to a week or a month that the words around the
        joint ``tokens[p:p + k]`` leave no doubt of, or ``None``: "from", a
        weekday or a day counted from now, the joint and the end, all read."""
        right = tokens[p + k:]
        last = endpoint(right) if _longest_period(fold(right), spec) else None
        if last is None:
            return None
        joint = " ".join(t.text for t in tokens[p:p + k]).lower()
        pure = joint in until_words and joint not in at_words
        for at in range(p - 1):
            lead = _match_conn_at(tokens, at, from_surf)
            left = tokens[at + lead:p]
            start = endpoint(left) if lead and left else None
            if start is None or any(t.text in spec.months or _NUMERIC_DATE.fullmatch(t.text)
                                    for t in left):
                continue
            words = " ".join(t.text for t in tokens[at:at + lead])
            # "from" can also be "of" ("la réunion de lundi à ...") and "since"
            known = _definite_endpoint(left, spec) or (
                _weekdays_read(left, start[5], spec)
                and words not in spec.connectors.get("since", ()))
            if not known or not pure and words in spec.connectors.get("of", ()):
                continue
            until = next(i for i, t in enumerate(right) if t.char_start >= min(last[5])[0])
            read = _words_at(left, start[5])
            if all(t in read or t.text in spec.connectors.get("article", ())
                   for t in (*left, *right[:until])) \
                    and not any(t.break_before for t in tokens[at + 1:p + k + until + 1]):
                return start[0]
        return None

    # -- from A to B -------------------------------------------------------
    at_from = _lead_at(tokens, from_surf, spec)
    at_between = _lead_at(tokens, between_surf, spec)
    if at_from is not None and names_company(*at_from):
        at_from = None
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
    # two joints that are sure only between two read ends: it "da domani | alla |
    # fine della settimana", and the "hasta" behind the "a" of "a partir del"
    for i in range(1, n - 1):
        k = _match_bound_at(tokens, i, to_surf, spec) or int(
            tokens[i].text in at_words and tokens[i + 1].text in spec.period_parts
            and tokens[i].text in spec.connectors.get("article", ()))
        if k and split != (i, k) and sure_start(i, k) is not None:
            split = i, k
            break
    if split is not None:
        p, k = split
        left_tok, right_tok = hour_led(lead_at, lead, p, k)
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
                and not end_is_days(lead_at + lead, left_tok, p, k,
                                    right_tok) \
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
                ends = [(left_tok, right_tok)]
                if led and any(t.text in spec.connectors.get("night_phrase", ())
                               for t in folded(right_tok)):
                    # "od deset do dva u noći" crosses midnight
                    ends.append((folded(left_tok), folded(right_tok)))
                for lside, rside in ends:
                    got = got or _compose_range(
                        lside, rside, endpoint, borrowed, spec, bare_of,
                        monthly, previous, daily, since=since,
                        sure=sure_start(p, k),
                        following=following, holding=holding,
                        shared_day=shared_day, ends_day=ends_day,
                        hour_24=hour_24, dates_end_only=dates_end_only,
                        fold=fold)
            # "завтра по проекту в 6": "по" is also "about", so words that it
            # governs and a clock with its own "at" behind them end no range
            if got is not None and not led and conn_words in spec.zone_words:
                first = min(got[4].pieces)[0]
                read = [t for t in right_tok if t.char_start >= first]
                if len(read) < len(right_tok) \
                        and read[0].text in spec.connectors.get("at", ()) \
                        and got[4].span.end - got[4].span.start < timedelta(days=1) \
                        and not _is_day_word(read[1], spec):
                    got = None
            # "twenty to nine in the evening": a number past 12 with no half
            # of the day of its own counts minutes, not the hour of a bound
            if got is not None and not led and _minutes_bound(left_tok, spec, text) \
                    and _names_hour(right_tok, spec, text) \
                    and _subtractive_clock_complete(
                        text, tokens[lead_at + lead:], engine, anchor):
                return None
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
            # "remind me at 8 to call mum tonight": the "to" of a verb
            if got is not None and not led and conn_words in bare_to_words \
                    and spec.requests and _is_request(
                        engine.matcher.match(fold_tokens(tuple(tokens), spec, text)),
                        fold_tokens(tuple(tokens), spec, text), spec):
                got = None
            # pl "10 czerwca | do godziny | 17", "od godziny | 9 do 17 lipca":
            # the noun makes the number behind it an hour and no part of a
            # date.  In "do godziny 17 w niedzielę" the date is the Sunday
            if got is not None and any(
                    words and spec.units.get(words[-1].text) == "hour"
                    and bound is not None and not _is_sub_day(bound.span)
                    and any(lo <= number.char_start < hi
                            for lo, hi in bound.pieces)
                    for words, number, bound in (
                        (tokens[lead_at:lead_at + lead],
                         tokens[lead_at + lead], got[3]),
                        (tokens[p:p + k], tokens[p + k], got[4]))):
                got = None
            if got is not None and not after_daypart(lead_at, left_tok,
                                                     right_tok, got):
                return _with_lead(ends_in_evening(left_tok, right_tok, got),
                                  prefix, tokens[lead_at:lead_at + lead])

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
                                     holding=holding,
                                     shared_day=shared_day,
                                     ends_day=ends_day,
                                     hour_24=hour_24,
                                     dates_end_only=dates_end_only,
                                     fold=fold)
            if got is not None and not after_daypart(lead_at, left_tok,
                                                     right_tok, got):
                return _with_lead(got, prefix, tokens[lead_at:lead_at + lead])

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
                                     holding=holding,
                                     shared_day=shared_day,
                                     ends_day=ends_day,
                                     hour_24=hour_24,
                                     dates_end_only=dates_end_only,
                                     fold=fold)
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
    # an endpoint read only from a weak day phrase yields to the other one
    weak = engine.spec.connectors.get("weak_day")
    # "e hënë" (Monday) is one weekday of two words
    folded = fold_tokens(tuple(sub), engine.spec, text)
    if weak and any(t.text in weak for t in folded):
        found = engine.matcher.match(
            folded, lambda m: _candidate_veto(folded, m, engine.spec, True),
            _reason_flag(folded, engine.spec))
        if found and all(m.span[1] - m.span[0] == 1
                         and folded[m.span[0]].text in weak for m in found):
            return None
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
    weekday = any(t.text in engine.spec.weekdays for t in folded)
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


def _weekdays_read(sub, pieces, spec):
    """The weekdays that a range end read in ``sub``, where ``pieces`` holds the
    offsets of the words it used.  A weekday after a comma or a full stop is
    not one: "from monday 10pm to 6am, friday off"."""
    ends = next((k for k, t in enumerate(sub) if k and t.break_before),
                len(sub))
    sub = sub[:ends]
    return {spec.weekdays[t.text] for t in sub if t.text in spec.weekdays
            and t.char_start is not None
            and any(lo <= t.char_start < hi for lo, hi in pieces)}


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


def _is_bare_pair(left, right, spec):
    """Whether both sides are numbers with no sign of a clock ("from 22 to 2"):
    no half of the day, hour word, part of the day or minutes."""
    signs = {*spec.connectors.get("oclock", ()), *spec.dayparts}
    return all(_bare_hour_pos(side, spec, (1, 24)) is not None
               and not any(t.text in signs for t in side)
               for side in (left, right))


def _is_lone_pair(text, left, right, engine, anchor):
    """Whether a day and nothing else stands beside two bare hours: pl "jutro od
    9 do 5".  Any other word can be what the numbers count ("strony od 10 do 12",
    "od 10 do 12 stron"), and two numbers alone can be a count or a score.  "12 to
    12" and "3 to 1" are no hours of work, so they stay a possible score.  A
    range word with the article of the hours is a sign of a clock itself, so it
    needs no day: pt "visitas das 10 às 12"."""
    spec, words = engine.spec, engine.spec.connectors
    first, last = (side[_bare_hour_pos(side, spec, (1, 24))]
                   for side in (left, right))
    if last.value == first.value or last.value < first.value < 5:
        return False
    tokens = engine.tokenize(text)
    before = [t for t in tokens if t.char_end <= first.char_start]
    after = [t for t in tokens if t.char_start >= last.char_end]
    of_hours = (before and before[-1].text in spec.hour_leads
                and any(t.text in spec.hour_leads for t in tokens
                        if first.char_end <= t.char_start < last.char_start))
    while before and any(before[-1].text in words.get(key, ()) for key in
                         ("from", "between", "article", "at", "oclock")):
        before.pop()

    def is_day(sub):
        read = _resolve_endpoint(text, sub, engine, anchor) if sub else None
        # "in two days" starts at the clock of the anchor
        return (read is not None and not read[1]
                and read[0].start.hour == read[0].start.minute == 0
                and read[0].end - read[0].start == timedelta(days=1))
    if after and not is_day(after):
        return False
    return bool(of_hours) or is_day(before) or bool(after and not before)


def _meridiem_surfaces(spec, bare):
    """The shortest ``(am, pm)`` surface the language spells a half-day with.

    A word for the night is the last choice, because "5 at night" is 05:00: pl
    "od 3 po południu do 5" ends "wieczorem".  ``bare``: two numbers with no
    sign of a clock can be a count (pl "od 10 do 12 stron"), so there only a
    night phrase gives way: hr "od 9 do 5" ends "popodne".  A pair with nothing
    but a day beside it is no count (:func:`_is_lone_pair`)."""
    nights = (spec.connectors.get("night_phrase", ()) if bare
              else spec.night_meridiems | spec.am_night_meridiems)

    def pick(offset):
        forms = sorted((s for s, off in spec.meridiems.items() if off == offset),
                       key=lambda s: (s in nights, len(s)))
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


def _with_hour(sub, pos, hour):
    """``sub`` with the hour at ``pos`` written on the 24-hour clock: "18:00"."""
    clock = f"{hour:02d}:00"
    return tuple(sub[:pos]) + (replace(sub[pos], text=clock, raw=clock,
                                       is_number=False, value=None),) \
        + tuple(sub[pos + 1:])


def _variant_endpoint(text, sub, engine, anchor, scale_mode="short"):
    """:func:`_resolve_endpoint` over a slice carrying synthesised tokens.

    Identical to the real path except that the remainder is rendered from the
    *original* tokens only -- a synthesised meridiem has no extent in the
    utterance and must never surface as leftover text.
    """
    folded = fold_tokens(tuple(sub), engine.spec, text)
    core = _resolve_core(folded, engine, anchor, text,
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
    core = _resolve_core(folded, engine, anchor, text)
    if core is None:                # nothing read it at all -- it is free
        return True
    span, consumed = core
    # es "a las 11" is a clock with an open half of the day
    glue = {*engine.spec.connectors.get("at", ()),
            *engine.spec.connectors.get("article", ())}
    if span.end - span.start < timedelta(hours=1) \
            and all(t.is_number or t.text in glue for t in folded):
        return True
    numerals = [t for t in folded if t.is_number and t.value is not None]
    return not numerals or numerals[0].index not in consumed


def _clock_candidates(text, sub, engine, anchor, borrow=None, bare=False,
                      lone=False):
    """Ordered clock readings of one endpoint slice.

    The literal reading first, then -- only for a slice whose hour is written
    bare -- the borrowed meridiem (the one the *other* endpoint spells out),
    then am, then pm.  Preference order is the whole point: the borrowed
    meridiem stays first, so "between 3 and 5 pm" keeps reading 15:00, and the
    am/pm fallbacks exist only for the pairings the borrow cannot satisfy.
    Readings a day or wider are not clocks and are dropped.  ``bare``: the other
    side has no sign of a clock, so a band ("6 abend") is not made one.  ``lone``:
    that pair is no count.
    """
    spec = engine.spec
    out = []
    got = _resolve_endpoint(text, sub, engine, anchor)
    if got is not None:
        out.append(got)
    pos = _bare_hour_pos(sub, spec)
    if pos is not None and _numeral_is_free(text, sub, engine, anchor, pos):
        am, pm = _meridiem_surfaces(spec, bare and not lone)
        order = [s for s in (borrow, am, pm) if s is not None]
        # ru "громкость с 10 до 20" and "с 5 друзьями до 6 вечера" have no hour
        if spec.counted_meridiems and (bare or pos + 1 < len(sub)):
            order = []
        hour = int(sub[pos].value) % 12
        seen = set()
        for surf in order:
            if surf in seen:
                continue
            seen.add(surf)
            v = _variant_endpoint(text, _with_meridiem(sub, pos, surf),
                                  engine, anchor)
            # de "6 abend" is the evening and leaves the 6
            if v is not None and surf != borrow and not bare \
                    and v[0].end - v[0].start > timedelta(minutes=1):
                v = _variant_endpoint(
                    text, _with_hour(sub, pos, hour + spec.meridiems[surf]),
                    engine, anchor)
            if v is not None:
                out.append(v)
    pos = _bare_hour_pos(sub, spec, _BARE_HOUR_24)
    if pos is not None and _numeral_is_free(text, sub, engine, anchor, pos):
        # "das 14 às 16": the hour reads as the clock literal "14:00"
        v = _variant_endpoint(text, _with_hour(sub, pos, int(sub[pos].value)),
                              engine, anchor)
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
    an ordinal ("fifth") stays as it is: an ordinal is no hour, except before
    a night phrase (sk "druhej v noci") and in the form of the hour (uk
    "шостої").
    """
    folded = fold_tokens(tuple(sub), spec, text)
    nights = spec.connectors.get("night_phrase", ())
    behind = [t.text for t in folded[1:]] + [""]
    return tuple(sub) if any(ranks_day(t, spec) and word not in nights
                             for t, word in zip(folded, behind)) else folded


def _clock_head(sub, spec):
    """``(end, hour)`` of the clock that opens ``sub`` and names no day.

    ``end`` counts its words ("9 de la mañana", "14:00", "noon"), and ``hour``
    says whether it is more than a part of the day ("morning").  A part of
    the day before an hour belongs to it only behind a link word: "tonight at
    8", "vannacht 2:00" and "i aften 20:00" name today.
    """
    words = spec.connectors
    # the "i" of "i dag" opens a day and links nothing
    links = {w for key in ("at", "article", "of", "in", "clock_of",
                           "clock_approx", "hour_approx", "dayframe")
             for surface in words.get(key, ()) for w in surface.split()} \
        - {d.split()[0] for d in spec.named_days if len(d.split()) == 2}
    counts = set(words.get("in", ())) - {
        w for key in ("at", "article") for w in words.get(key, ())}
    hours = {w for key in ("oclock", "hours") for w in words.get(key, ())}
    end, hour = 0, False
    for i, t in enumerate(sub):
        linked = i > 0 and sub[i - 1].text in links
        if t.is_number or _CLOCK_LITERAL.fullmatch(t.text):
            # "el 3 a las 14:00": the first number is a day, and so is the
            # second one of "2:00 5 july"; "in 3 hours" counts
            if (t.ordinal or (end and not hour) or (hour and linked)
                    or (hour and _CLOCK_LITERAL.fullmatch(sub[i - 1].text))
                    # "11 am 3 fridays from now" counts; "7 pm 30" and the year
                    # of "june 5 from 9 am to 11 am 2026" do not
                    or (hour and sub[i - 1].text in spec.meridiems
                        and t.is_number and t.value < 1000
                        and i + 1 < len(sub))
                    or (i and sub[i - 1].text in counts)):
                break
            end, hour = i + 1, True
        elif t.text in spec.clock_landmarks or t.text in spec.clock_fractions:
            end, hour = i + 1, True
        elif (hour and t.text in words.get("minute", ())
                and any(w.text in spec.clock_dirs for w in sub[i + 1:i + 2])):
            # "10 minutes to 8"
            end = i + 1
        elif t.text in spec.daypart_today_words:
            break
        elif hour and (
                t.text in hours
                or re.split("[+-]", t.text)[0] in spec.clock_zones
                # es "16:00 mañana" is tomorrow, "9 de la mañana" is not
                or t.text in spec.meridiems and (
                    linked or t.text not in spec.named_days)):
            end = i + 1
        elif t.text in spec.dayparts:
            if end and not linked:
                break
            end = i + 1
        elif not (t.text in links or t.text in hours
                  or t.text in spec.clock_dirs):
            break
    return end, hour


def _names_date(sub, pieces, span, endpoint, daily):
    """Whether the range end ``sub``, which reads ``span`` from ``pieces``,
    names its date: the words beside its clock read as one day, and as the same
    day a week later.  "11am for the june meeting" names a month, and "friday
    at 4pm" a day that recurs.

    Only the first unbroken run of words that the end read is its own: "to
    6am, friday off", "to my parents, with a dinner in the evening".
    """
    read = [t.char_start is not None
            and any(lo <= t.char_start < hi for lo, hi in pieces) for t in sub]
    # an end that borrows its month reads words of the other end
    if True not in read:
        return False
    first = read.index(True)
    last = next((k for k in range(first + 1, len(sub))
                 if not read[k] or sub[k].break_before), len(sub))
    phrase = sub[first:last]
    for i in range(len(phrase)):
        for part in (phrase[i:], phrase[:i]):
            day = endpoint(part)
            if (day is not None
                    and day[0].end - day[0].start == timedelta(days=1)
                    and _day_in_span(span, day[0])
                    and not daily(part, days=7)):
                return True
    return False


def _names_part_of_today(tokens, spec):
    """Whether ``tokens`` name a part of today: "tonight", "this evening", sv
    "i kväll"."""
    today = spec.daypart_today_words | spec.tonight_words
    # the "i" of "i dag"
    openers = {d.split()[0] for d in spec.named_days if len(d.split()) == 2} \
        | {w for w, shift in spec.rel_markers.items() if shift == 0}
    return any(t.text in today or i and t.text in spec.dayparts
               and tokens[i - 1].text in openers
               for i, t in enumerate(tokens))


def _shared_day(left_tok, left_pieces, right_tok, right_span, pieces,
                endpoint, spec):
    """Whether a day after the right clock of a range dates both clocks
    ("from 2pm to 4pm tomorrow").

    ``left_pieces`` are the words that the left clock reads, and
    ``right_span`` and ``pieces`` are the reading of the right clock.  A left
    end with any other time word than a clock has a day or a sense of its own; a
    title or "sharp" beside the clock has none.  A day before the right clock
    ("from 14:00 until christmas at 16:00") is the day of the right end only.
    """
    if _names_part_of_today(left_tok, spec):
        return False
    parts = {*spec.meridiems, *spec.dayparts, *spec.named_days}
    timed = [i for i, t in enumerate(left_tok) if t.is_number
             or t.text in parts
             or any(a <= t.char_start < b for a, b in left_pieces)]
    if not timed:
        return False
    left_end, left_hour = _clock_head(left_tok[timed[0]:], spec)
    if timed[0] + left_end <= timed[-1]:
        return False
    end, hour = _clock_head(right_tok, spec)
    if not end or (hour and not left_hour):
        return False
    # only the words that the right clock reads: the sentence may be long
    stop = max((p[1] for p in pieces), default=0)
    named = tuple(t for t in right_tok[end:] if t.char_start < stop)
    day = endpoint(named) if named else None
    if day is None or day[0].end - day[0].start < timedelta(days=1):
        return False
    start = day[0].start.replace(tzinfo=right_span.start.tzinfo)
    # the midnight that ends the day is on the next date
    last = start + timedelta(days=right_span.start.hour == 0)
    return start <= right_span.start < last + timedelta(days=1)


def _dates_end_only(sub, kind, pieces, spec):
    """Whether the weekday or month of the right end ``sub`` stands before its
    clock ("until friday at 4pm") or has no clock ("to friday").

    ``kind`` and ``pieces`` are the reading of the end.  An hour beside the
    day that the end does not read ("to 16 on friday") is still a clock.
    """
    def says_hour(t):
        return (t.is_number or t.text[0].isdigit()
                or t.text in spec.clock_landmarks or t.text in spec.dayparts)

    if kind == "clock":
        for t in sub:
            if _is_day_word(t, spec):
                return True
            if says_hour(t):
                return False
    read = [i for i, t in enumerate(sub)
            if any(a <= t.char_start < b for a, b in pieces)]
    after = sub[read[-1] + 1:read[-1] + 2]
    return not any(says_hour(t) for t in sub[:read[0]]) and not any(
        says_hour(t) and not t.break_before for t in after)


def _ends_day(text, sub, engine, anchor, span, dated=False):
    """Whether a range end reads as the midnight that ends a day ("12 Uhr
    nachts"), with ``dated`` only when its own words name that day ("12 Uhr
    nachts am Freitag")."""
    if span.start.hour:
        return False
    spec = engine.spec
    resolved, _ = _compose_core(fold_tokens(tuple(sub), spec, text), engine,
                                anchor, text=text, endpoint=True)
    parts = [m.slots["DAYPART"].text for m, _r in resolved
             if m.construction == "daypart_ref"]
    return (not dated or any(m.construction in DATE_CONSTRUCTIONS
                             for m, _r in resolved)) and any(
        ends_named_day(spec, m, Resolution(span, ()), *parts[:1])
        for m, _r in resolved if m.construction == "clock_time")


def _hour_24(sub, span, pieces):
    """Whether the clock ``span`` of a folded bound is written as 24:00.
    ``pieces`` are the offsets of the words that the clock reads."""
    read = {p[0] for p in pieces}
    return span.start.hour == span.start.minute == 0 and any(
        t.value == 24 if t.is_number
        else re.fullmatch(r"24:00(:00)?", t.text)
        for t in sub if t.char_start in read)


def _is_minute_range(left, right, spec):
    """Whether the number next to the range word counts minutes on one side:
    Kabyle "seg 5 ar 6 n ddqayeq" and "seg 5 n ddqayeq ar 6" are from 5 to 6
    minutes.

    The noun after the minutes of a clock ("ssetta u ɛecra n ddqayeq", 6:10)
    and one farther from the range word ("seg 9 ar 10 ur nesɛi ara ddqayeq",
    from 9 to 10 we have no minutes) leave the range alone.
    """
    words = spec.connectors
    for side, nearest in ((left, -1), (right, 0)):
        numbers = [i for i, t in enumerate(side) if t.is_number
                   or _CLOCK_LITERAL.fullmatch(t.text)]
        if not numbers or not side[numbers[nearest]].is_number:
            continue
        i = numbers[nearest]
        behind = side[i + 1:]
        if behind and behind[0].text in words.get("of", ()):
            behind = behind[1:]
        if (behind and behind[0].text in words.get("minute_noun", ())
                and not (i - 2 in numbers
                         and side[i - 1].text in spec.clock_dirs)):
            return True
    return False


def _compose_clock_range(text, left_tok, right_tok, engine, anchor,
                         shared_day=None, names_date=None, past_midnight=None):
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

    A bare end that fits in neither half of the day of the start is the am hour
    of the next day: "from 11 pm to 6" is "from 11 pm to 6 am".  It needs a sign
    of a clock on one side: "from 22 to 2" can be a count.
    ``past_midnight(left_tok, right_tok)`` composes that range.  A morning word
    at the end is such a sign: "from 22 to 6 in the morning".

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
    # :func:`extract_duration`.  A genuine clock range carries no duration unit
    # ("6 to 8 pm", "from 9 to 5"), except an hour word (it "dalle ore 9") and
    # the noun after its minutes (kab "ar lxemsa u ɛecra n ddqayeq", "to 5:10").
    # ru "с 10 до 12 дня" is 12:00, because "to 12 days" has "дней".
    units = ((set(spec.units) | set(spec.singular_units))
             - spec.connectors.get("minute_noun", frozenset())
             - (set(spec.meridiems) if spec.counted_meridiems else set()))
    # The hour word before the number opens a clock: it "dalle ore 9".
    hours = spec.connectors.get("oclock", ())
    for side in (left_tok, right_tok):
        before_number = [*(t.is_number for t in side[1:]), False]
        if any(t.text in units and not (t.text in hours and counted)
               for t, counted in zip(side, before_number)):
            return None
    if "minute_noun" in spec.connectors:
        left, right = (_cardinals_folded(side, spec, text)
                       for side in (left_tok, right_tok))
        # "seg 5 ar 6:15. Mazal 5 n ddqayeq.": the range ends at the full stop
        end = next((i for i, t in enumerate(right) if i and t.break_before),
                   len(right))
        if _is_minute_range(left, right[:end], spec):
            return None
    # the number behind a day label ("el día 3") is a day, never an hour
    day_labels = spec.connectors.get("day_label", ())
    for side in (left_tok, right_tok):
        for t in side:
            if t.text in day_labels:
                return None
            if t.is_number:
                break
    # a 24-hour bare hour counts only when both bounds are hours alone
    # ("das 14 às 16"); "tra i candidati ... alle 22" pairs no range
    glue = (set(spec.meridiems) | set(spec.connectors.get("at", ()))
            | set(spec.connectors.get("article", ()))
            | set(spec.connectors.get("oclock", ())))
    hours_only = all(t.is_number or t.text in glue
                     for t in (*left_tok, *right_tok))
    # "from 22 to 6 in the morning", never "from 15 to 20 people in the morning"
    late = (_bare_hour_pos(left_tok, spec, (13, 23))
            if all(t.is_number or t.text in glue
                   and t.text not in spec.connectors.get("oclock", ())
                   for t in left_tok)
            and sum(t.is_number for t in right_tok) == 1
            and any(spec.meridiems.get(t.text) == 0 for t in right_tok)
            else None)
    if late is None \
            and all(_bare_hour_pos(side, spec) is None
                    for side in (left_tok, right_tok)) \
            and not (hours_only and any(
                _bare_hour_pos(side, spec, _BARE_HOUR_24) is not None
                for side in (left_tok, right_tok))):
        return None
    borrow = _borrowable_meridiem(right_tok, spec)
    # "from 7 to 9 pm on friday", but not "from 8 on friday to 10 pm on sunday"
    if borrow is None and not _names_day(left_tok, spec):
        borrow = _meridiem_of_hour(right_tok, spec)
    bare = _is_bare_pair(left_tok, right_tok, spec)
    lone = bare and _is_lone_pair(text, left_tok, right_tok, engine, anchor)
    rights = _clock_candidates(text, right_tok, engine, anchor, bare=bare,
                               lone=lone)
    if not rights:
        return None
    # "12 in the evening on friday": the midnight after the day of the start
    ended = timedelta(0)
    if _ends_day(text, right_tok, engine, anchor, rights[0][0]):
        ended = timedelta(days=1)
        borrow = borrow or next((t for t in right_tok
                                 if t.text in spec.meridiems), None)
    lefts = _clock_candidates(text, left_tok, engine, anchor,
                              borrow.text if borrow is not None else None,
                              bare, lone)
    if not lefts:
        return None
    lent = _in_half_of_end(
        left_tok, right_tok, lefts[0][0], rights[0][0],
        lambda sub: _variant_endpoint(text, sub, engine, anchor), spec)
    if lent is not None:
        lefts.insert(0, lent)
    to_24 = _hour_24(right_tok, rights[0][0], rights[0][3])
    # "von 12 bis 14 Uhr": an end past 12 is on the 24-hour clock, so a bare
    # 12 before it that reads as midnight is noon; the end of "from 12 to 2 at
    # night" is not past 12
    if (borrow is None and (rights[0][0].start.hour >= 13 or to_24)
            and _bare_hour_pos(right_tok, spec) is None
            and lefts[0][0].start.hour == 0
            and _bare_hour_pos(left_tok, spec, (12, 12)) is not None):
        span = lefts[0][0]
        half = timedelta(hours=12)
        lefts.insert(0, (replace(span, start=span.start + half,
                                 end=span.end + half), *lefts[0][1:]))
    # the endpoint with no day of its own is the one that moves; when both are
    # dateless the right joins the left, matching the generic composition's
    # left-anchored reading ("from 9am to 5pm" and "from 9 to 5" agree).
    move_left = (_dateless_clock(left_tok, spec)
                 and not _dateless_clock(right_tok, spec)) \
        or (shared_day is not None
            and shared_day(left_tok, lefts[0][3], right_tok, rights[0][0],
                           rights[0][3]))
    # "von heute um 9 Uhr bis 5. Juni um 18 Uhr": both ends have a day, and an
    # end with a date does not move to the day of the start.  "from yesterday at
    # 9 to june 9 at 18:00" names that day, and "june 9" alone is a year ahead
    if not move_left and names_date is not None \
            and (lefts[0][0].start.month, lefts[0][0].start.day) \
            != (rights[0][0].start.month, rights[0][0].start.day) \
            and names_date(right_tok, rights[0][3], rights[0][0]):
        return None
    day = timedelta(days=1)
    if ended:
        # "klokken 10 til 12 om aftenen fredag": the end names the day, which
        # the generic composition gives to the start
        if not move_left and _ends_day(text, right_tok, engine, anchor,
                                       rights[0][0], dated=True):
            return None
        # "from 10 to 12 in the evening" starts in the later half of the day,
        # "from 10 to 24:00" does not
        if borrow is not None or not to_24:
            lefts.sort(key=lambda left: (not left[1], left[0].start.hour),
                       reverse=True)
    for lspan, lrem, lext, lpieces in lefts:
        for rspan, rrem, rext, rpieces in rights:
            ls, rs = _align_awareness(lspan, rspan)
            ls, rs = (_rebase(ls, rs.start - ended), rs) if move_left \
                else (ls, _rebase(rs, ls.start + ended))
            if move_left and _hour_24(left_tok, lspan, lpieces):
                # "von 24 bis 2 Uhr am Freitag": the night after the Friday
                ls, rs = (DateSpan(s.start + day, s.end + day)
                          for s in (ls, rs))
            # "from 6 pm to 6" is twelve hours, not one minute
            twice = rs.start == ls.start and rs.end - rs.start <= timedelta(minutes=1)
            if not twice and ls.start < rs.end <= ls.start + day:
                # two weekdays are the ends of a range of days: "from monday
                # at 9 to friday at 10" ends four days later
                starts = _weekdays_read(left_tok, lpieces, spec)
                ends = _weekdays_read(right_tok, rpieces, spec)
                apart = ((min(ends) - min(starts)) % 7 * day
                         if starts and ends else timedelta(0))
                # "ab Montag, 24 Uhr" already stands on Tuesday
                if apart and _hour_24(left_tok, lspan, lpieces):
                    apart -= day
                rem = " ".join(p for p in (lrem, rrem) if p).strip()
                return (DateSpan(ls.start, rs.end + apart), rem,
                        join_extents(lext, rext),
                        RangeBound(lspan, lrem, lpieces),
                        RangeBound(rspan, rrem, rpieces))
    if (past_midnight is not None and late is not None
            and rights[0][0].end - rights[0][0].start <= timedelta(minutes=1)):
        return past_midnight(
            _with_hour(left_tok, late, int(left_tok[late].value)), right_tok)
    pos = _bare_hour_pos(right_tok, spec)
    if (past_midnight is None or pos is None or bare
            or _bare_hour_pos(left_tok, spec) is not None
            or not _numeral_is_free(text, right_tok, engine, anchor, pos)):
        return None
    hour = int(right_tok[pos].value) % 12
    return past_midnight(left_tok, _with_hour(right_tok, pos, hour))


def _in_half_of_end(left_tok, right_tok, start, end, read, spec):
    """The start of a range with minutes, ``read`` with the am/pm of the end.

    "between 6:30 and 7:15 pm" is 18:30 to 19:15, and "6:00 to 8:00 pm" is
    18:00 to 20:00. ``None`` when that start is not before the end ("between
    11:30 and 1:15 pm"), when the start has its own half of the day or a
    leading zero, when both ends name a day, and when the end does not open
    with its clock: "to friday 8 pm", "to pack, flight at 8 pm".
    """
    if not (start.start.minute or any(":" in t.text for t in left_tok)) \
            or start.start.hour > 12 \
            or end.end - end.start > timedelta(minutes=1) \
            or any(t.text in spec.meridiems or t.text in spec.dayparts
                   or t.text.startswith("0") for t in left_tok):
        return None
    half = next((i for i, t in enumerate(right_tok)
                 if t.text in spec.meridiems), 0)
    if _names_day(left_tok, spec):
        # "friday 6:30 to 8 pm and saturday 9:30 to 5 pm": the saturday is
        # behind the end
        joins = _separators(spec)
        behind = next((i for i, t in enumerate(right_tok) if i > half
                       and (t.break_before or t.text in joins)), None)
        if _names_day(right_tok[:behind], spec):
            return None
    merid = _borrowable_meridiem(right_tok, spec) \
        or _meridiem_of_hour(right_tok, spec)
    # cs "a osmou večer": the reader takes the ordinal for the hour
    behind, hour = _clock_head(
        [replace(t, ordinal=False) for t in right_tok], spec)
    # pt "até ao 7 às 8 da noite": the first number is a day
    if merid is None or not hour or any(
            t.is_number or _CLOCK_LITERAL.fullmatch(t.text)
            for t in right_tok[behind:half]):
        return None
    lent = read((*left_tok, replace(merid, index=-1 - len(left_tok),
                                    char_start=None, char_end=None)))
    if lent is None:
        return None
    first, last = lent[0].start, end.start
    return lent if first.minute == start.start.minute \
        and first.hour != start.start.hour \
        and (first.hour, first.minute) < (last.hour, last.minute) else None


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


def _shared_context(bare, donor, spec):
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

    A part of the day that is also a counted noun lends nothing: ru "с 5
    друзьями до 6 вечера" has no "5 вечера".
    """
    days = [i for i, t in enumerate(donor)
            if t.is_number and t.value is not None and t.value < 100]
    if len(days) != 1 or len(donor) < 2:
        return None
    if spec.counted_meridiems and any(t.text in spec.meridiems
                                      for t in donor[days[0] + 1:days[0] + 2]):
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


def _last_weekday(sub, spec):
    """The index of the last word of the last weekday in ``sub``, or ``None``."""
    return max((i for i, t in enumerate(sub) if t.text in spec.weekdays or (
        i and f"{sub[i - 1].text} {t.text}" in spec.weekdays)), default=None)


def _trailing_week_scope(sub, spec):
    """The words after ``sub``'s last weekday when they name a week ("next
    week", "da próxima semana"), else an empty tuple."""
    day = _last_weekday(sub, spec)
    if day is None:
        return ()
    scope = tuple(sub[day + 1:])
    if any(spec.units.get(t.text) == "week" for t in scope):
        return scope
    return ()


def _lend_era(bare, donor, spec):
    """``bare``'s slice with the BC mark that ends ``donor``, when ``bare`` is a
    year word and a number and nothing else: "с 100 года по 44 год до н. э."

    The lent tokens belong to the other endpoint, so they have no extent.
    """
    glue = (spec.connectors.get("year_word", frozenset())
            | spec.connectors.get("article", frozenset()))
    if (sum(t.is_number for t in bare) != 1
            or not all(t.is_number or t.text in glue for t in bare)):
        return None
    if sum(t.is_number for t in donor) != 1:
        return None             # "del 5 al 12 de marzo del 44 a. C."
    for i in range(1, len(donor)):
        mark = " ".join(t.text for t in donor[i:])
        # the letters of "a. C." are not joined before the number fold
        glued = mark.replace(" ", "")
        if glued in spec.connectors.get("bc", ()):
            mark = glued
        elif i + _connector_span("bc", donor, i, spec) != len(donor):
            continue
        return tuple(bare) + tuple(
            Token(text=w, raw=w, index=-1 - k)
            for k, w in enumerate(mark.split()))
    return None


def _closed_by_number(sub, ep, to_surf, spec, text):
    """Whether a "to" word joins two numbers in the words after "since":
    "с 27 года до н. э. по 14 год н. э.", "desde el año 100 hasta el año 44".

    Only year and century words, articles and era marks may stand beside the
    numbers, and the second number must end the text or stand before one of
    them: "since 2015 until 3 of them left" is no range.  A "to" word that the
    endpoint ``ep`` reads itself ("since ten to five") joins nothing.
    """
    tokens = fold_tokens(tuple(sub), spec, text)
    centuries = {word for word, unit in spec.scope_units.items()
                 if unit in ("century", "millennium")}
    glue = (spec.connectors.get("year_word", frozenset())
            | spec.connectors.get("article", frozenset()) | centuries)
    # the "III" of "с III по I век" stands away from its century word
    roman = any(t.text in centuries for t in tokens)

    def is_number(tok):
        return tok.is_number or (
            roman and _candidate_value(tok, text) is not None)

    def number_ends(i):
        # the end of the year or century that starts at ``i``, or None
        found = False
        while i < len(tokens):
            era = max(_connector_span("bc", tokens, i, spec),
                      _connector_span("ad", tokens, i, spec))
            if is_number(tokens[i]):
                found = True
            elif not (tokens[i].text in glue or era):
                break
            i += era or 1
        return i if found else None

    split = number_ends(0)
    if split is None or split == len(tokens) or any(
            cs <= tokens[split].char_start < ce for cs, ce in ep[3]):
        return False
    after = split
    while after < len(tokens) and _match_conn_at(tokens, after, to_surf):
        after += _match_conn_at(tokens, after, to_surf)
    end = number_ends(after) if after > split else None
    return end is not None and (
        end == len(tokens) or not is_number(tokens[end - 1]))


def _names_hour(sub, spec, text):
    """True for a slice that holds a number from 1 to 12."""
    return any(t.is_number and t.value is not None and 1 <= t.value <= 12
               for t in _cardinals_folded(sub, spec, text))


def _minutes_bound(sub, spec, text):
    """True for a slice that is one multiple of five past 12 and nothing
    else."""
    folded = _cardinals_folded(sub, spec, text)
    return len(folded) == 1 and folded[0].is_number \
        and folded[0].value is not None and 12 < folded[0].value < 60 \
        and folded[0].value % 5 == 0


def _starts_with_weekday(tokens, pieces, spec):
    """Whether a range end is a bare weekday and then its period ("friday in
    july"), not "july, closed on friday", "the last friday in july" or
    "friday, closed in july".  ``pieces`` are the offsets of the words read."""
    articles = spec.connectors.get("article", ())
    first = next(t for t in tokens if t.text not in articles)
    if first.text not in spec.weekdays:
        return False
    # pt "sexta-feira" is one word read, of two tokens
    end = next((hi for lo, hi in pieces if lo <= first.char_start < hi), None)
    behind = next((t for t in tokens if end and t.char_start >= end), None)
    return behind is not None and not behind.break_before


def _in_period_of_end(left_tok, left, right_tok, right, borrowed, daily, spec):
    """The two ends of a range of weekdays, one of them with a time of day,
    read in the week or the month behind the second one, or ``None``.

    A week holds both days: "from friday evening to sunday evening next week".
    A start that comes later in the week than the end can be in the week before
    or in the same one ("from saturday evening to monday morning next week"),
    so it is left alone.  A month holds many such days, so it is the reading.
    """
    if not {left[2], right[2]} <= {"clock", "weekday"} \
            or _last_weekday(left_tok, spec) is None \
            or right[0].end - right[0].start > timedelta(days=1):
        return None

    def read(sub, found):
        token = _week_of_end.set(found)
        try:
            return borrowed(sub)
        finally:
            _week_of_end.reset(token)

    def words(tokens, end):
        return [t for t in tokens if t.char_start is not None
                and any(lo <= t.char_start < hi for lo, hi in end[5])]

    period = []
    end = read(right_tok, period)
    if end is None or left[2] == end[2] == "weekday":
        return None
    is_month = end[0].end - end[0].start > timedelta(days=7)
    if is_month:
        period = words(right_tok, end)
    elif end[2] == "weekday" and not period:
        # a bare weekday has read its week
        period = words(_trailing_week_scope(right_tok, spec), end)
    # the start is a weekday with no date of its own
    if not period or not daily(left_tok, days=7) or daily(left_tok):
        return None
    # it "alle 17 la prossima settimana": the clock of the end takes the article
    small = {w for key in ("of", "article") for w in spec.connectors.get(key, ())}
    at = [t.char_start for t in right_tok].index(period[0].char_start)
    while right_tok[at - 1].text in small:
        at -= 1
        period = [right_tok[at], *period]
    start = read(tuple(left_tok) + tuple(
        replace(t, index=-1 - len(left_tok) - n, char_start=None, char_end=None)
        for n, t in enumerate(period)), [])
    if start is None or not is_month and not (
            start[0].start < end[0].start
            and end[0].start.toordinal() - start[0].start.toordinal()
            <= end[0].start.weekday()):
        return None
    return start[:4] + left[4:], end


#: the longest week and month, as the right end of a range names them
_PERIOD_DAYS = {"week": timedelta(days=7), "month": timedelta(days=31)}


def _longest_period(sub, spec):
    """The longest week or month of the kind that ``sub`` names, or ``None``."""
    kinds = ("week" if t.text in spec.weekend_words else spec.units.get(t.text)
             for t in sub)
    return next((_PERIOD_DAYS[k] for k in kinds if k in _PERIOD_DAYS), None)


def _compose_range(left_tok, right_tok, endpoint, borrowed, spec,
                   bare_of=_lone_numeral, monthly=None, previous=None,
                   daily=None, since=False, sure=None, following=None, holding=None,
                   shared_day=None, ends_day=None, hour_24=None,
                   dates_end_only=None, fold=tuple, in_band=False):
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
    ``shared_day`` tells whether the day after the right clock dates both
    clocks (see :func:`_shared_day`), and ``dates_end_only`` whether the day of
    the right end is its own (see :func:`_dates_end_only`).
    ``fold(sub)`` makes spoken numbers number tokens.
    ``ends_day(sub, span)`` is true for a right end that names a day and is
    the midnight that ends it (see :func:`_ends_day`).  ``hour_24(sub, bound)``
    is true for a clock written as 24:00.

    ``sure`` is the start when the words leave no doubt that they are a range
    (``sure_start`` in :func:`_extract_plain_range`).
    ``since`` marks a left month that follows a "since" marker.  That month
    has begun, so when the right end, a weekday or a clock, comes before the
    month's next occurrence, the month takes its previous occurrence instead
    of rolling the end after it: "since january ... until friday" said in
    June runs from this January to this Friday."""
    left = endpoint(left_tok)
    right = endpoint(right_tok)
    if left is None and right is not None:
        era = _lend_era(left_tok, right_tok, spec)
        left = borrowed(era) if era is not None else None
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
        shared = _shared_context(bare_left, right_tok, spec)
        if shared is not None:
            left = borrowed(shared, left_tok) or left
            shared_left = True
    elif bare_right is not None and bare_left is None \
            and not _labelled_day_keeps_own(right_tok, left_tok, left, spec):
        shared = _shared_context(bare_right, left_tok, spec)
        if shared is not None:
            right = borrowed(shared, right_tok) or right
            shared_right = True
    # "friday the 13th to the 15th": the lent weekday is no second end when it
    # leaves the number of its own end unread
    lent, named = (left, right) if shared_left else (right, left)
    if ((shared_left or shared_right) and lent and named
            and lent[2] == "weekday" and lent[1] and not named[1]):
        return None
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
    in_period = left and right and daily and _in_period_of_end(
        left_tok, left, right_tok, right, borrowed, daily, spec)
    if in_period:
        left, right = in_period
    # a bare left weekday borrows the week scope that trails the right
    # weekday, so "from wednesday to thursday next week" reads both days in
    # next week; a left end with a scope of its own keeps it
    elif left is not None and left[2] == "weekday" and right is not None:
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
    parts = spec.meridiems.keys() | spec.dayparts
    number = left_tok[-1]
    if (right[2] == "clock" and len(left_tok) > 1
            and right[0].end - right[0].start == timedelta(minutes=1)
            and left_tok[-2].text in parts
            and _bare_hour_pos((number,), spec) == 0
            and not _words_at((number,), left[5])):
        # "friday evening | 7 | to 9 o'clock": a clock end makes it an hour
        left = endpoint((*left_tok[:-1], replace(
            number, text=f"{int(number.value)}:00", is_number=False))) or left
    if left[2] == right[2] == "clock":
        lent = _in_half_of_end(
            left_tok, fold(right_tok), left[0], right[0], endpoint, spec)
        if lent is not None and lent[2] == "clock":
            left = lent[:4] + left[4:]
    # "monday to friday in july" is the days of July, not this Monday to the
    # end of July: the month behind the second weekday holds both
    if (left[2] == "weekday" and len(left[5]) == 1
            and left[5][0][1] == left_tok[-1].char_end
            and right[0].end - right[0].start > timedelta(days=7)
            and _starts_with_weekday(right_tok, right[5], spec)):
        left = right[:1] + left[1:]
    # A bare 29 February can skip several years. Read the earlier
    # month/day in that leap year too, keeping a crossing of New Year
    # (December to February) and explicitly dated endpoints separate.
    last = right[0].start
    first = left[0].start
    if ((last.month, last.day) == (2, 29) and first.year < last.year
            and (first.month, first.day) <= (2, 29)
            and left[2] == right[2] == "dated" and not left[3] and not right[3]
            and not since and left[0].end - first == timedelta(days=1)
            and (shared_left or any(t.text in spec.months for t in left_tok))
            and any(t.text in spec.months for t in right_tok)
            and not _definite_endpoint(left_tok, spec)
            and not _definite_endpoint(right_tok, spec)):
        moved = _rebase(left[0], first.replace(year=last.year))
        # A year in words, in two digits ("'27") or with an era passes the
        # checks above.  Such a left end does not read as the moved date.
        again = following(left_tok, AstroDate(last.year, 1, 1)) \
            if following and not shared_left else None
        if shared_left or (again and again[0].start == moved.start):
            left = (moved,) + left[1:]
    left_bound = RangeBound(left[0], left[1], left[5])
    # one interval is read on one clock: a zone named on a single endpoint
    # governs both, so the two ends stay comparable (see _align_awareness).
    left_span, right_span = _align_awareness(left[0], right[0])
    # A day after the right clock ("9am to 5pm on monday") is the day of the
    # start too, and an earlier end clock is on the next day ("from 10pm to 2am
    # on friday").  But a day that moves with the anchor is then the day of the
    # end only: "from 10pm to 2am tomorrow" starts today.
    right_dated = any(t.text in spec.weekdays for t in right_tok) \
        or any(t.text in spec.months for t in right_tok)
    left_bare_clock = left[2] == "clock" \
        and not _names_day(left_tok, spec) \
        and not _names_part_of_today(left_tok, spec) \
        and not any(_NUMERIC_DATE.fullmatch(t.text) for t in left_tok)
    ended = timedelta(left_bare_clock and ends_day is not None
                      and ends_day(right_tok, right_span))
    start = left_span.start
    # a day before the right clock, or with no clock ("from 9am to friday"),
    # is the day of the end only
    if left_bare_clock and (
            right_dated and not (start < right_span.end
                                 and dates_end_only(right_tok, right[2],
                                                    right[5]))
            or ended and daily(left_tok)
            and not _definite_endpoint(left_tok, spec)
            or shared_day is not None and right[2] == "clock"
            and shared_day(left_tok, left[5], right_tok, right_span,
                           right[5])):
        shared = _rebase(left_span, right_span.start - ended).start
        after = hour_24 is not None and hour_24(left_tok, left_bound)
        # "from 10pm to 2am tomorrow" starts today
        if not daily(right_tok) or shared < right_span.start and not after:
            start = shared + timedelta(days=after)
    # roll a cyclic right endpoint forward into the same cycle as the start; a
    # dated endpoint already carries its year, so it is left untouched.  The
    # roll is arithmetic (see _roll_after): the cycle count is chosen by the
    # utterance's year, so stepping it made a far-future range a hang.
    # A weekday that recurs each month ("the third tuesday of the month") is
    # not rolled by weeks: a week roll lands on a day that is no such weekday
    # of any month.
    end = right_span.end
    clock_on_date = False
    if since and right[2] in ("clock", "weekday") and not left[3] \
            and previous is not None and right_span.end <= start:
        earlier = previous(left_tok, start, right_span.start)
        if earlier is not None and earlier[0].start < right_span.end:
            start = earlier[0].start
            left = (earlier[0], earlier[1]) + left[2:]
    if right[2] == "clock":
        # a clock or a day part on another weekday than the start recurs each
        # week: "from monday 9am to friday 10am" ends on the friday
        ends_on = _weekdays_read(right_tok, right[5], spec)
        weekly = (ends_on and not left_bare_clock
                  and not ends_on & _weekdays_read(left_tok, left[5], spec))
        # "from may 3 to june 5 at 18:00": a clock on a date does not recur
        # each day, and the year repair of a dated end below applies.  "from
        # friday 10pm to 2am june 5" names the night by its first day
        clock_on_date = (
            right_span.end <= start and not left_bare_clock
            and right_span.start.date() != start.date()
            and _names_date(right_tok, right[5], right_span, endpoint, daily))
        first_words = _words_at(left_tok, left[5])
        last_words = _words_at(fold(right_tok), right[5])
        # the noun after the minutes: kab "ttmanya u 20 n ddqayeq".  In a band
        # the part of the day behind it ("n ṣṣbeḥ") is cut off
        if last_words and not in_band and last_words[-1].text \
                in spec.connectors.get("minute_noun", ()):
            last_words = last_words[:-1]
            if last_words and last_words[-1].text \
                    in spec.connectors.get("of", ()):
                last_words = last_words[:-1]
        rolled = None
        if (left[2] == "clock" and right_span.end - right_span.start
                == left_span.end - left_span.start == timedelta(minutes=1)
                and any(t.text in parts for t in first_words)
                and _half_is_open(
                    [t for t in first_words if t.text not in parts],
                    left_span.start.hour, spec)
                and _half_is_open(last_words, right_span.start.hour, spec)
                and _clock_head(last_words, spec) == (len(last_words), True)):
            # "friday evening 6:30 to 8:00", "10 pm to 2:30"
            rolled = _next_face(right_span, start)
            # "sleep from 9 pm to 10:00": only a "pm" does not say that the
            # range is over before midnight
            if start.hour >= 12 and rolled.start.date() == start.date() \
                    and not any(_names_part_of_day(t.text, spec)
                                for t in first_words):
                rolled = None
        if rolled is None:
            rolled = right_span if clock_on_date else _roll_after(
                right_span, start, timedelta(days=7 if weekly else 1))
        end = rolled.end
        # "tomorrow until 24:00": the midnight that ends the day of the start
        if (rolled.start == start and hour_24 is not None
                and hour_24(right_tok, RangeBound(*right[:2], right[5]))
                and daily(right_tok)):
            end += timedelta(days=1)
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
    # "from monday to the end of the week": the week that holds the start
    longest = _longest_period(fold(right_tok), spec)
    if (end <= start and longest and sure == left[0]
            and right[2] == "dated" and not right[3] and not shared_right
            and (monthly is None or monthly(right_tok) is None)
            and not _definite_endpoint(right_tok, spec)):
        again = following(right_tok, start)
        if again is not None:
            held = _align_awareness(left[0], again[0])[1].end
            if left[0].end < held <= start + longest:
                end = held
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
            and left[2] == "dated"
            and (right[2] == "dated" or clock_on_date)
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
    core = _resolve_core(folded, engine, anchor, text,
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
    mañá cedo") keeps its value and takes the word.  An "early" word with no
    bound day before it ("chegou cedo") is left as it is.  A locale opts in
    with ``marker_day_early.voc``.

    After a break the word is the day's only when it closes its clause
    ("mañá, cedo"); "mañá, cedo ou tarde" is "sooner or later".  A day part
    later in the word's clause is an alternative or an addition ("mañana
    temprano o esta noche"), so the day stays whole.  A day part composed
    onto the day from another clause ("mañana temprano, por la tarde") does
    not replace the early word: the reading is the morning, and the later
    day part goes back to the remainder.
    """
    early = spec.connectors.get("day_early", frozenset())
    if not early or not consumed:
        return span, consumed
    first = next(i for i, t in enumerate(tokens) if t.index in consumed)
    k = first + 1
    while (k < len(tokens) and tokens[k].index in consumed
           and tokens[k].text not in early):
        k += 1
    if k >= len(tokens) or tokens[k].text not in early:
        return span, consumed
    word = tokens[k]
    closes = k + 1 >= len(tokens) or tokens[k + 1].break_before
    if word.break_before and not closes:
        return span, consumed
    clause_end = next((j for j in range(k + 1, len(tokens))
                       if tokens[j].break_before), len(tokens))
    if any(tokens[j].text in spec.dayparts for j in range(k + 1, clause_end)):
        return span, consumed
    start = span.start
    if start is None or span.end is None:
        return span, consumed
    day = AstroDate(start.year, start.month, start.day)
    morning = _daypart_band(day, "morning")
    later = [i for i, t in enumerate(tokens) if t.index in consumed and i > k]
    if later:
        if not any(tokens[j].break_before for j in range(k + 1, later[0] + 1)):
            return span, consumed
        return morning, {t.index for t in tokens[first:k + 1]
                         if t.index in consumed} | {word.index}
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
        # pl "dnia 15 maja", but not the noun of "każdego dnia o 9"
        noun = (t.text in spec.units and not nxt.is_number
                and not nxt.text[0].isdigit())
        opens_day = (t.text in articles and nxt.text not in deictic
                     and not deictic_phrase and not bare_period and not noun)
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
    from ``bound``'s month back.  So an nth weekday is counted in its own month,
    a clock stays with its day, and a month that lacks the day is skipped.  In
    "since friday the 13th" both words fit within 20 months.  A weekday behind a
    numbered day ("desde o dia 20, terça") must fall on that day, or the endpoint
    names no date.
    """
    weekdays = found[1]
    if not 1 <= bound.year <= 9999:  # a year that a datetime cannot hold
        return None
    first = anchor.replace(year=bound.year, month=bound.month, day=1, hour=0,
                           minute=0, second=0, microsecond=0)
    for _ in range(21):
        ep = _resolve_endpoint(text, sub, engine, first)
        if ep is not None:
            start = ep[0].start
            if start <= bound:
                if weekdays and start.weekday() not in weekdays:
                    return None
                return ep
        if (first.year, first.month) == (1, 1):
            return None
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
    core = _resolve_core(folded, engine, anchor, text, scale_mode=scale_mode)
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
    # "since january until friday" said in June runs to this week's Friday: a
    # weekday after a month already past counts from now
    past_month = any(t.text in spec.months for t in left_tok) \
        and (start_dt.year, start_dt.month) < (anchor.year, anchor.month) \
        and all(t.text in spec.weekdays for t in right_tok)
    right_ep = endpoint(right_tok, anchor if reads_day_word or past_month
                        else start_dt)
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
    to_surf = _conn_surfaces(
        spec, "to", _RANGE_TO + tuple(spec.connectors.get("until", ())))

    def endpoint(sub):
        # ro "până la noi" is "as far as our place": the short form of
        # November needs its year ("până la noi 2027", ca "fins a mai de
        # 2027") or a day in front
        if sub and sub[0].text in spec.homograph_month_shorts:
            of = spec.connectors.get("of", ())
            year = [t for t in sub[1:3] if t.text not in of][:1]
            if not (year and year[0].is_number):
                return None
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

    def moved(sub):
        # "с пяти на шесть вечера" moves a thing to 18:00: the clock behind
        # "на" is the new time, not the start of a span
        sub = fold_tokens(tuple(sub), spec, text)
        return bool(spec.counted_meridiems) and sub[0].is_number and any(
            m.span[0] == 1 and part_of_day_clock(sub, m, spec)
            for m in engine.matcher.match(sub))

    def lead(surf, build):
        # the marker leads; its tokens are dropped, the endpoint keeps its own
        # leftover (the framing word is never part of the remainder)
        k = _match_bound_at(tokens, 0, surf, spec)
        if not k:
            return None
        if (k < n and tokens[k].text
                in spec.connectors.get("until_amount", ())):
            # "hasta cuántos grados": the limit is an amount, not a time
            return None
        if (k < n and build is until_span
                and persistive_until_today(tokens, k, spec)):
            return None
        # "до 3 дня" with no start is three days
        if spec.counted_meridiems and k < n and counts_days(
                tuple(tokens[:k]) + fold_tokens(tuple(tokens[k:]), spec, text),
                k, spec, (), ()):
            return None
        ep = (since_endpoint if build is since_span else endpoint)(tokens[k:])
        if clause_break(ep, tokens[k:]):
            return None
        if (ep is not None and build is since_span
                and _closed_by_number(tokens[k:], ep, to_surf, spec, text)):
            return None
        if ep is not None and build is since_span and moved(tokens[k:]):
            return None
        if ep is not None and build is since_span and tokens[k].is_number:
            # pt "desde 2 ao 4": the days 2 to 4, not the time since 2:00
            words = fold_tokens(tuple(tokens), spec, text)
            last = next((i for i in range(k + 1, len(words))
                         if words[i].is_number), None)
            if last is not None and joins_no_hours(words, last, spec):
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
    of the endpoint, and neither is what "and" adds: "4 pm and friday".
    """
    merid = _trailing_meridiem(sub, spec)
    if merid is None:
        joins = spec.connectors.get("and", ())
        cut = next((i for i, t in enumerate(sub)
                    if i and (t.break_before or t.text in joins)), None)
        if cut is not None:
            merid = _trailing_meridiem(sub[:cut], spec)
    return merid


def _meridiem_of_hour(sub, spec):
    """The am/pm token with only the words of a clock before it, or None."""
    of_clock = frozenset().union(spec.clock_fractions, *(
        spec.connectors.get(name, ())
        for name in ("at", "article", "of", "oclock")))
    for i, t in enumerate(sub):
        # es "a las 9 mañana" is tomorrow
        if i and t.text in spec.meridiems and t.text not in spec.named_days:
            return t
        if not (t.is_number or t.text[:1].isdigit() or t.text in of_clock):
            return None
    return None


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
    lang = resolve_tag(lang)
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
    got = extract_duration(text, lang)
    return bool(got and got.duration and not got.remainder.strip())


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
        refused = engine.spec.connectors.get("refused_day", frozenset())
        if any(t.text in refused and same_sentence(t, t) for t in tokens):
            return True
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

#: The slots of a year that the text writes.
_YEAR_SLOTS = frozenset({"YEAR", "GYEAR", "YEARANY", "SMALLYEAR", "SPYEAR"})


def _is_in_written_year(match, span) -> bool:
    """Whether ``match`` holds a written year.  A clock or a part of the day
    also needs its day: "one of the fridays in 2005 at 9 am" is not 1 January."""
    return (not _YEAR_SLOTS.isdisjoint(match.slots)
            and ("DAY" in match.slots
                 or span.end - span.start >= timedelta(days=1)))


def _composed_reasons(resolved, consumed) -> frozenset:
    """The reasons of every match in ``resolved`` that ``consumed`` covers."""
    return frozenset().union(*(m.reasons for m, _ in resolved
                               if consumed.issuperset(range(*m.span))))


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


def _next_dated_clock(resolved, tokens, spec, text, start):
    """The offset at or behind ``start`` of a date with a clock of its own
    beside it, else the end of ``text``: "friday at 9 for an hour and
    saturday at 10 for two hours" has another event from "saturday" on."""
    behind = [m for m, _r in resolved if tokens[m.span[0]].char_start >= start]
    clocks = [m.span for m in behind if m.construction == "clock_time"]
    between = {t.text for m in behind if m.construction == "daypart_ref"
               for t in tokens[slice(*m.span)]}.union(
        *(spec.connectors.get(key, ()) for key in ("at", "on", "of", "article")))
    return min((tokens[lo].char_start for lo, hi in
                (m.span for m in behind if m.construction in _COMPOSABLE_DATES)
                if any(between.issuperset(
                    t.text for t in tokens[min(hi, clock[1]):max(lo, clock[0])])
                    for clock in clocks)),
               default=len(text))


def second_event_start(text, engine, anchor):
    """The offset of the second date with a clock in ``text``, else its end."""
    tokens = fold_tokens(engine.tokenize(text), engine.spec, text)
    resolved, winner = _compose_core(tokens, engine, anchor, text=text)
    if winner is None:
        return len(text)
    return _next_dated_clock(
        resolved, tokens, engine.spec, text,
        max(t.char_end for t in tokens if t.index in winner[1]))


def _extend_clock_for_duration(span, remainder, tokens, consumed, text, engine,
                               anchor):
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

    An utterance names one duration bound for each date, so the LAST marker
    occurrence before the next date with a clock is used (the tail search
    additionally skips any marker that falls inside a construction's own
    already-consumed characters, e.g. a marker surface that happens to double as part of the resolved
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
    resolved, _winner = _compose_core(tokens, engine, anchor, text=text)
    end = _next_dated_clock(resolved, tokens, spec, text, last_consumed_end)
    after = render_remainder(text, [t for t in tokens if t.char_start >= end])
    from chronologia.extract.nseries import _duration_core
    for rm, tm in zip(reversed(rem_matches), reversed(text_matches)):
        tail = text[tm.end():end]
        if not tail.strip():
            continue
        got = _duration_core(tail, engine)
        if got is None:
            continue
        rest = remainder[:rm.start()], got.remainder, after
        return (DateSpan(span.start, span.start + got.duration),
                " ".join(part.strip() for part in rest if part.strip()))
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
                             rep.construction in _DAY_WINNERS,
                             _is_in_written_year(rep, span)):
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
        span, remainder, tokens, consumed, text, engine, anchor)
    return span, remainder


def _make_resolve_ref(tokens, engine, anchor, enable, jurisdiction, text,
                      scale_mode="short"):
    """Build the composed-reference resolver threaded into the post-passes.

    A post-pass (business-day / anchored-offset / week-of) locates its
    reference by a flat position-keyed scan of the resolved-match list, which
    only sees *matcher-native* references.  This callback is the additive
    fallback for a reference that is itself a **composed** construction (an
    offset "the monday after christmas", an nth-weekday-of-month, ...): it
    recurses the token slice from ``start`` to ``end`` through the single-span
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

    def resolve_ref(start, end=None):
        sub = tokens[start:end]
        if not sub:
            return None
        folded = fold_tokens(sub, engine.spec, text)
        core = _resolve_core(folded, engine, anchor, text, enable, jurisdiction,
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


def _is_today(match, spec) -> bool:
    """True for "today" and "this day"."""
    return _is_this_day(match, spec) or (
        "DAY_WORD" in match.slots
        and spec.named_days.get(match.slots["DAY_WORD"].text) == 0)


def _part_kind(part):
    """What a match of :func:`_compose` names: a weekday beside a date is the
    label of that date, so it is a kind of its own.  A "date" is one day; a week,
    a month or a length of hours is a "period"."""
    name, day = part[0].construction, part[1].value
    if name in ("clock_time", "daypart_ref", "weekday_ref"):
        return name
    return "date" if day.end - day.start == timedelta(days=1) else "period"


#: whether a word follows the text in its clause: ``extract_timespans`` reads
#: each cluster from a slice that ends before it
_clause_goes_on: ContextVar[bool] = ContextVar("clause_goes_on", default=False)

#: whether a period behind a weekday and its time stays apart: in the mentions
#: of ``extract_timespans``, and at the end of a range that
#: ``extract_recurrence`` cut out
_period_stays_apart: ContextVar[bool] = ContextVar("period_stays_apart",
                                                   default=False)
#: a list for the tokens of the week behind a weekday and its time, when the end
#: of a range is read with the week or the month there
_week_of_end: ContextVar[Optional[list]] = ContextVar("week_of_end", default=None)
#: whether a word that is no "and" follows a range in its clause ("bis 9 uhr
#: am morgen"): ``extract_timespans`` reads the range from a slice that ends
#: before it
_more_words_behind: ContextVar[bool] = ContextVar("more_words_behind", default=False)


def _closes_clause(tokens, i, spec) -> bool:
    """No new clause starts at token ``i``: the text ends, punctuation or a
    preposition stands there.  A preposition that is also an article or a verb
    can open the next clause: es "el jefe viaja", fr "a l'air chargée"."""
    words = spec.connectors
    return (i == len(tokens) or tokens[i].break_before
            or (any(tokens[i].text in words.get(k, ())
                    for k in ("on", "in", "at"))
                and not any(tokens[i].text in words.get(k, ())
                            for k in ("article", "clause_opener"))))


def _fold_period_of_timed_weekday(resolved, spec, tokens, text):
    """The period right beside a weekday and its time of day, on either side.

    A week names the week of that weekday: "friday evening next week", "week 26
    friday evening".  Any other period is the reading, and the weekday stays
    unread: a month holds many such days ("friday evening in october").

    Returns ``(resolved, week)``: the matches that are left, and the token
    positions of the week, which the reading of the weekday consumes.
    """
    glue = _glue_words(spec) - {w for key in _SEPARATOR_KEYS
                                for w in spec.connectors.get(key, ())}
    links = {w for key in ("of", "article", "in", "on", "at", "during")
             for w in spec.connectors.get(key, ())}
    of, spans, starts, since = (set(spec.connectors.get(key, ()))
                                for key in ("of", "recur_for", "from", "since"))
    # sv "i" is "of" and "for", and it is "in" here
    owns = (of ^ spans | starts - since) - {
        w for key in ("in", "on", "at", "during")
        for w in spec.connectors.get(key, ())}
    parts = sorted(resolved, key=lambda part: part[0].span)

    def _joined(a, b, words):
        gap = range(a.span[1], b.span[0])
        hour = tokens[a.span[1] - 1]
        # de "um 9. Nächste Woche": the token of an ordinal takes the full stop
        ended = (text is not None and hour.text.isdigit() and hour.char_end
                 and text[hour.char_end - 1] == ".")
        return (not ended and all(tokens[i].text in words for i in gap)
                # it "alle 9, la": the clock takes the article behind the comma
                and not any(tokens[i].break_before
                            for i in range(a.span[0] + 1, b.span[0] + 1)))

    def _is_time(part):
        return _part_kind(part) in ("daypart_ref", "clock_time")

    def _is_this(match):
        marker = match.slots.get("REL_MARKER")
        return marker is not None and spec.rel_markers[marker.text] == 0

    def _is_of_a_noun(period, res):
        # "the invoices of last month", but not "the meeting of next month"
        marker = period.slots.get("REL_MARKER")
        # "the footage from last week on friday at 9" is the friday of that week
        week = res.value.end - res.value.start == timedelta(days=7)
        own = owns & of if week else owns
        k = period.span[0]
        k -= tokens[k].text not in own  # it "del mese scorso" holds its "of"
        k -= k > 0 and tokens[k].text in links - own
        return (marker is not None and spec.rel_markers[marker.text] < 0
                and period.construction != "calendar_date"
                and k > 0 and tokens[k].text in own
                and tokens[k - 1].text not in links)

    def _is_reading(period, day, behind):
        name = period.construction
        if name == "calendar_date":
            return True
        # "this friday evening" is one day, and the next friday evening is in
        # "this month" and in "the weekend"
        if (_is_this(day) or name in ("rel_period", "weekend_ref")
                and ("REL_MARKER" not in period.slots or _is_this(period))):
            return False
        if not behind:
            return True
        start, end = period.span
        if name == "year_ref":
            if (end < len(tokens)
                    and tokens[end].text in spec.connectors.get("year_word", ())):
                end += 1    # pl "w 2027 roku"
            # "friday evening 1930": a bare number can be a clock
            if end - start == 1 and tokens[start - 1].text not in links:
                return False
        # "friday evening winter market", "friday evening next month we move":
        # a word behind the period can take it from the weekday
        return _closes_clause(tokens, end, spec)

    for i, (day, day_res) in enumerate(parts):
        last = i
        while (last + 1 < len(parts) and _is_time(parts[last + 1])
               and _joined(parts[last][0], parts[last + 1][0], glue)):
            last += 1
        if day.construction != "weekday_ref" or last == i:
            continue
        beside = []
        if (last + 1 < len(parts)
                and _joined(parts[last][0], parts[last + 1][0], links)):
            beside.append(last + 1)
        if (i and _joined(parts[i - 1][0], day, links)
                and not _is_of_a_noun(*parts[i - 1])):
            beside.append(i - 1)
        for at in beside:
            period, res = parts[at]
            length = res.value.end - res.value.start
            # a date is the day of its weekday, and _fold_count_weekday reads
            # "in two weeks"
            if (length <= timedelta(days=1)
                    and period.construction != "holiday_ref"
                    or period.construction == "relative_offset"):
                continue
            if length == timedelta(days=7) and "REL_MARKER" not in day.slots:
                start = res.value.start + timedelta(
                    days=(day_res.value.start.weekday()
                          - res.value.start.weekday()) % 7)
                week = set(range(parts[last][0].span[1], period.span[1])
                           if at > i else range(period.span[0], day.span[0]))
                named = replace(
                    day_res, consumed=tuple(sorted(week | set(day_res.consumed))),
                    value=replace(day_res.value, start=start,
                                  end=start + timedelta(days=1)))
                return ([(m, named if m is day else r) for m, r in resolved
                         if m is not period], week)
            if _is_reading(period, day, at > i):
                # its times go with the weekday, on both sides of the phrase:
                # "at 8 on friday evening in october"
                first, end = min(i, at), max(last, at)
                while (first and _is_time(parts[first - 1])
                       and _joined(parts[first - 1][0], parts[first][0], glue)):
                    first -= 1
                while (end + 1 < len(parts) and _is_time(parts[end + 1])
                       and _joined(parts[end][0], parts[end + 1][0], glue)):
                    end += 1
                # "not friday evening next month" says no month either
                if at > i and _exclusion_governing_veto(
                        tokens, range(parts[first][0].span[0],
                                      parts[end][0].span[1]), text, spec):
                    continue
                unread = {id(m) for m, _r in parts[first:end + 1]} - {id(period)}
                return [p for p in resolved if id(p[0]) not in unread], set()
    return resolved, set()


def _compose(resolved, engine, tokens, anchor=None, text=None,
             endpoint=False, from_joins=True, no_range=False):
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

    ``no_range``: ``tokens`` are a whole text with no range in it.

    ``rep`` is the match that best represents the winner -- used by
    :func:`extract_candidates` to score the composed reading -- so the two
    public APIs never disagree on the composed primary.
    """
    spec = engine.spec
    given = resolved
    resolved = _fold_year_holiday(resolved, engine, tokens)
    resolved, apposed = _fold_apposed_weekday(resolved, spec, tokens, text)
    if resolved is None:
        return None, set(), None
    week_of_end = _week_of_end.get()
    no_range = no_range or week_of_end is not None
    resolved, counted = _fold_count_weekday(resolved, spec, tokens, text,
                                            no_range)
    if resolved is None:
        return None, set(), None
    # the week behind the end of a range can be the week of both ends, so
    # _in_period_of_end reads it there
    week = set()
    if no_range:
        resolved, week = _fold_period_of_timed_weekday(resolved, spec, tokens,
                                                       text)
    if week_of_end is not None:
        week_of_end[:] = [tokens[i] for i in sorted(week | counted)]
    apposed |= counted

    def _is_first_try(m):
        # "a la primera" (at the first try) beside another reading is no clock
        if m.construction != "clock_time" or "MERIDIEM" in m.slots:
            return False
        last = tokens[m.span[1] - 1].char_end
        if text is None or last is None:
            return False
        said = " " + text[:last].lower()
        return any(said.endswith(" " + p) for p in spec.first_try)

    if any(m.construction != "clock_time" for m, _r in resolved):
        resolved = [(m, r) for m, r in resolved if not _is_first_try(m)]
    clocks = [(m, r) for m, r in resolved if m.construction == "clock_time"]
    resolved = [(m, r) for m, r in resolved
                if not any(opens_after_night(c, m, tokens, spec)
                           for c, _r in clocks)]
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
    _glue = _glue_words(spec)
    _covered = apposed | week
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

    _from_words = {w for s in spec.connectors.get("from", ())
                   for w in s.split()}
    _end_words = {w for key in ("to", "until")
                  for w in spec.connectors.get(key, ())}

    def _opens_at(day, clk):
        # nl "vanavond vanaf 20 uur": "from" between a day and its clock.  With
        # a "to" on either side of the clock it is a range that has no reading,
        # and the last day of a range keeps its end: "von montag bis freitag ab
        # 9 uhr" are the opening hours of five days, "im juni ab 9 uhr" of thirty
        start, end = clk.span
        front = day.span[0]
        while front and tokens[front - 1].text in _glue:
            front -= 1
        return (from_joins and not endpoint
                and clk.construction == "clock_time" and day.span[1] < start
                and all(r.value.end - r.value.start <= timedelta(days=1)
                        for m, r in resolved if m is day)
                # nl "vandaag vanaf 9 uur", said at 14:00: nothing says whether
                # the hour that has passed is meant
                and not (_is_today(day, spec)
                         and any(_hour_is_open(m, r, spec)
                                 for m, r in resolved if m is clk))
                and (not front or tokens[front - 1].text not in _end_words)
                and all(tokens[i].text in _from_words | _glue
                        for i in range(day.span[1], start))
                and not any(tokens[i].break_before
                            for i in range(day.span[1], start + 1))
                and _end_words.isdisjoint(
                    t.text for t in tokens[day.span[1]:end + 1]))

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
        return not gap or _opens_at(a, b)

    def _beside(lo, hi, keys=()):
        """``hi`` follows ``lo`` in one clause, with only the words of the
        connector ``keys`` between them."""
        words = {s for k in keys for s in spec.connectors.get(k, ())}
        return (lo.span[1] <= hi.span[0]
                and all(tokens[i].text in words
                        for i in range(lo.span[1], hi.span[0]))
                and not any(tokens[i].break_before
                            for i in range(lo.span[1], hi.span[0] + 1)))

    _clock_at = (spec.connectors.get("at", frozenset())
                 | spec.connectors.get("at_with_unit", frozenset()))

    _hour_words = spec.connectors.get("oclock", frozenset())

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
        # one clock later in its clause.  Another date between them owns the
        # clock ("dinner in six days at 10 pm").
        start, end = clk.span
        return (_clock_time_marked(clk) and not _is_length(clk)
                and not _singular_at_hour(clk)
                and not any(day.span[1] <= d.span[0] and d.span[1] <= start
                            for d, _ in eff_dates)
                and _closes_clause_of(tokens, day.span[1], start, end, spec))

    def _holds(clk, joined, dp):
        # whether the part of the day holds the hour that it gave.  Beside a
        # date, a night with a day of its own needs that hour in its band: "at
        # 7 tomorrow tonight I'm busy", ro "la ora 7 vineri noaptea trecută"
        hour, word = joined.value.start.hour, dp.slots["DAYPART"].text
        own_day = (_is_part_of_today(dp, spec) or "REL_MARKER" in dp.slots
                   or any(spec.rel_markers.get(t.text, 0) < 0
                          for t in tokens[dp.span[1]:dp.span[1] + 1]))
        return (_hour_in_daypart(spec.dayparts[word], hour)
                or ends_named_day(spec, clk, joined, word)
                or evening_or_night_word(spec, word)
                and not (eff_dates and own_day)
                and hour >= 12 + spec.conventions.night_pm_floor)

    def _is_past(dp):
        return (dp.slots["DAYPART"].text in spec.daypart_yesterday_words
                or any(spec.rel_markers.get(t.text, 0) < 0
                       for t in tokens[dp.span[0]:dp.span[1] + 1])
                or any(r.value.end.replace(tzinfo=None)
                       <= AstroDate(anchor.year, anchor.month, anchor.day)
                       for _, r in eff_dates))

    def _trailing(clk, dp, start):
        # "see you at 8 in the cinema tonight".  "tonight" qualifies no noun
        # behind it, "evening" does: "at 8 for the evening flight"
        if (_is_past(dp) or _is_every_clock(tokens, clk.span[0], spec)
                or "LANDMARK" in clk.slots
                or not (_is_place_phrase(tokens, clk.span[1], start, spec)
                        or _is_request([m for m, _ in resolved], tokens, spec))):
            return False
        return (clk.slots.get("MERIDIEM") is None
                and _clock_time_marked(clk) and not _is_length(clk)
                and not _singular_at_hour(clk)
                and _closes_clause_of(tokens, clk.span[1], start, dp.span[1], spec,
                                      ("and", "or"))
                and not tokens[clk.span[1]].break_before)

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
    _day_leads = {w for k in ("on", "at", "article")
                  for w in spec.connectors.get(k, ())}
    _in_words = spec.connectors.get("in", frozenset())
    _to_words = spec.connectors.get("to", frozenset())
    _of_words = spec.connectors.get("of", frozenset())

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
                if i not in _covered
                and tokens[i].text in _glue | _from_words}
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

    # "concert at 9pm on june 5 and june 6": the first clock joins the one day
    # that it touches, and what follows is left over.  A clock that touches
    # two ("today at 5 tomorrow") joins none here, and a range word in the tokens
    # leaves the clock to the range readers
    if clocks and len(dates) > 1 and text is not None:
        at_words = spec.connectors.get("at", frozenset()) | _of
        range_words = {w for key in ("from", "to", "until", "between")
                       for w in spec.connectors.get(key, ())
                       if w not in at_words}
        lists = {w for key in ("and", "or")
                 for w in spec.connectors.get(key, ())}
        said = {t.text for t in tokens}
        # it "alle 9 e l'8 giugno": the clock read the 8 as its minutes
        took_day = any(
            m.span[1] < len(tokens) and tokens[m.span[1]].text in spec.months
            and sum(t.is_number for t in tokens[slice(*m.span)]) > 1
            for m, _r in clocks)
        if not (took_day or said & range_words):
            parts = sorted(resolved, key=lambda part: part[0].span)
            group = parts[:1]
            for prev, part in zip(parts, parts[1:]):
                if (not _adjacent(prev[0], part[0])
                        or not _same_sentence(prev[0], part[0])
                        # "friday, at 9pm on june 6", "at 9pm and june 6"
                        or "clock_time" in (_part_kind(prev), _part_kind(part))
                        and any(tokens[i].break_before or tokens[i].text in lists
                                for i in range(prev[0].span[1],
                                               part[0].span[0] + 1))):
                    break
                if _part_kind(part) in map(_part_kind, group):
                    if _part_kind(prev) in ("clock_time", "daypart_ref"):
                        group = []
                    break
                group.append(part)
            kinds = set(map(_part_kind, group))
            if ("clock_time" in kinds and "period" not in kinds
                    and kinds & {"date", "weekday_ref"}):
                clocks, dates, dayparts, weekdays, non_weekday_dates = (
                    [part for part in found if part in group] for found in
                    (clocks, dates, dayparts, weekdays, non_weekday_dates))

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
    # another day with a part or a clause of its own does not take the band off
    # the day part behind the first date: "yesterday evening and this morning at
    # 8", "i morgen tidlig, ... i aften".  "tomorrow morning and evening" is both
    # parts of one day
    if eff_dates and len(dayparts) > 1:
        day = min(eff_dates, key=lambda d: d[0].span)
        part, other = sorted(dayparts, key=lambda p: p[0].span)[:2]
        between = range(part[0].span[1], other[0].span[0] + 1)
        other_day = min((d.span[0] for d, _ in eff_dates
                         if d.span[0] in between), default=None)
        if other_day is None and (
                "REL_MARKER" in other[0].slots
                or other[0].slots["DAYPART"].text in spec.daypart_today_words
                or not clocks and any(tokens[i].break_before for i in between)
                and not _adjacent(day[0], other[0])):
            other_day = other[0].span[0]
        if (other_day is not None and day[0].span[1] <= part[0].span[0]
                and _adjacent(day[0], part[0])):
            eff_dates, dayparts = [day], [part]
            clocks = [c for c in clocks if c[0].span[0] < other_day]
    # A week-of-widened date is a seven-day span, not a day: composing a
    # pinpoint clock (or a daypart band) onto it would silently collapse the
    # week back to one minute (or one band) on its Monday and swallow the clock
    # tokens whole -- "the week of June 15 at 3pm" would read 2018-06-11 15:00
    # with an empty remainder, discarding the week.  Refuse the composition so
    # the week stands and the clock/daypart stays UNCOMPOSED in the remainder
    # (a non-empty remainder honestly signals the un-placed time).
    _week = len(eff_dates) == 1 and eff_dates[0][1].week_widened
    _late_night = (len(clocks) == 1 and len(dayparts) == 1
                   and clocks[0][1].value.start.hour >= 21
                   and _is_night_of_clock(clocks[0][0], dayparts[0][0],
                                          resolved, tokens, spec))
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
        and (_adjacent(clocks[0][0], eff_dates[0][0])
             or _trailing(clocks[0][0], dayparts[0][0],
                          _named_at(eff_dates[0][0])))
        and _adjacent(eff_dates[0][0], dayparts[0][0])
        and not tokens[eff_dates[0][0].span[0]].break_before
        and not tokens[dayparts[0][0].span[0]].break_before)
    if _clock_date_daypart:
        _word = dayparts[0][0].slots["DAYPART"].text
        _joined = compose_daypart_clock(spec, clocks[0][1], dayparts[0][1],
                                        _word, False, False, anchor,
                                        late_hours=_late_night)
        _clock_date_daypart = (
            _joined is not None
            and (_hour_in_daypart(spec.dayparts[_word],
                                  _joined.value.start.hour)
                 or ends_named_day(spec, clocks[0][0], _joined, _word)
                 or "LANDMARK" not in clocks[0][0].slots
                 and not spec.conventions.evening_apart
                 and not _postposition_at(tokens, dayparts[0][0].span[1], spec)
                 # "at 10 on friday evening"
                 and (all(t.text in _day_leads for t in tokens[
                         clocks[0][0].span[1]:_named_at(eff_dates[0][0])])
                      or _is_place_phrase(tokens, clocks[0][0].span[1],
                                          _named_at(eff_dates[0][0]), spec))
                 and _holds(clocks[0][0], _joined, dayparts[0][0])))
    # The night word belongs to the clock: "um elf Uhr in der Nacht", or a night
    # with a day of its own right before the clock ("vannacht om 11 uur",
    # "heute Nacht um 11").  "Gute Nacht" and "eine Nacht" name no such night.
    _own_night = False
    if len(clocks) == 1 and len(dayparts) == 1:
        _clk, _dp = clocks[0][0], dayparts[0][0]
        _own_night = _beside(_clk, _dp, ("at", "in", "article")) or (
            _beside(_dp, _clk, ("at", "article", "hour_approx"))
            and (_is_part_of_today(_dp, spec)
                 or any(_beside(d, _dp) for d, _ in eff_dates)))
    # "half past seven at night": a day part right after a clock that has no
    # am/pm of its own sets the half of the day and keeps the minutes.  The day
    # stands before the clock, right after the part of the day ("at 11 at night
    # tomorrow"), or behind other words (de "um 5 Uhr am Abend ist es dunkel morgen").
    _day_after = (len(eff_dates) == 1 and len(dayparts) == 1 and _beside(
        dayparts[0][0], eff_dates[0][0], ("on", "at", "article")))
    _clock_then_daypart = (
        len(clocks) == 1 and len(dayparts) == 1
        and (_day_after or all(d.span[1] <= clocks[0][0].span[0]
                               or d.span[0] > dayparts[0][0].span[1]
                               and not _adjacent(d, dayparts[0][0])
                               for d, _ in eff_dates))
        and len(eff_dates) <= 1
        and clocks[0][0].slots.get("MERIDIEM") is None
        and clocks[0][0].span[1] <= dayparts[0][0].span[0]
        and (_clock_time_marked(clocks[0][0])
             or not _hour_words.isdisjoint(
                 t.text for t in tokens[slice(*clocks[0][0].span)]))
        and _adjacent(clocks[0][0], dayparts[0][0])
        and _same_sentence(clocks[0][0], dayparts[0][0])
        and ("REL_MARKER" not in dayparts[0][0].slots
             or not spec.conventions.evening_apart
             and _is_part_of_today(dayparts[0][0], spec)
             and _beside(clocks[0][0], dayparts[0][0],
                         ("of", "article", "in"))
             and not any(t.text in _to_words for t in tokens[
                 clocks[0][0].span[1]:dayparts[0][0].span[0]])
             and not _postposition_at(tokens, dayparts[0][0].span[1], spec))
        and not tokens[dayparts[0][0].span[0]].break_before)
    if _clock_then_daypart:
        _word = dayparts[0][0].slots["DAYPART"].text
        _joined = compose_daypart_clock(spec, clocks[0][1], dayparts[0][1],
                                        _word, False, False, anchor, _own_night,
                                        late_hours=_late_night)
        # "twelve o'clock at night": an hour word with no "at" can count hours
        # too, so the part of the day has to hold the hour
        _held = _joined is not None and (
            _hour_in_daypart(spec.dayparts[_word], _joined.value.start.hour)
            or ends_named_day(spec, clocks[0][0], _joined, _word))
        _evening = (_joined is not None and evening_or_night_word(spec, _word)
                    and _joined.value.start.hour
                    >= 12 + spec.conventions.night_pm_floor)
        if _day_after:
            # a night named from the evening before it (ru "ночью") has its
            # small hours on another day in this order
            _clock_then_daypart = ((_held or _evening)
                                   and not daypart_follows_evening(
                                       spec.dayparts[_word]))
        else:
            # "eight o'clock at night": "o'clock" is no unit and counts no hours
            _clock_then_daypart = _joined is not None and (
                _held or _clock_time_marked(clocks[0][0])
                or _evening
                and clocks[0][0].span[1] < dayparts[0][0].span[0]
                and _beside(clocks[0][0], dayparts[0][0], ("at",))
                and any(t.text in _hour_words and t.text not in spec.units
                        for t in tokens[slice(*clocks[0][0].span)]))
    _clock_apart_daypart = (
        len(clocks) == 1 and len(dayparts) == 1 and not eff_dates
        and _trailing(clocks[0][0], dayparts[0][0], dayparts[0][0].span[0]))
    if _clock_apart_daypart:
        _word = dayparts[0][0].slots["DAYPART"].text
        _joined = compose_daypart_clock(spec, clocks[0][1], dayparts[0][1],
                                        _word, False, False, anchor,
                                        late_hours=_late_night)
        _clock_apart_daypart = (_joined is not None
                                and _holds(clocks[0][0], _joined, dayparts[0][0]))
    if (not _week and len(clocks) == 1 and len(dayparts) == 1
            and (_clock_date_daypart or _clock_then_daypart
                 or _clock_apart_daypart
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
        dp_word = dp_match.slots["DAYPART"].text
        dp_name = spec.dayparts[dp_word]
        has_meridiem = clk_match.slots.get("MERIDIEM") is not None
        # EXPLICIT-today day-part ("this evening" -- REL_MARKER "this", or a
        # lexically-fused bare word like "tonight"/"vanavond") must anchor
        # TODAY with no future-roll; a bare, non-explicit day-part ("evening
        # at 3") keeps the clock's own roll-to-tomorrow rule (R117).
        dp_rel_tok = dp_match.slots.get("REL_MARKER")
        dp_is_this = (dp_rel_tok is not None
                      and engine.spec.rel_markers.get(dp_rel_tok.text) == 0)
        dp_is_today_word = (dp_word
                            in engine.spec.daypart_today_words
                            | engine.spec.daypart_yesterday_words)
        force_today = dp_is_this or dp_is_today_word
        # the small hours of a past or a dated night have no day here: "last
        # night at 2 am", "the night of june 3 at 1 am", ro "noaptea trecută"
        past_night = dp_word in spec.daypart_yesterday_words or any(
            spec.rel_markers.get(t.text, 0) < 0
            for t in tokens[max(dp_match.span[0] - 1, 0):dp_match.span[1] + 1])
        small_hours = (
            not past_night
            and all(d.construction in _NIGHT_AFTER_DAYS for d, _ in eff_dates))
        merged_clock = compose_daypart_clock(spec, clk_res, dp_res, dp_word,
                                             has_meridiem, force_today,
                                             anchor, _own_night, small_hours,
                                             _late_night)
        if _opens_at(dp_match, clk_match) and (
                merged_clock is None
                or not has_meridiem
                and not _holds(clk_match, merged_clock, dp_match)):
            # de "heute abend ab 1 uhr": the part of the day does not hold that
            # hour, so the two stay apart
            return _compose(given, engine, tokens, anchor, text, endpoint,
                            from_joins=False, no_range=no_range)
        if merged_clock is None:
            # A genuine contradiction ("morning at 9pm") -- decline the
            # whole reading rather than guess a winner (R57 convention).
            return None, set(), None
        glue_consumed = _composition_glue(dp_match, clk_match)
        if _clock_apart_daypart:
            # "at 8 in the cinema in the evening"
            lead = dp_match.span[0]
            while tokens[lead - 1].text in _in_words | _articles | _of_words:
                lead -= 1
            glue_consumed |= set(range(lead, dp_match.span[0]))
        # "tomorrow we meet in the evening at 8", and not "tonight at 8"
        day = eff_dates[0][0] if len(eff_dates) == 1 else None
        (first, _), (_, last) = sorted((dp_match.span, clk_match.span))
        opens_with_day = (
            day and all(t.text in _day_leads | spec.connectors.get(
                "date_lead", frozenset()) for t in tokens[:day.span[0]])
            and eff_dates[0][1].value.end.replace(tzinfo=None)
            > anchor.replace(tzinfo=None)
            and not (endpoint or past_night
                     or _is_part_of_today(dp_match, spec))
            and eff_dates[0][1].value.end - eff_dates[0][1].value.start
            <= _ONE_DAY_FRAME
            and _closes_clause_of(tokens, day.span[1], first, last, spec)
            and not _exclusion_governing_veto(
                tokens, set(range(first, last)), text, spec))
        if day and (opens_with_day or _adjacent(day, dp_match)):
            day_res = eff_dates[0][1]
            night_after_day = (daypart_follows_evening(dp_name)
                               and eff_dates[0][0].construction
                               in _NIGHT_AFTER_DAYS)
            if night_after_day:
                # the night after the named day's evening
                day_res = compose_date_daypart(day_res, dp_res, dp_name,
                                               after_evening=True)
            # "tomorrow at 2 at night" and "at 2 at night tomorrow" put the
            # clock on the day itself
            small_night_hour = (
                not _clock_then_daypart
                and eff_dates[0][0].construction in _NIGHT_AFTER_DAYS
                and not daypart_follows_evening(dp_name)
                and evening_or_night_word(spec, dp_word)
                and _small_night_hour(dp_name, merged_clock.value.start.hour))
            res = compose_date_clock(day_res, merged_clock)
            still_running = (
                not _daypart_wraps_midnight(dp_name)
                and day_res.value.start.datetime().date() == anchor.date()
                and res.value.start.replace(tzinfo=None).datetime()
                >= anchor.replace(tzinfo=None))
            # the small hours after the evening that the day names, and the
            # midnight that ends it ("morgen Abend um 12")
            if (small_night_hour and not still_running
                    or not night_after_day and ends_named_day(
                        spec, clk_match, merged_clock, dp_word)):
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
        res = compose_date_clock(
            eff_dates[0][1], clk_res,
            night_after or ends_named_day(spec, clk_match, clk_res))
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
    if ([m for m, _r in (clocks or dayparts)] == [rep] and not endpoint
            and not _names_part_of_today(tokens[:rep.span[1]], spec)):
        # "at 10 next week" and "in the morning next week" name no day, and
        # the hour of the anchor's day is not in that week: the week is read
        # and the hour is left over, as in "next week at 10".  A word after
        # the week can make it a part of the next clause: "at 10 next week we
        # travel".
        at = res.value.start.replace(tzinfo=None)
        period = next(
            ((m, r) for m, r in resolved
             if m.construction in ("rel_period", "weekend_ref")
             and r.value.end - r.value.start > _ONE_DAY_FRAME
             and not r.value.start <= at < r.value.end
             and _beside(rep, m, ("on", "in", "at", "article"))
             and (_closes_clause(tokens, m.span[1], spec)
                  if m.span[1] < len(tokens)
                  else not _clause_goes_on.get())), None)
        if period is not None:
            glue_consumed = set(range(rep.span[1], period[0].span[0]))
            rep, res = period
    if not week or not week.issubset(res.consumed):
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
                             "since", "with"})


def _glue_words(spec):
    """The words that can join a date to its clock."""
    return {s for k, words in spec.connectors.items()
            if k not in _SEPARATOR_KEYS
            and k not in ("length_noun", "night_phrase", "recur_part_of_day")
            for s in words}


def _separators(spec, keys=_SEPARATOR_KEYS):
    """The words that only join two distinct references."""
    return {s for k in keys
            for s in spec.connectors.get(k, ())} - _glue_words(spec)


def _is_zone_abbreviation(token):
    """Three to five letters written in capitals inside a mixed-case text
    ("CET", "GMT"), as a zone follows a clock."""
    return token.upper and 3 <= len(token.raw) <= 5 and token.raw.isalpha()


def _postposition_at(tokens, end, spec):
    """How many words the postposition at ``end`` has.  It takes the part of the
    day in front of it off the clock: tr "saat 9'da bu akşam hariç" (except), hu
    "9-kor ma este helyett" (instead of).
    """
    if end == len(tokens) or tokens[end].break_before:
        return 0
    return _match_conn_at(tokens, end, [w.split() for w in spec.postpositions])


def _is_place_phrase(tokens, start, end, spec):
    """Whether ``tokens[start:end]``, the words between a clock and a later part
    of the day, are one phrase of place or company: a lead, at most one article
    or possessive and one word, "in the cinema", "with anna"."""
    # the "on" of "on friday evening" and the "in the" of "in the evening"
    of = spec.connectors.get("of", frozenset())
    glue = {w for k in ("on", "at", "in", "of")
            for w in spec.connectors.get(k, ()) if w in spec.place_leads}
    glue |= spec.connectors.get("article", frozenset()) - of
    # es "en vez de la noche", pt "com exceção desta noite"
    if tokens[end].text in (of | spec.connectors.get(
            "rel_preposed", frozenset())) - spec.place_leads:
        return False
    if tokens[start - 1].text in spec.place_leads:
        start -= 1  # it "alle 7 al bar": the clock holds the "al"
    said = [t.spelled or t.text for t in tokens[start:end]]
    whole = max((len(p) for p in map(str.split, spec.place_phrases)
                 if said[:len(p)] == p), default=0)
    if whole:
        return all(t.text in glue for t in tokens[start + whole:end])
    leads = [w.split() for w in sorted(spec.place_leads, key=len, reverse=True)]
    size = _match_conn_at(tokens, start, leads)
    if not size:
        return False
    start += size
    if start < end - 1:
        start += (tokens[start].spelled or tokens[start].text) in spec.determiners
    return start < end and all(t.text in glue for t in tokens[start + 1:end])


def _named_at(day):
    """The index of the first word that names ``day``: cs "na dnes" is named at
    "dnes"."""
    return min(t.index for t in day.slots.values())


def _opened_by(tokens, at, phrases):
    """Whether one of ``phrases`` ends right before ``tokens[at]``."""
    return any([t.text for t in tokens[max(at - len(p), 0):at]] == p
               for p in map(str.split, phrases))


def _is_every_clock(tokens, at, spec):
    """Whether an "every" stands before the clock at ``at``."""
    every = [w.split() for w in spec.connectors.get("every", ())]
    return any(_match_conn_at(tokens, i, every) for i in range(at))


def _is_request(matches, tokens, spec):
    """Whether ``matches`` are the clock and the part of today of a request:
    "remind me at 8 to call mum tonight".

    The hour is 1 to 11 with no half of the day, the "to" stands right behind
    the clock, the part of the day is after noon and closes the clause, and the
    sentence has no other time and no length."""
    if [m.construction for m in matches] != ["clock_time", "daypart_ref"]:
        return False
    clk, dp = matches
    hour = clk.slots.get("HOUR") or clk.slots.get("CLOCK")
    behind = [t.text for t in tokens[clk.span[1]:dp.span[0]]]
    # "at 8:30": the "at" is no part of the written clock
    at = clk.span[0] - (tokens[clk.span[0] - 1].text
                        in spec.connectors.get("at", ()))
    return (_opened_by(tokens, at, spec.requests)
            and bool(behind) and behind[0] in spec.connectors.get("to", ())
            and clk.slots.keys() <= {"HOUR", "MINUTE", "CLOCK", "FRACTION"}
            and hour is not None
            and 1 <= int(re.match(r"\d+", hour.text)[0]) <= 11
            and _is_part_of_today(dp, spec)
            # "to finish the report by this evening", "to eat except tonight"
            and not _opened_by(tokens, dp.span[0], spec.exclusion_triggers | {
                w for k in ("by", "until", "before", "after", "from")
                for w in spec.connectors.get(k, ())})
            and _daypart_pm_side(spec.dayparts[dp.slots["DAYPART"].text])
            and (dp.span[1] == len(tokens) or tokens[dp.span[1]].break_before)
            and _closes_clause_of(tokens, clk.span[1], *dp.span, spec,
                                  ("and", "or"))
            and spec.request_topics.isdisjoint(behind)
            and spec.units.keys().isdisjoint(t.text for t in tokens))


def _is_night_of_clock(clk, dp, resolved, tokens, spec):
    """Whether the clock surely belongs to the night ``dp``.  A night with a
    name, de "heute Nacht" or "Freitag Nacht", takes no other day.  "In der
    Nacht" takes one day beside it, or none where it is a plain night, in a text
    with no unread number and no unread word for a day or longer."""
    of, at, articles = (spec.connectors.get(k, ()) for k in ("of", "at", "article"))
    others = [(m, r) for m, r in resolved if m is not clk and m is not dp]
    # fr "cette nuit de 23 heures à 5 heures": "à" opens a clock too, and the
    # range does not join its night
    if (tokens[max(clk.span[0] - 1, 0)].text in of
            and any(m.span[1] == clk.span[0] - 1 for m, _ in resolved)
            and {" ".join(w) for w in _conn_surfaces(spec, "to", _RANGE_TO)} & set(at)):
        return False
    if _is_part_of_today(dp, spec) or len(others) > 1:
        return not others
    if not others and not _is_plain_night(clk, dp, tokens, spec):
        return False
    for day, res in others:
        # "in der Nacht auf Freitag" is the night before Friday, and so can be
        # ar "ليلة الجمعة"
        behind = day.span[0] > dp.span[0]
        lo, hi = (dp.span[1], day.span[0]) if behind else (day.span[1], dp.span[0])
        links = {*of, *articles} if behind else _glue_words(spec)
        # fr "la nuit de Noël" is the night before the feast.  Any construction
        # not in the set is no date that takes a clock: "am nächsten Tag"
        if (day.construction not in _COMPOSABLE_DATES
                or res.value.end - res.value.start > timedelta(days=1)
                or behind and day.construction in ("holiday_ref", "new_year_ref")
                or behind and lo == hi and day.construction != "named_day"
                or any(t.text not in links for t in tokens[lo:hi])
                or any(t.break_before for t in tokens[lo:hi + 1])):
            return False
        if lo == hi and not behind:
            return True
    read = {i for m, _ in resolved for i in range(*m.span)}
    return not any(t.is_number or t.text in spec.day_or_longer
                   for i, t in enumerate(tokens)
                   if i not in read
                   # the article "einen", which folds to 1
                   and not (t.value == 1 and not t.ordinal
                            and (t.char_end or 0) - (t.char_start or 0) > 1))


def _is_plain_night(clk, dp, tokens, spec):
    """Whether the night is the night phrase alone: "in der Nacht um 23 Uhr", and
    not "in der vorletzten Nacht" or "in der Nacht vor der Hochzeit", which are
    other nights.  The locale must list its words for a day or longer."""
    def words(*names):
        return {w for name in names for w in spec.connectors.get(name, ())}

    night = dp.slots["DAYPART"].index
    prepositions = words("in", "on", "at", "during", "of", "every")
    lead = night - 1
    # an article alone is no sign: nb "den natten" is "that night"
    if lead > 0 and tokens[lead].text in words("article") - prepositions:
        lead -= 1
    in_front = (night in (0, clk.span[1]) or tokens[night].break_before
                or tokens[lead].text in prepositions)
    between = {t.text for t in tokens[dp.span[1]:clk.span[0]]}
    return (bool(spec.day_or_longer) and in_front
            and between <= words("at", "hour_approx", "from", "to", "until",
                                  "article"))


def _is_part_of_today(dp, spec):
    """Whether ``dp`` is a part of the day of the anchor: "this evening",
    "tonight"."""
    rel, word = dp.slots.get("REL_MARKER"), dp.slots["DAYPART"].text
    return (word in spec.tonight_words or word in spec.daypart_today_words
            or rel is not None and spec.rel_markers.get(rel.text) == 0)


def _closes_clause_of(tokens, day_end, start, end, spec,
                      joins=_SEPARATOR_KEYS):
    """Whether the clock or range ``tokens[start:end]`` closes the clause of
    the day that ends before ``day_end``: "tomorrow I have a meeting at 6 pm".

    A break or the end follows it, or a word of ``clock_tails``; if not, a
    report opens at it ("Monday he said at 3 o'clock he left").  Only the word
    after the day may carry a break, and no word between them joins two
    references (the connector keys ``joins``) or opens a clause.
    """
    if not (day_end < start <= day_end + _FRONTED_GAP) \
            or tokens[start].break_before \
            or any(t.sentence_break_before for t in tokens[day_end:start + 1]):
        return False
    if end < len(tokens) and _is_zone_abbreviation(tokens[end]):
        end += 1
    if end < len(tokens) and not (tokens[end].break_before
                                  or tokens[end].text in spec.clock_tails):
        return False
    stops = (_separators(spec, joins) | spec.contrast_words
             | spec.subordinators)
    between = tokens[day_end:start]
    if any(t.break_before for t in between[1:]):
        return False
    # da "om" is "if", and "in" directly before a part of the day: "om aftenen"
    if tokens[start].text in spec.dayparts \
            and between[-1].text in spec.connectors.get("in", ()):
        between = between[:-1]
    return stops.isdisjoint(t.text for t in between)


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


def _fold_count_weekday(resolved, spec, tokens, text, no_range):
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
    # "friday evening in two weeks": the time of the weekday stands between, but
    # not at the end of a range.  In "in two days at 9 friday evening" it is the
    # time of the count
    timed = {i for m, _r in resolved
             if no_range and hi == off_match.span
             and m.construction in ("daypart_ref", "clock_time")
             for i in range(*m.span)}
    between = [i for i in range(lo[1], hi[0]) if i not in timed]
    if any(tokens[i].text not in links for i in between):
        return resolved, set()
    # "friday evening, in two weeks we move"
    if len(between) < hi[0] - lo[1] and any(
            tokens[i].break_before for i in range(lo[1], hi[0] + 1)):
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


_WRITTEN_CLOCK = re.compile(r"([01]?\d|2[0-3]):[0-5]\d")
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


def _hour_is_open(clk, res, spec):
    """Whether the clock ``clk`` can be in both halves of the day: "9", "9:30"
    and "half past nine", and not "20", "09:30", "9 am" or "noon"."""
    written = clk.slots.get("CLOCK")
    return (1 <= res.value.start.hour <= 12 and "LANDMARK" not in clk.slots
            and not _decides_half(clk.slots.get("MERIDIEM"), clk, spec)
            and (written is None
                 or _DIGIT_CLOCK.fullmatch(written.raw) is not None))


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
        today = len(clocks) == 1 and _is_today(rep, spec)
        if not today:
            return res
        clock_match = clocks[0]
    if clock_match.construction != "clock_time":
        return res
    zoned = "ZONE" in clock_match.slots
    # A fraction or a to/past offset keeps the twelve-hour spoken count,
    # unless the locale adds minutes after the clock word in the 24-hour count.
    direction = clock_match.slots.get("CLOCKDIR")
    adds_minutes = (spec.conventions.clock_word_minutes_24h
                    and direction is not None
                    and "MINUTE" in clock_match.slots
                    and spec.clock_dirs[direction.text] > 0)
    if (spec.conventions.clock_word_24h
            and "FRACTION" not in clock_match.slots
            and (direction is None or adds_minutes)
            and any(
            tokens[i].text in spec.connectors.get("oclock", ())
            for i in range(clock_match.span[0],
                           min(clock_match.span[1] + 1, len(tokens))))):
        return res
    # "12 noon" names its instant
    if "LANDMARK" in clock_match.slots:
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
    if zoned and not pm:
        # a zoned lone hour keeps its written reading; only a pm word decides
        return res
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
    if zoned:
        moment = moment.replace(tzinfo=start.tzinfo)
    return replace(res, value=DateSpan(moment, moment + (
        res.value.end - res.value.start), res.value.basis))


def _resolve_core(tokens, engine, anchor, text, enable=(),
                  jurisdiction=None, scale_mode="short", endpoint=False):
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


class _WholeRefusal(tuple):
    """The empty ``resolved`` of :func:`_compose_core` when the utterance as a
    whole has no reading, so no runner-up stands either (fr "lundi en huit à
    10h": the clock has no day to land on)."""


WHOLE_REFUSAL = _WholeRefusal()


def _compose_core(tokens, engine, anchor, enable=(), jurisdiction=None,
                  text=None, scale_mode="short", whole=False,
                  endpoint=False):
    """:func:`_compose_with`, and once more without the clocks after "на"
    when their day is not read (:func:`_clock_has_its_day`)."""
    def run(**kept):
        return _compose_with(tokens, engine, anchor, enable, jurisdiction,
                             text, scale_mode, whole, endpoint, **kept)

    resolved, winner = run()
    if (engine.spec.counted_meridiems
            and any(part_of_day_clock(tokens, m, engine.spec)
                    for m, _r in resolved)
            and not _clock_has_its_day(tokens, resolved, winner,
                                       engine.spec, text)):
        return run(part_of_day_clocks=False)
    return resolved, winner


def _clock_has_its_day(tokens, resolved, winner, spec, text) -> bool:
    """Whether the reading with a clock such as "на 6 вечера" takes every
    word for a day.  "на 6 вечера с понедельника", "5-го на 6 вечера" and "к
    среде на 6 вечера" are not today at 18:00.  Any digit that stays out can
    be a date, so "с 5 друзьями" hides the clock too, and so does a number
    above 24 in words; only the old hour of a move, "с 5 на 6 вечера", is
    none."""
    if winner is None:
        return False
    consumed = winner[1]
    if any(consumed.isdisjoint(range(*m.span)) for m, _r in resolved):
        return False
    bounds = frozenset().union(*(spec.connectors.get(k, ()) for k in (
        "from", "since", "until", "to", "before", "after", "between")))
    for i, t in enumerate(tokens):
        if t.index in consumed:
            continue
        after = i + 1
        while after < len(tokens) and tokens[after].text in spec.meridiems \
                and tokens[after].index not in consumed:
            after += 1
        # a folded number has its digits in ``text``, its word in the source
        said = (text[t.char_start:t.char_end].lower()
                if t.char_start is not None else t.raw)
        date = (not spec.unread_days.isdisjoint((t.text, *said.split()))
                or t.day_ordinal
                and not said.endswith(tuple(spec.hour_endings))
                or t.is_number and t.value > 24)
        if (not date and t.is_number and i and tokens[i - 1].text in bounds
                and after < len(tokens) and tokens[after].index in consumed):
            continue
        if (date or t.day_ordinal or any(c.isdigit() for c in said)
                or spec.units.get(t.text) in ("day", "week", "month", "year")):
            return False
        # "до завтра на 7 утра"
        if (t.text in bounds and i + 1 < len(tokens)
                and tokens[i + 1].index in consumed):
            return False
    return True


def _count_from_dates(tokens, resolved, engine, anchor, text, scale_mode,
                      enable=(), jurisdiction=None, refused=()):
    """``resolved`` with each length counted from its date: "two days before
    christmas", "in 5 business days"."""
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
    # already-resolved reference).
    return apply_anchored_offset(tokens, resolved, engine.spec, text,
                                 resolve_ref)


def _compose_with(tokens, engine, anchor, enable, jurisdiction, text,
                  scale_mode, whole, endpoint, part_of_day_clocks=True):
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
    veto = lambda m: (   # noqa: E731
        _candidate_veto(tokens, m, engine.spec, endpoint)
        or not part_of_day_clocks and part_of_day_clock(tokens, m, engine.spec))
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
    resolved = _count_from_dates(tokens, resolved, engine, anchor, text,
                                 scale_mode, enable, jurisdiction, refused)
    count = apply_ordinal_count(tokens, engine.spec, anchor)
    if count is not None:
        claimed = set(range(*count[0].span))
        resolved = [(m, r) for m, r in resolved
                    if not any(i in claimed for i in range(*m.span))]
        if count[1] is not None:
            resolved.append(count)
    if not resolved:
        return resolved, None
    # widen a date carrying the locale's "week of" marker to its whole week
    resolved = _apply_week_of(tokens, resolved, engine.spec)
    res, label_consumed, rep = _compose(resolved, engine, tokens, anchor,
                                        text, endpoint,
                                        no_range=whole and not endpoint
                                        and not _period_stays_apart.get())
    if res is None:
        # A day-part+clock meridiem contradiction ("morning at 9pm") --
        # _compose declined the whole reading rather than pick a winner.
        return resolved, None
    return resolved, (res, set(res.consumed) | label_consumed, rep)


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
    lang = resolve_tag(lang)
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
                                 got.construction in _DAY_WINNERS,
                                 _is_in_written_year(got.match, got.span)):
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
