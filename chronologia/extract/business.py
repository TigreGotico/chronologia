"""Business-day counting ("in 5 business days", "the next working day",
"3 working days after christmas").

A **business day** (a.k.a. working day) is a calendar day that is neither a
weekend day nor a public holiday:

* the *weekend* is the locale's own two-day rest period -- the pair of
  weekdays ``(weekend_start, weekend_start+1)`` read from
  :attr:`~chronologia.extract.model.Conventions.weekend_start` (Saturday+Sunday
  in the Western default, Friday+Saturday where a locale declares it), never
  hard-coded here;
* a *public holiday* is looked up through the shared civil-holiday engine
  (:func:`~chronologia.civil_holidays.is_civil_holiday` with
  ``categories=("public",)``), which **requires a jurisdiction**.  Holiday data
  is never re-derived here -- the calendar owns it.

Because the holiday calendar is jurisdiction-scoped, the public edge takes an
optional ``jurisdiction`` (``extract_timespan(..., jurisdiction='PT')``).  With
**no jurisdiction** the count is *holiday-blind*: a business day is simply a
non-weekend weekday.  This is an honest, documented default -- weekday counting
is universal, but which weekdays are public holidays is not knowable without a
jurisdiction.

On the ``ouvrable``/``ouvré`` distinction (and the like in other languages):
French law draws a fine line between *jours ouvrables* (all days except the
weekly rest day and public holidays, historically up to six per week) and
*jours ouvrés* (days actually worked, typically five).  Chronologia does not
model that payroll-grade distinction: **both** surfaces resolve to the same
Monday-to-Friday-minus-public-holidays business day, matching the everyday
"working day" sense a speaker means when they say "in five working days".

Two shapes fire, both by composition on the token stream (objects-in,
objects-out), mirroring :mod:`chronologia.extract.anchored`:

* **count from the anchor** ("in N business days", "N working days", "the next
  working day" == N=1): the N-th business day strictly after the anchor date, a
  day-wide span;
* **count from a resolved reference** ("3 working days after christmas", "two
  business days before new year"): the same count, but taken from a
  date-resolving submatch the engine already produced -- the reference is
  *whatever was resolved* just past the ``after``/``before`` marker.

The surfaces are a per-locale fact (``marker_business.voc``: business/working,
dia útil, día hábil/laborable, Werktag/Arbeitstag, jour ouvrable/ouvré); the
counting logic is generic.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional, Set, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.anchored import _gap_words, _offset_base
from chronologia.extract.impossible import decline, ordinal
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.pipeline import consumed_extent
from chronologia.extract.resolver import (DATE_CONSTRUCTIONS, _add_months,
                                              _day_span, _is_business_day,
                                              _midnight)

Pair = Tuple[Match, Resolution]


def _nth_business_day(base: datetime, n: int, sign: int, weekend_start: int,
                      jurisdiction: Optional[str]) -> Optional[datetime]:
    """The ``n``-th business day strictly after (``sign>0``) or before
    (``sign<0``) the midnight of ``base``, or ``None`` when it lies outside the
    range ``datetime`` holds.

    Every full week holds five business days, so without a jurisdiction the
    whole weeks of the count are jumped in one step.  A holiday calendar
    leaves no such shortcut and the count walks day by day, so a count larger
    than the days left in the range is refused before the walk.
    """
    day = _midnight(base)
    if n > ((datetime.max if sign > 0 else datetime.min) - day).days * sign:
        return None
    step = timedelta(days=1 if sign > 0 else -1)
    weeks = 0 if jurisdiction or n < 1 else (n - 1) // 5
    try:
        day += weeks * 7 * step
        seen = weeks * 5
        while seen < n:
            day += step
            if _is_business_day(day, weekend_start, jurisdiction):
                seen += 1
    except OverflowError:
        return None
    return day


def _out_of_range(n: int) -> str:
    return f"the {ordinal(n)} business day is outside the dates a calendar holds"


_REFERENCE_OUT_OF_RANGE = ("the date that the business days count from is "
                           "outside the dates a calendar holds")


def _is_day_unit(tok: Token, spec: LangSpec) -> bool:
    return spec.units.get(tok.text) == "day"


def _dom_ref(tokens, p: int, spec: LangSpec, anchor: datetime
             ) -> Optional[Tuple[datetime, int]]:
    """A bare day-of-month reference ("the 1st", "the 15th") at position ``p``.

    Reuses the ``month_day_ref`` prefer-future resolution: the Nth day of the
    anchor's month, rolled to next month when that day has already passed.
    Returns ``(value, end_index)`` where ``value`` is midnight of the resolved
    date and ``end_index`` is one past the ordinal token; otherwise ``None``.
    """
    if p >= len(tokens):
        return None
    tok = tokens[p]
    if not (tok.is_number and tok.value and 1 <= int(tok.value) <= 31):
        return None
    day = int(tok.value)
    try:
        value = datetime(anchor.year, anchor.month, day)
    except ValueError:
        return None
    prefer_future = spec.construction_flags.get(
        "month_day_ref", {}).get("prefer_future", False)
    if prefer_future and value < _midnight(anchor):
        value = _add_months(value, 1)
    return value, p + 1


def _has_dir_marker(tokens, hi: int, spec: LangSpec, gap) -> bool:
    """Whether an ``after``/``before`` directional marker sits just past ``hi``
    (modulo an article/of gap), regardless of whether its reference resolves.

    Distinguishes a bare "in N business days" (no marker -> anchor-relative
    fallback is right) from "N business days before <X>" whose reference failed
    to resolve (a marker IS present -> declining is right, not guessing forward
    from the anchor)."""
    k = hi
    while k < len(tokens) and tokens[k].text in gap:
        k += 1
    surfaces = (spec.connectors.get("after", frozenset())
                | spec.connectors.get("before", frozenset()))
    for surface in surfaces:
        w = surface.split()
        if [t.text for t in tokens[k:k + len(w)]] == w:
            return True
    return False


def _date_ref(tokens, hi: int, resolved: List[Pair], spec: LangSpec,
              gap, anchor: datetime, resolve_ref=None
              ) -> Optional[Tuple[Optional[datetime], int, int, Set[int]]]:
    """A ``after``/``before`` reference sitting just past the business unit.

    Returns ``(base_datetime, sign, end_index, consumed_ids)`` when a
    directional marker at ``hi`` (modulo an article/of gap) is followed by a
    date-resolving submatch; otherwise ``None``.  ``base_datetime`` is ``None``
    for a reference outside the range ``datetime`` holds.

    The flat scan of ``resolved`` only sees matcher-native references.  When it
    finds none at the reference position, ``resolve_ref`` (when threaded) is the
    additive fallback: it recurses the reference token slice through the
    single-span core, so a **composed** reference -- itself an offset ("the
    monday after christmas"), an nth-weekday-of-month, ... -- also binds.  The
    recursion returns consumed positions in the *original* stream, so the outer
    remainder stays correct.
    """
    after = spec.connectors.get("after", frozenset())
    before = spec.connectors.get("before", frozenset())
    k = hi
    while k < len(tokens) and tokens[k].text in gap:
        k += 1
    for words_set, sign in ((after, 1), (before, -1)):
        for surface in sorted(words_set, key=lambda s: len(s.split()),
                              reverse=True):
            w = surface.split()
            if [t.text for t in tokens[k:k + len(w)]] != w:
                continue
            p = k + len(w)
            while p < len(tokens) and tokens[p].text in gap:
                p += 1
            flat = next(((m, r) for m, r in resolved
                         if m.construction in DATE_CONSTRUCTIONS
                         and m.span[0] == p), None)
            # the composed-reference fallback: a reference that is itself a
            # composed construction ("the monday after christmas") extends
            # strictly beyond the bare matcher-native match the flat scan sees
            # ("monday").  Recurse, and prefer it ONLY when it reaches further
            # than the flat match -- so every reference the flat scan already
            # covers in full keeps its exact binding.
            if resolve_ref is not None and p < len(tokens):
                got = resolve_ref(p)
                if got is not None and got[1]:
                    rec_end = max(got[1]) + 1
                    if flat is None or rec_end > flat[0].span[1]:
                        ref_start, consumed = got
                        base = AstroDate(ref_start.year, ref_start.month,
                                         ref_start.day).datetime()
                        ids = set(consumed) | set(range(hi, p))
                        return base, sign, rec_end, ids
            if flat is not None:
                m, r = flat
                s = _offset_base(r.value, sign, "day")
                base = AstroDate(s.year, s.month, s.day).datetime()
                ids = set(range(m.span[0], m.span[1])) | set(range(hi, p))
                return base, sign, m.span[1], ids
            # last-resort: a bare day-of-month reference ("after the 1st") that
            # does not resolve standalone -- reuse the prefer-future day-of-month
            # rule so the count runs from that date.
            dom = _dom_ref(tokens, p, spec, anchor)
            if dom is not None:
                base, dom_end = dom
                return base, sign, dom_end, set(range(hi, dom_end))
    return None


#: connector files that list nouns or adjectives, not linking words
_WORD_CLASS_SUFFIXES = ("_noun", "_adjective")


def _bare_article_count(tokens, start: int, spec: LangSpec) -> bool:
    """Whether the count is an indefinite article (``marker_frame_indef.voc``,
    or a spelled numeral 1 that the tokenizer folds it into) with no connector
    before it, in a language with that file.

    "Para muitos enfermeiros, um dia útil parece longo" talks about any
    business day.  "Dentro de um dia útil" and "em um dia útil" count from
    now: a connector, or a word from ``marker_business_lead.voc`` ("binnen
    één werkdag"), stands before the article.
    A lead of two tokens from ``marker_business_lead.voc`` counts too: "d'ici un jour ouvré".
    """
    articles = spec.connectors.get("frame_indef")
    t = tokens[start]
    spelled = t.char_start is not None and t.char_end - t.char_start != len(t.raw)
    if not articles or not (t.raw.lower() in articles or (t.value == 1 and spelled)):
        return False
    skip = (_WORD_CLASS_SUFFIXES
            if spec.conventions.business_article_skips_word_classes else ())
    if start == 0:
        return True
    if any(tokens[start - 1].text in v for k, v in spec.connectors.items()
           if not (skip and k.endswith(skip))):
        return False
    phrases = [lead.split() for lead in spec.connectors.get("business_lead", ())]
    return not any(len(p) <= start and [w.text for w in tokens[start - len(p):start]] == p
                   for p in phrases)


def _article_lacks_lead(tokens, start: int, hi: int, spec: LangSpec) -> bool:
    """Whether the indefinite article at ``start`` names a kind of day: no lead
    word before it, or a modifier from ``marker_business_modifier.voc`` right
    after the unit ("um dia útil tão cansativo", "einem Arbeitstag voller
    Termine").  A trail word after the unit ("einen Werktag später") counts
    as a lead."""
    if not spec.conventions.business_article_needs_lead:
        return False
    t = tokens[start]
    spelled = t.char_start is not None and t.char_end - t.char_start != len(t.raw)
    if t.value != 1 or not spelled:
        return False
    after = tokens[hi].text if hi < len(tokens) else None
    if after in spec.connectors.get("business_modifier", ()):
        return True
    if after in spec.connectors.get("business_trail", ()):
        return False
    leads = (spec.connectors.get("in", frozenset())
             | spec.connectors.get("after", frozenset())
             | {w for w, sign in spec.directions.items() if sign > 0})
    if any(w.text in leads for w in tokens[max(0, start - 2):start]):
        return False
    phrases = [lead.split() for lead in spec.connectors.get("business_lead", ())]
    return not any([w.text for w in tokens[start - len(p):start]] == p
                   for p in phrases)


def _article_count_lead(tokens, lo: int, hi: int, spec: LangSpec) -> Optional[int]:
    """Index of the article in "<lead> un jour ouvré", where an indefinite
    article just before the business unit counts one day.  Only a lead from
    ``marker_business_lead.voc`` qualifies (a multi-word entry matches
    consecutive tokens, "d ici"), so "un jour ouvrable comme un autre" names
    no offset.  The unit must end its clause: "dans un jour ouvré normal"
    names a kind of day, not a point in time."""
    if hi < len(tokens) and not tokens[hi].break_before:
        return None
    leads = spec.connectors.get("business_lead", ())
    art = lo - 1
    if art < 1 or tokens[art].text not in spec.connectors.get("indef", ()):
        return None
    for lead in leads:
        words = lead.split()
        first = art - len(words)
        if (first >= 0 and [t.text for t in tokens[first:art]] == words
                and not any(t.break_before for t in tokens[first + 1:lo + 1])):
            return art
    return None


def apply_business_days(tokens, resolved: List[Pair], spec: LangSpec,
                        anchor: datetime,
                        jurisdiction: Optional[str],
                        resolve_ref=None, refused=()) -> List[Pair]:
    """Rewrite a "in N business days" / "the next working day" / "N working
    days after <date>" phrase into its day-wide business-day span.

    A business phrase claims its tokens and drops any weaker match overlapping
    them, exactly as the other anchor-relative passes do.  The n-th business
    day of a month is a ``scoped_ordinal`` reading: this pass leaves the words
    of such a match, resolved or ``refused``, to it.
    """
    surfaces = spec.connectors.get("business")
    if not surfaces:
        return resolved
    gap = _gap_words(spec) | frozenset(spec.connectors.get("article", ())) \
        | frozenset(spec.connectors.get("in", ()))
    nextw = frozenset(s for s, v in spec.rel_markers.items() if v > 0)
    weekend_start = spec.conventions.weekend_start
    n = len(tokens)
    for i, t in enumerate(tokens):
        if t.text not in surfaces:
            continue
        lo, hi = i, i + 1
        # a bare day unit adjacent to the marker (either order) is part of the
        # business unit: "business days" / "dias úteis".  A one-word compound
        # ("Werktag") stands alone.
        if hi < n and _is_day_unit(tokens[hi], spec):
            hi += 1
        elif lo - 1 >= 0 and _is_day_unit(tokens[lo - 1], spec):
            lo -= 1
        # the count sits just left of the business unit
        j = lo - 1
        while j >= 0 and tokens[j].text in gap:
            j -= 1
        if j >= 0 and tokens[j].is_number and tokens[j].value \
                and tokens[j].value >= 1:
            count, start = int(tokens[j].value), j
        elif j >= 0 and tokens[j].text in nextw:
            count, start = 1, j
        elif (lead := _article_count_lead(tokens, lo, hi, spec)) is not None:
            count, start = 1, lead
        else:
            continue
        # an n-th business day of a month is a scoped_ordinal reading; this
        # pass leaves its words to it, also when it was refused
        if any(m.construction == "scoped_ordinal" and m.span[0] <= i < m.span[1]
               for m in [*refused, *(m for m, _ in resolved)]):
            continue
        # swallow a leading "in" marker ("in 5 business days") into the claim so
        # it does not strand in the remainder -- the clock ("... at 3pm") that
        # composes onto this span must not see "in" as leftover text.
        inwords = frozenset(spec.connectors.get("in", ()))
        while start - 1 >= 0 and tokens[start - 1].text in inwords:
            start -= 1
        ref = _date_ref(tokens, hi, resolved, spec, gap, anchor, resolve_ref)
        if ref is not None:
            base, sign, end, claimed = ref
            claimed = claimed | set(range(start, hi))
        elif _has_dir_marker(tokens, hi, spec, gap):
            # "N business days before/after <X>" was written but <X> did not
            # resolve (e.g. a holiday special-cased outside `resolved`).  Decline
            # rather than silently computing N business days FORWARD from the
            # anchor -- that drops the marker, inverts a "before", and fabricates
            # an unrelated date.  The plain (non-business) offset path already
            # returns None for the same input; match it.
            continue
        elif _bare_article_count(tokens, start, spec) \
                or _article_lacks_lead(tokens, start, hi, spec):
            continue
        else:
            base, sign, end = anchor, 1, hi
            claimed = set(range(start, hi))
        value = None if base is None else _nth_business_day(
            base, count, sign, weekend_start, jurisdiction)
        kept = [(m, r) for m, r in resolved
                if not (set(range(*m.span)) & claimed)]
        if value is None:
            decline(_REFERENCE_OUT_OF_RANGE if base is None
                    else _out_of_range(count), consumed_extent(tokens, claimed))
            return kept
        kept.append((Match("business_days", (start, end), {}),
                     Resolution(_day_span(value), tuple(sorted(claimed)))))
        return kept
    return resolved
