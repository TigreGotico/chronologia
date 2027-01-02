"""Anchored arithmetic: an offset applied to an already-resolved reference.

* offset-from-reference ("two weeks after easter", "the monday after
  christmas"): a signed unit offset or a strict weekday roll applied to the
  date-resolving match that follows a directional marker.
* ordinal counting from the anchor ("3 fridays from now", "the weekend after
  next"): synthesised from the token stream, so it fires with no reference
  match.

Every surface comes from the language's vocabulary; the logic is generic.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Callable, List, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan, _days_in_month
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import (DATE_CONSTRUCTIONS, _WEEK_START,
                                              _day_span, _midnight, _week_span,
                                              ends_named_day)

Pair = Tuple[Match, Resolution]


def _phrases(surfaces) -> List[List[str]]:
    """Connector surfaces split into word lists, longest first."""
    return sorted((s.split() for s in surfaces), key=len, reverse=True)


def _gap_words(spec: LangSpec) -> frozenset:
    """Function words that may sit between a directional marker and its
    reference: articles, indefinite articles and ``of`` contractions
    (Romance "após **a** páscoa", "antes **do** natal")."""
    return (frozenset(spec.connectors.get("article", ()))
            | frozenset(spec.connectors.get("indef", ()))
            | frozenset(spec.connectors.get("of", ())))


def _astro_add_months(start: AstroDate, months: int) -> AstroDate:
    """``start`` plus whole months in AstroDate space (stdlib datetime overruns BC years)."""
    total = start.month - 1 + months
    year = start.year + total // 12
    month = total % 12 + 1
    day = min(start.day, _days_in_month(year, month))
    return start.replace(year=year, month=month, day=day)


def _shift(start: AstroDate, unit: str, step: float) -> AstroDate:
    """``start`` plus ``step`` of ``unit``, in AstroDate space."""
    if unit == "second":
        return start + timedelta(seconds=step)
    if unit == "minute":
        return start + timedelta(minutes=step)
    if unit == "quarter_hour":
        return start + timedelta(minutes=15 * step)
    if unit == "hour":
        return start + timedelta(hours=step)
    if unit == "day":
        return start + timedelta(days=step)
    if unit == "week":
        return start + timedelta(weeks=step)
    if unit == "fortnight":
        return start + timedelta(weeks=2 * step)
    if unit == "month":
        return _astro_add_months(start, int(step))
    month_steps = {"year": 12, "decade": 120, "century": 1200,
                   "millennium": 12000}
    if unit in month_steps:
        return _astro_add_months(start, int(step) * month_steps[unit])
    raise ValueError(f"unsupported offset unit {unit!r}")


def _roll_weekday(base: AstroDate, target: int, sign: int) -> AstroDate:
    """The named ``target`` weekday strictly after (``sign>0``) or strictly
    before (``sign<0``) the midnight ``base``."""
    if sign > 0:
        ahead = (target - base.weekday()) % 7 or 7
        return base + timedelta(days=ahead)
    back = (base.weekday() - target) % 7 or 7
    return base - timedelta(days=back)


def _astro_day_span(d: AstroDate) -> DateSpan:
    """Day-wide span ``[midnight(d), next midnight)`` for an AstroDate outside datetime's range."""
    start = d.replace(hour=0, minute=0, second=0, microsecond=0)
    return DateSpan(start, start + timedelta(days=1))


#: the longest a unit can be, to compare an offset unit with the reference
#: it counts from
_LONGEST_UNIT = {
    "second": timedelta(seconds=1), "minute": timedelta(minutes=1),
    "quarter_hour": timedelta(minutes=15),
    "hour": timedelta(hours=1), "day": timedelta(days=1),
    "week": timedelta(weeks=1), "fortnight": timedelta(weeks=2),
    "month": timedelta(days=31), "year": timedelta(days=366),
    "decade": timedelta(days=3653), "century": timedelta(days=36525),
    "millennium": timedelta(days=365250),
}


def _offset_base(span: DateSpan, sign: int,
                 unit: Optional[str] = None) -> AstroDate:
    """The instant an offset counts from.

    Before the reference, its first day.  After it, a unit shorter than a
    day counts from the end of the reference: "12 hours after next summer"
    is 1 September at 12:00.  A longer unit that is still shorter than the
    reference counts from its last day: "two weeks after the summer" counts
    from 31 August, the last day of meteorological summer.  A unit as long
    as the reference or longer counts unit by unit from its first day:
    "2 years after 1990" is 1992, and "a month after march" is April.  A
    weekday offset ("the monday after X") has no unit and counts from the
    last day.
    """
    if sign > 0 and unit is not None \
            and _LONGEST_UNIT[unit] < timedelta(days=1):
        return span.end
    after_end = sign > 0 and (
        unit is None or _LONGEST_UNIT[unit] < span.end - span.start)
    s = span.end - timedelta(microseconds=1) if after_end else span.start
    return AstroDate(s.year, s.month, s.day)


# -- feature 1: offset-from-reference -------------------------------------

def _parse_preamble(tokens: Tuple[Token, ...], c0: int, spec: LangSpec,
                    gap: frozenset) -> Optional[dict]:
    """Read the offset pre-amble ending just before token ``c0`` (the
    directional marker's first token).

    Two shapes: a unit offset (``[article] [NUM|QUANT] UNIT``) or a weekday
    roll (``[article] WEEKDAY``).  Returns a descriptor or ``None``.
    """
    lead = spec.connectors.get("offset_lead", frozenset())
    articles = spec.connectors.get("article", frozenset())
    j = c0 - 1
    if j < 0:
        return None
    tj = tokens[j]
    if tj.text in spec.units:
        unit = spec.units[tj.text]
        start = j
        qty = 1.0
        explicit_qty = False
        if j - 1 >= 0:
            p = tokens[j - 1]
            if p.ordinal and unit in _SUB_DAY_UNITS:
                return None     # lt "trečią valandą" is at three o'clock
            if p.is_number and p.value is not None:
                qty, start, explicit_qty = float(p.value), j - 1, True
            elif p.text in spec.quantifiers:
                qty, start, explicit_qty = spec.quantifiers[p.text], j - 1, True
        # a DEFINITE article directly heading the bare (uncounted) unit
        # ("**the** week after...") names the calendar grain itself, unlike
        # an indefinite article/bare count ("a week after...", "2 weeks
        # after...") which names a plain arithmetic offset -- see
        # ``_try_offset``'s week-widening.
        counted = explicit_qty or (
            j > 0 and tokens[j - 1].text in spec.connectors.get("indef", ()))
        definite = (not explicit_qty and start - 1 >= 0
                   and tokens[start - 1].text in articles)
        if start - 1 >= 0 and tokens[start - 1].text in gap:
            start -= 1
        # a lead-in preposition heading the offset phrase ("**cu** 3 zile
        # înainte de ...", Romanian "with three days before"): consumed so it
        # is not stranded in the remainder.
        if start - 1 >= 0 and tokens[start - 1].text in lead:
            start -= 1
        return {"kind": "unit", "unit": unit, "qty": qty, "start": start,
                "definite": definite, "counted": counted}
    if tj.text in spec.weekdays:
        start = j
        if start - 1 >= 0 and tokens[start - 1].text in gap:
            start -= 1
        return {"kind": "weekday", "weekday": spec.weekdays[tj.text],
                "start": start}
    return None


#: sub-day units: a "before"/"after" shift of these magnitudes is exact
#: clock arithmetic (minutes/seconds matter), unlike the calendar-grain
#: units ("day" and wider) whose shift is a whole-civil-day step.
_SUB_DAY_UNITS = frozenset({"minute", "hour"})


def _offset_glue(spec: LangSpec) -> frozenset:
    """Function words that may legitimately bridge a resolved date and an
    adjacent clock time within one reference ("March 3 **at** 9am") -- the
    same "glue" concept :func:`~chronologia.extract.timespan._compose` uses
    to decide date+clock adjacency (composed later, once the date+clock
    resolutions are merged).  This pass runs BEFORE that composition, so it
    needs the same signal early to recognise "before/after DATE at CLOCK" as
    one clock-anchored reference rather than a bare date.
    """
    sep_keys = {"and", "or", "to", "from", "between", "until", "since",
                "with"}
    return frozenset(s for _k, vals in spec.connectors.items()
                     if _k not in sep_keys for s in vals)


def _adjacent_match(tokens, resolved, ref_match: Match, spec: LangSpec,
                    construction: str) -> Optional[Pair]:
    """The lone ``construction`` match immediately following ``ref_match`` --
    only glue words ("at", "on") in the gap between them -- if exactly one
    such match exists.  ``None`` when there is none, or the adjacency is
    ambiguous."""
    glue = _offset_glue(spec)
    covered = set()
    for m, _r in resolved:
        if m is not ref_match:
            covered.update(range(*m.span))
    found = None
    for m, r in resolved:
        if m.construction != construction or m.span[0] < ref_match.span[1]:
            continue
        lo, hi = ref_match.span[1], m.span[0]
        if not all(i in covered or tokens[i].text in glue
                  for i in range(lo, hi)):
            continue
        if found is not None:
            return None
        found = (m, r)
    return found


def _try_offset(tokens, match: Match, res: Resolution, spec: LangSpec,
                dir_phrases, gap, resolved=(),
                resolve_ref=None, stops=frozenset()) -> Optional[Pair]:
    """Compose an offset onto the reference ``match``/``res`` when a
    directional marker (with a stranded pre-amble) sits just before it.

    ``resolve_ref``: the reader of a reference of several matches (see
    :func:`apply_anchored_offset`).
    ``stops``: the tokens behind a comma or the end of a sentence."""
    b = match.span[0]
    k = b
    while k - 1 >= 0 and tokens[k - 1].text in gap:      # skip article/of gap
        k -= 1
    range_starts = spec.connectors.get("from", ())
    range_ends = spec.connectors.get("to", ())
    for sign, words in dir_phrases:
        n = len(words)
        c0 = k - n
        if c0 < 0 or [t.text for t in tokens[c0:k]] != words:
            continue
        # "for two days. before christmas it snowed".  A quote, a bracket or a
        # dash may open the date itself: 'two days before "christmas"'
        if tokens[c0].break_before or any(i in stops
                                          for i in range(c0 + 1, b + 1)):
            continue
        pre = _parse_preamble(tokens, c0, spec, gap)
        if pre is None:
            continue
        if (pre["start"] > 0 and " ".join(words) in range_ends
                and tokens[pre["start"] - 1].text in range_starts):
            continue        # uk "з понеділка до середи": a range, no length
        sub_day = pre["kind"] == "unit" and pre["unit"] in _SUB_DAY_UNITS
        clock_pair = _adjacent_match(tokens, resolved, match, spec,
                                     "clock_time") if sub_day else None
        is_daypart = match.construction == "daypart_ref"
        part = (match, res) if is_daypart else _adjacent_match(
            tokens, resolved, match, spec, "daypart_ref") if sub_day else None
        # "an hour before monday, evening shows start at 8"
        if part is not None and any(
                tokens[i].break_before
                for i in range(match.span[1], part[0].span[0] + 1)):
            part = None
        if part is not None and (clock_pair or sign < 0 and not is_daypart):
            # "monday evening at 8" is 20:00, and "monday evening" begins at 18:00
            spans = [m.span for m, _r in filter(None, (part, clock_pair))]
            end = max(hi for _lo, hi in spans)
            read = resolve_ref(b, end)
            if read is not None and not any(read[1].isdisjoint(range(*span))
                                            for span in spans):
                value = _shift(read[0], pre["unit"], sign * pre["qty"])
                return (Match(match.construction, (pre["start"], end),
                              match.slots, match.calendar),
                        Resolution(DateSpan(value, value + timedelta(minutes=1)),
                                   tuple(range(pre["start"], end))))
        if is_daypart:
            continue
        if match.construction == "clock_time":
            # A bare clock reference ("half an hour before 9am") only takes
            # a sub-day offset: "3 weeks before 9am" names no calendar day
            # to shift, so it is left unhandled (falls through untouched).
            if not sub_day:
                continue
            s = res.value.start
            base = AstroDate(s.year, s.month, s.day, s.hour, s.minute,
                             s.second, s.microsecond)
            value = _shift(base, pre["unit"], sign * pre["qty"])
            span = DateSpan(value, value + timedelta(minutes=1))
            start = pre["start"]
            consumed = tuple(sorted(set(res.consumed) | set(range(start, b))))
            new_match = Match(match.construction, (start, match.span[1]),
                              match.slots, match.calendar)
            return new_match, Resolution(span, consumed)
        if clock_pair is not None:
            # The reference RESOLVES WITH a time-of-day (an adjacent, not-yet
            # -composed ``clock_time`` match): a sub-day offset must do exact
            # instant arithmetic against that clock reading, not the
            # whole-civil-day floor below -- "half an hour before March 3 at
            # 9am" is 08:30 the same day, not "March 2, still 9am".
            cm, cr = clock_pair
            s = res.value.start
            c = cr.value.start
            instant = AstroDate(s.year, s.month, s.day, c.hour, c.minute,
                                c.second, c.microsecond)
            if ends_named_day(spec, cm, cr):    # "monday at 24:00"
                instant += timedelta(days=1)
            value = _shift(instant, pre["unit"], sign * pre["qty"])
            span = DateSpan(value, value + timedelta(minutes=1))
            start = pre["start"]
            consumed = tuple(sorted(set(res.consumed) | set(cr.consumed)
                                    | set(range(start, cm.span[1]))))
            new_match = Match(match.construction, (start, cm.span[1]),
                              match.slots, match.calendar)
            return new_match, Resolution(span, consumed)
        if part is not None:
            # "an hour after tomorrow morning": the part of the day attaches
            # to the shifted day, so a sub-day offset stays on the
            # reference's own day instead of counting from its end
            s = res.value.start
            base = AstroDate(s.year, s.month, s.day)
        else:
            base = _offset_base(res.value, sign, pre.get("unit"))
        if pre["kind"] == "unit":
            value = _shift(base, pre["unit"], sign * pre["qty"])
            # the offset amount governs the SHIFT, never the result width:
            # "a week after X" / "2 weeks after X" is the single civil day
            # shifted from X, not a week-wide span.  The one exception is the
            # DEFINITE, uncounted "the week after/before X": that names the
            # calendar week itself (the same grain "the week of X" widens
            # to), so it widens to the locale week containing the shifted
            # day instead of collapsing to a single point.
            if pre["unit"] == "week" and pre.get("definite"):
                span = _week_span(value, spec.conventions.week_start)
            else:
                span = _astro_day_span(value)
        else:
            span = _astro_day_span(_roll_weekday(base, pre["weekday"], sign))
        start = pre["start"]
        consumed = tuple(sorted(set(res.consumed) | set(range(start, b))))
        new_match = Match(match.construction, (start, match.span[1]),
                          match.slots, match.calendar)
        return new_match, Resolution(span, consumed)
    return None


#: how far past a date's end a trailing directional postposition may sit: the
#: marker plus a short "[lead] N UNIT" pre-amble and a small gap. Bounds the
#: forward scan so untrusted input can't drive it quadratic (a real postfix
#: offset marker is ~1-4 tokens past the date; this is deliberately generous).
_POSTFIX_SCAN_WINDOW = 24


def _try_offset_postfix(tokens, match: Match, res: Resolution, spec: LangSpec,
                        dir_phrases, gap, resolved) -> Optional[Pair]:
    """Compose an offset onto ``match``/``res`` when the directional marker is
    a **postposition** trailing the reference date, as in Hungarian
    ("3 nappal <date> előtt") and Basque ("<date> baino 3 egun lehenago").

    The ``[NUM] UNIT`` pre-amble sits either *between* the date and the trailing
    marker ("<date> baino **3 egun** lehenago", Basque/Turkish word order) or,
    when nothing separates them, *before* the date ("**3 nappal** <date>
    előtt", Hungarian).  Both are read by the same backward pre-amble parser;
    only its starting point differs.
    """
    e = match.span[1]
    # a language that puts its range words last puts "before" last too
    postposed = {"post", "affix"} & set(spec.positions.values())
    # the trailing marker sits at or past the date's end -- immediately after
    # it (Hungarian "N UNIT <date> **előtt**") or past the pre-amble the date
    # is compared against (Basque "<date> baino N egun **lehenago**", Turkish
    # "<date> N gün **önce**").  Scan forward for the first marker phrase, but
    # only within a bounded window: a directional postposition governs the date
    # it trails, so it can only sit a few tokens past it (marker + a short
    # "[lead] N UNIT" pre-amble + gap).  Scanning to end-of-stream made this
    # O(tokens) per resolved match -> O(tokens^2) overall on untrusted input.
    for k in range(e, min(len(tokens), e + _POSTFIX_SCAN_WINDOW)):
        for sign, words in dir_phrases:
            n = len(words)
            if [t.text for t in tokens[k:k + n]] != words:
                continue
            end = k + n
            # pre-amble read backward from the marker: the between-words shape
            # ("<date> [lead] N UNIT <marker>") when the reading reaches back
            # exactly to the date's end; otherwise (nothing between) the
            # leading shape ("N UNIT <date> <marker>"), read backward from the
            # date's own start instead.
            # Only a unit count takes a postposed marker.  A weekday after
            # the date is an apposition ("i morgen onsdag, for ..."), where
            # the marker word is a conjunction.
            pre = _parse_preamble(tokens, k, spec, gap)
            if pre is not None and pre["start"] == e:
                lo = match.span[0]
                # a comma may part the date from its length ("christmas, two
                # days before"), a sentence end may not
                broken = tokens[k].break_before or (
                    tokens[e].break_before and tokens[e].sentence_break_before)
            else:
                pre = _parse_preamble(tokens, match.span[0], spec, gap)
                if pre is None:
                    continue
                lo = pre["start"]
                # nb "fyller nitti år den 13. juli, så møtes vi for ..."
                broken = (tokens[match.span[0]].break_before
                          or any(t.break_before for t in tokens[e:k + 1]))
            # nothing counts the hour of "happy hour friday from 5".  A bare
            # week can be a scope: cs "příští týden ve středu"
            if broken or pre["kind"] != "unit" or (
                    pre["unit"] in _SUB_DAY_UNITS and not pre["counted"]):
                continue
            # "friday two days before the wedding": the words behind the
            # marker are what it counts from.  A bare unit is an attribute of
            # the date: fa "چهارشنبهٔ هفتهٔ بعد", Wednesday of the week after
            if not postposed and (
                    # ru "до" is "before" and "to", and needs a word behind it
                    " ".join(words) in spec.connectors.get("to", ())
                    or ((pre["counted"] or pre["definite"])
                        and _names_reference(
                            tokens, end, " ".join(words), resolved,
                            pre["unit"], spec))):
                continue
            base = _offset_base(res.value, sign, pre["unit"])
            value = _shift(base, pre["unit"], sign * pre["qty"])
            # the offset governs the SHIFT, not the width: the single
            # shifted civil day, for every unit (see _try_offset).
            span = _astro_day_span(value)
            consumed = tuple(sorted(set(res.consumed) | set(range(lo, end))))
            new_match = Match(match.construction, (lo, end),
                              match.slots, match.calendar)
            return new_match, Resolution(span, consumed)
    return None


#: hard backstop against any pathological non-convergence of the fixpoint
#: iteration; deep real phrases need only ~depth passes, well under this.
_FIXPOINT_CAP = 32


#: how many tokens a postposed from-phrase's offset may span before its
#: direction word ("आज से **तीन दिन** बाद"): a quantity and a unit.
_FROM_POST_OFFSET_SPAN = 2


def _try_from_postposed(tokens, match: Match, res: Resolution, spec: LangSpec,
                        from_phrases, gap):
    """Compose ``REF <from> [NUM] UNIT <direction>`` for a locale whose
    ``from`` marker is postposed (Hindi "आज से तीन दिन बाद", three days
    from today).

    Returns the composed pair, ``False`` when the from-phrase opens an
    offset that the order cannot read (the reference must then give no
    reading), or ``None`` when the order does not apply.
    """
    e = match.span[1]
    for words in from_phrases:
        f = e + len(words)
        if [t.text for t in tokens[e:f]] != words:
            continue
        for k in range(f + 1, min(len(tokens), f + _FROM_POST_OFFSET_SPAN + 1)):
            sign = spec.directions.get(tokens[k].text)
            if sign is None:
                continue
            pre = _parse_preamble(tokens, k, spec, gap)
            if pre is None or pre["kind"] != "unit" or pre["start"] != f:
                return False
            base = _offset_base(res.value, sign, pre["unit"])
            span = _astro_day_span(_shift(base, pre["unit"],
                                          sign * pre["qty"]))
            lo = match.span[0]
            consumed = tuple(sorted(set(res.consumed)
                                    | set(range(lo, k + 1))))
            return (Match(match.construction, (lo, k + 1), match.slots,
                          match.calendar), Resolution(span, consumed))
    return None


def _one_offset_pass(tokens, resolved: List[Pair], spec: LangSpec,
                     dir_phrases, gap, from_phrases=(),
                     resolve_ref=None, stops=frozenset()) -> Tuple[List[Pair], int]:
    """A single composition pass over ``resolved``.

    Returns ``(out, grown)`` where ``grown`` is the number of tokens the
    composed matches gained this pass (0 when nothing composed) -- the
    progress signal the fixpoint loop iterates on.
    """
    composed = {}
    claimed = set()
    refused = set()
    grown = 0
    for match, res in resolved:
        is_date = match.construction in DATE_CONSTRUCTIONS
        # a bare clock ("half an hour before 9am") and a part of the day with
        # a clock ("an hour before tonight at 8") also take a sub-day offset,
        # but never the postfix form (out of scope: no locale under test
        # trails a directional postposition off a bare clock).
        if not is_date and match.construction not in ("clock_time",
                                                      "daypart_ref"):
            continue
        try:
            got = (_try_offset(tokens, match, res, spec, dir_phrases, gap,
                               resolved, resolve_ref, stops)
                   or (_try_offset_postfix(tokens, match, res, spec,
                                           dir_phrases, gap, resolved)
                      if is_date
                      else None))
            if got is None and is_date and from_phrases:
                got = _try_from_postposed(tokens, match, res, spec,
                                          from_phrases, gap)
        except OverflowError:       # a count past the reach of a timedelta
            got = False
        if got is False:
            refused.add(id(match))
            continue
        if got is not None:
            gained = set(range(*got[0].span)) - set(range(*match.span))
            if not gained:
                # composed but consumed no new token: not real progress -- a
                # composition that would re-consume the same span would loop
                # forever, so treat it as a no-op and leave the match be.
                continue
            composed[id(match)] = got
            claimed.update(gained)
            grown += len(gained)
    if not composed and not refused:
        return resolved, 0
    out: List[Pair] = []
    for match, res in resolved:
        if id(match) in refused:
            continue
        if id(match) in composed:
            out.append(composed[id(match)])
        elif not any(i in claimed for i in range(*match.span)):
            out.append((match, res))
    return out, grown


#: calendar-grain units -- advanced through :func:`_astro_add_months` -- keyed
#: to their month multiple (mirrors ``resolver._resolve_relative_offset``'s
#: elif chain and ``_shift``'s ``month_steps``).
_CALENDAR_UNIT_MONTHS = {"month": 1, "year": 12, "decade": 120,
                         "century": 1200, "millennium": 12000}

#: fixed-width units -- advanced through a plain ``timedelta`` -- keyed to
#: their length in seconds (mirrors ``nseries._DUR_UNIT_SECONDS``, plus
#: ``fortnight`` which that table also carries).
_FIXED_UNIT_SECONDS = {"second": 1, "minute": 60, "quarter_hour": 900,
                       "hour": 3600, "day": 86400, "week": 604800,
                       "fortnight": 1209600}

#: finest-to-coarsest ordering of every offset unit, used to pick the
#: composed span's granularity -- the same convention a BARE single-unit
#: offset already uses (an "in 2 days" is a day-wide span; the compound picks
#: whichever of its units is narrowest, exactly mirroring that rule).
_UNIT_RANK = {u: i for i, u in enumerate(
    ["second", "minute", "quarter_hour", "hour", "day", "week", "fortnight",
     "month", "year", "decade", "century", "millennium"])}


def _compound_unit_at(tokens, j, spec):
    """A ``[NUM|QUANT|article] UNIT`` chunk starting at ``j`` -> ``(unit,
    qty, end)`` or ``None`` when ``j`` does not open one."""
    n = len(tokens)
    qty = None
    k = j
    if k < n and tokens[k].ordinal:
        return None     # lt "dešimtą valandą" is at ten o'clock
    if k < n and tokens[k].is_number and tokens[k].value is not None:
        qty, k = float(tokens[k].value), k + 1
    elif k < n and tokens[k].text in spec.connectors.get("article", ()):
        qty, k = 1.0, k + 1
    elif k < n and tokens[k].text in spec.quantifiers:
        qty, k = spec.quantifiers[tokens[k].text], k + 1
    implied = qty is None
    if qty is None:
        qty, k = 1.0, k
    if k < n and tokens[k].text in spec.units:
        unit = spec.units[tokens[k].text]
        if unit in _CALENDAR_UNIT_MONTHS or unit in _FIXED_UNIT_SECONDS:
            # A BARE (no NUM/quantifier/article of its own) unit word that
            # ALSO doubles as the clock's "at" preposition ("saat" = both
            # "hour" and "at" in az/tr/fa) is never folded here as an
            # implied-one offset chunk: "saat" immediately after a resolved
            # day offset is the clock reading ("3 gün əvvəl saat 9" = "9
            # o'clock, 3 days ago"), not a genuine extra hour to subtract, and
            # even with no digit following it the word stays ambiguous, so it
            # is left unconsumed (stranded in the remainder) rather than
            # guessed as a phantom hour.  A genuine bare-hour-unit offset
            # ("bir saat əvvəl", "2 saat əvvəl") never reaches this function --
            # its NUM/quantifier sits in the PRIMARY relative_offset match, so
            # this guard cannot affect it.
            if implied and tokens[k].text in spec.connectors.get("at", ()):
                return None
            # BCS "godinu/mjesec/tjedan DANA" ("a year/month/week OF DAYS"):
            # a bare genitive-plural day word with no NUM/quantifier of its
            # own is the idiomatic filler that closes a year/month/week
            # count, not a genuine extra day -- a real "+1 day" offset uses
            # the nominative "dan", never this genitive-plural surface
            # (``marker_day_filler.voc``).  Folding it here duplicated the
            # count ("godinu dana" landed a year AND a day on).  A genuine
            # counted-days offset ("tri dana") never reaches this function:
            # its own NUM sits in the PRIMARY relative_offset match.
            if (implied and unit == "day"
                    and tokens[k].text in spec.connectors.get(
                        "day_filler", ())):
                return None
            return unit, qty, k + 1
    return None


def _compound_unit_before(tokens, end, spec):
    """The mirror of :func:`_compound_unit_at`: a ``[NUM|QUANT|article]
    UNIT`` chunk ENDING exactly at ``end`` (exclusive) -> ``(unit, qty,
    start)`` or ``None`` when no such chunk sits immediately before ``end``.

    Used to fold a LEADING compound chunk into a postposed-marker offset
    ("3 months and 2 days **ago**", where the direction marker closes the
    phrase instead of opening it, so the trailing-scan
    :func:`_compound_unit_at` never sees the leading "3 months and").
    """
    if end <= 0:
        return None
    k = end - 1
    if tokens[k].text not in spec.units:
        return None
    unit = spec.units[tokens[k].text]
    if unit not in _CALENDAR_UNIT_MONTHS and unit not in _FIXED_UNIT_SECONDS:
        return None
    if k - 1 >= 0:
        p = tokens[k - 1]
        if p.ordinal:
            return None
        if p.is_number and p.value is not None:
            return unit, float(p.value), k - 1
        if p.text in spec.connectors.get("article", ()):
            return unit, 1.0, k - 1
        if p.text in spec.quantifiers:
            return unit, spec.quantifiers[p.text], k - 1
    # BCS genitive-plural day filler, mirroring the guard in
    # :func:`_compound_unit_at` above -- a bare "dana" with no NUM/quantifier
    # of its own is the idiom's filler, not a genuine extra day.
    if unit == "day" and tokens[k].text in spec.connectors.get(
            "day_filler", ()):
        return None
    return unit, 1.0, k


def _scan_trailing_chunks(tokens, idx, spec):
    """Fold every trailing ``[and|,] NUM UNIT`` chunk starting at ``idx``.

    Returns ``(chunks, consumed, end)``: the folded ``(unit, qty)`` pairs (in
    textual order), the token indices they occupy, and the index just past
    the last one consumed (== ``idx`` when nothing folded).
    """
    and_words = frozenset(spec.connectors.get("and", ()))
    lead_words = (frozenset(spec.connectors.get("article", ()))
                 | frozenset(spec.quantifiers))
    n = len(tokens)
    chunks = []
    consumed = set()
    while idx < n:
        j = idx
        if tokens[j].text in and_words:
            j += 1
        elif not (tokens[j].is_number or tokens[j].text in lead_words
                 or tokens[j].text in spec.units):
            # no connector AND the next token doesn't open a bare
            # comma-joined chunk ("1 year, 2 months" -- the comma itself
            # is dropped by the tokenizer, so a fresh chunk starts here
            # with no connector token at all): stop, nothing more to fold.
            break
        got = _compound_unit_at(tokens, j, spec)
        if got is None:
            # A bare day-filler idiom word ("dana") consumes itself as the
            # phrase's closing filler -- the guard in
            # :func:`_compound_unit_at` already refused it as a chunk, but it
            # still belongs to the reading, not the remainder.
            if j < n and tokens[j].text in spec.connectors.get("day_filler", ()):
                consumed.add(j)
            break
        unit, qty, end = got
        chunks.append((unit, qty))
        consumed.update(range(idx, end))
        idx = end
    return chunks, consumed, idx


def _scan_leading_chunks(tokens, idx, spec):
    """The backward mirror of :func:`_scan_trailing_chunks`: fold every
    leading ``NUM UNIT [and|,]`` chunk ending exactly at ``idx``.

    Returns ``(chunks, consumed, start)``: the folded ``(unit, qty)`` pairs
    (in textual order), the token indices they occupy, and the index of the
    first one consumed (== ``idx`` when nothing folded).
    """
    and_words = frozenset(spec.connectors.get("and", ()))
    chunks = []
    consumed = set()
    while idx > 0:
        j = idx - 1
        used_connector = tokens[j].text in and_words
        chunk_end = j if used_connector else idx
        got = _compound_unit_before(tokens, chunk_end, spec)
        if got is None:
            break
        unit, qty, start = got
        chunks.insert(0, (unit, qty))
        consumed.update(range(start, idx))
        idx = start
    return chunks, consumed, idx


def apply_compound_offset(tokens, resolved: List[Pair], spec: LangSpec,
                          anchor: datetime) -> List[Pair]:
    """Fold a mixed-grain compound ("in 3 months and 2 days", "2 days and 3 months ago") into one point.

    Every chunk takes the sign of the direction marker. Calendar-grain chunks
    sum to one month count, applied first in AstroDate space (stdlib datetime
    overruns BC years); fixed-width chunks sum to one timedelta, applied
    second, so the result never depends on textual order and never re-clamps a
    month end. The point is as wide as the finest unit named. A postposed
    marker pulls leading chunks in through :func:`_scan_leading_chunks`.
    A ``rel_span`` ("the next 2 weeks and 3 days") extends its far end instead.
    A match with no chunk is returned unchanged.
    """
    out = []
    for m, r in resolved:
        if m.construction == "rel_span":
            pair = _fold_rel_span(tokens, m, r, spec)
            if pair is not None:
                out.append(pair)
            continue
        if m.construction != "relative_offset":
            out.append((m, r))
            continue
        marker_tok = m.slots.get("MARKER")
        if marker_tok is None or marker_tok.text not in spec.directions:
            out.append((m, r))
            continue
        sign = spec.directions[marker_tok.text]
        usg_tok = m.slots.get("USG")
        if usg_tok is not None:
            unit0 = spec.singular_units.get(usg_tok.text)
        else:
            unit_tok = m.slots.get("UNIT")
            unit0 = spec.units.get(unit_tok.text) if unit_tok is not None else None
        if unit0 is None or (unit0 not in _CALENDAR_UNIT_MONTHS
                             and unit0 not in _FIXED_UNIT_SECONDS):
            out.append((m, r))
            continue
        num_tok = m.slots.get("NUM")
        quant_tok = m.slots.get("QUANT")
        if num_tok is not None and quant_tok is not None:
            qty0 = float(num_tok.value) * spec.quantifiers[quant_tok.text]
        elif num_tok is not None:
            qty0 = float(num_tok.value)
        elif quant_tok is not None:
            qty0 = spec.quantifiers[quant_tok.text]
        else:
            qty0 = 1.0
        chunks = [(unit0, qty0)]
        consumed = set(range(*m.span))
        trail_chunks, trail_consumed, _ = _scan_trailing_chunks(
            tokens, m.span[1], spec)
        chunks.extend(trail_chunks)
        consumed.update(trail_consumed)
        # a POSTPOSED marker (the match's own last token) closes the phrase,
        # so a leading chunk sits before the match, not after it -- only
        # scanned in that shape; a preposed marker ("in 3 months") already
        # has nothing meaningful before it to fold.
        if marker_tok.index == m.span[1] - 1:
            lead_chunks, lead_consumed, _ = _scan_leading_chunks(
                tokens, m.span[0], spec)
            chunks = lead_chunks + chunks
            consumed.update(lead_consumed)
        if len(chunks) < 2:
            # Only a filler word (no genuine second chunk) trailed the match
            # -- keep the original span but widen ``consumed`` so the filler
            # is folded into the reading instead of stranded in the
            # remainder.
            extra = consumed - set(range(*m.span))
            if extra:
                r = Resolution(r.value, tuple(sorted(set(r.consumed) | extra)),
                               r.week_widened)
            out.append((m, r))
            continue
        cur = _add_chunks(AstroDate.from_datetime(anchor), chunks, sign)
        if cur is None:
            continue
        finest = min((u for u, _ in chunks), key=lambda u: _UNIT_RANK[u])
        end_pt = _shift(cur, finest, 1)
        new_res = Resolution(DateSpan(cur, end_pt), tuple(sorted(consumed)),
                             r.week_widened)
        out.append((m, new_res))
    return out


def _add_chunks(start: AstroDate, chunks, sign: int) -> Optional[AstroDate]:
    """``start`` moved by every ``(unit, qty)`` chunk, calendar units first,
    or ``None`` when the fixed-width sum is past the reach of a timedelta."""
    months = sum(sign * qty * _CALENDAR_UNIT_MONTHS[u]
                 for u, qty in chunks if u in _CALENDAR_UNIT_MONTHS)
    seconds = sum(sign * qty * _FIXED_UNIT_SECONDS[u]
                  for u, qty in chunks if u in _FIXED_UNIT_SECONDS)
    try:
        width = timedelta(seconds=seconds)
    except OverflowError:
        return None
    return _astro_add_months(start, int(round(months))) + width


def _fold_rel_span(tokens, m: Match, r: Resolution,
                   spec: LangSpec) -> Optional[Pair]:
    """Extend a resolved ``rel_span`` ("the next/last N units") by any
    trailing ``[and|,] NUM UNIT`` chunk ("the next 2 weeks **and 3 days**"),
    otherwise stranded in the remainder.

    ``rel_span`` already resolves to a rolling ``[today, far)`` (``next``) or
    ``[far, today)`` (``last``) span; a trailing chunk pushes ``far`` further
    in the SAME direction as the ``next``/``last`` marker -- calendar-grain
    chunks first (in :class:`AstroDate` space), fixed-width chunks second,
    mirroring the point-offset compound's own two-pass convention.  ``None``
    when that end is out of reach (:func:`_add_chunks`).
    """
    rel_tok = m.slots.get("REL_MARKER")
    rel = spec.rel_markers.get(rel_tok.text) if rel_tok is not None else None
    if not rel:
        return m, r
    chunks, chunk_consumed, _ = _scan_trailing_chunks(tokens, m.span[1], spec)
    if not chunks:
        return m, r
    sign = 1 if rel > 0 else -1
    lo, hi = r.value.start, r.value.end
    far = _add_chunks(hi if rel > 0 else lo, chunks, sign)
    if far is None:
        return None
    new_span = DateSpan(lo, far) if rel > 0 else DateSpan(far, hi)
    consumed = set(r.consumed) | chunk_consumed
    return m, Resolution(new_span, tuple(sorted(consumed)), r.week_widened)


_COMMAS = frozenset(",\u060c\u3001\uff0c")


def _comma_before(tokens, i: int, text: str) -> bool:
    lo, hi = tokens[i - 1].char_end, tokens[i].char_start
    return None not in (lo, hi) and not _COMMAS.isdisjoint(text[lo:hi])


def _names_reference(tokens, at: int, marker: str, resolved, unit: str,
                     spec: LangSpec) -> bool:
    """Whether the words from ``at``, behind ``marker``, name what a length in
    front of them counts from: another date, or a noun with its article ("friday
    two days before | the wedding", "| the weekend").  A clock does for hours and
    minutes only, a part of the day does not, and no other word does: "two days
    before | please", "| in the evening", fr "| le soir".  Es "antes" needs its
    "de" before a noun: "dos días antes | los regalos" names none.
    """
    words = spec.connectors
    articles = words.get("article", frozenset()) | words.get("indef", frozenset())
    # it "di" is in the list of the articles, and is none
    determiners = articles.union(
        words.get("possessive", ()), words.get("this", ())
        ).difference(words.get("of_bare", ()))
    of = words.get("of", frozenset())
    noun = at
    while (noun < len(tokens) and not tokens[noun].break_before
           and tokens[noun].text in determiners | of):
        noun += 1
    if noun == len(tokens) or tokens[noun].break_before:
        return False
    if unit in _SUB_DAY_UNITS | {"quarter_hour"} and tokens[noun].is_number:
        return True     # "friday ten minutes before nine"
    behind = [(match, res.value.end - res.value.start)
              for match, res in resolved
              if match.span[0] <= noun and at < match.span[1]]
    if any(match.construction in DATE_CONSTRUCTIONS
           or (unit in _SUB_DAY_UNITS and match.construction == "clock_time")
           for match, _ in behind):
        return True
    if (tokens[noun].text in spec.dayparts
            or any(isinstance(width, timedelta) and width < timedelta(days=1)
                   for _, width in behind)
            or (marker in words.get("needs_of", ())
                and tokens[at].text not in of)):
        return False
    return any(t.text in determiners
               # an article can melt into "of": pt "antes da reunião"
               or (t.text in of.difference(words.get("of_bare", ()))
                   and t.text.endswith(tuple(articles)))
               for t in tokens[at:noun])


def apply_anchored_offset(tokens, resolved: List[Pair],
                          spec: LangSpec, text: str, resolve_ref) -> List[Pair]:
    """Rewrite every date reference that carries a stranded offset pre-amble, repeating to a fixpoint.

    ``resolve_ref(start, end)`` reads these tokens as one date and gives its first
    instant and the tokens it takes, or ``None``.

    One pass composes one outer layer ("the day after the day after
    tomorrow" needs two). A stray sub-match over a pre-amble is dropped so
    the composed reference wins.
    """
    after = spec.connectors.get("after", frozenset())
    before = spec.connectors.get("before", frozenset())
    # ``marker_offset_after.voc`` supplies per-locale "after"-synonyms that
    # apply ONLY to this offset-WITH-explicit-anchor shape ("2 weeks from
    # june 1st" == "2 weeks after june 1st").  It is a deliberate opt-in
    # vocab, NOT the locale's generic "from" connector: in many locales the
    # same surface marks "the week OF <date>" (uk "тиждень від 4 липня"),
    # and reading it as an offset there shifts the span a whole unit.  A
    # locale without the file keeps its generic "from" untouched by this
    # pass; the recurrence "from X to Y" grammar (nseries.py) and the
    # date_range construction are never affected either way -- they match
    # their own token patterns and never reach this pass.
    from_as_after = spec.connectors.get("offset_after", frozenset())
    from_phrases = (_phrases(spec.connectors.get("from", ()))
                    if spec.positions.get("from") == "post" else [])
    if not after and not before and not from_as_after and not from_phrases:
        return resolved
    gap = _gap_words(spec)
    dir_phrases = ([(1, w) for w in _phrases(after | from_as_after)]
                   + [(-1, w) for w in _phrases(before)])
    stops = {i for i, t in enumerate(tokens) if t.break_before and (
        t.sentence_break_before or _comma_before(tokens, i, text))}
    # iterate to a fixpoint: a pass that grows nothing (grown == 0) is the
    # signal to stop; the strictly-monotonic token growth guarantees
    # termination, with _FIXPOINT_CAP as a hard backstop.
    for _ in range(_FIXPOINT_CAP):
        resolved, grown = _one_offset_pass(tokens, resolved, spec,
                                           dir_phrases, gap, from_phrases,
                                           resolve_ref, stops)
        if grown == 0:
            break
    return resolved


# -- feature 2: ordinal counting from the anchor --------------------------

def _weekday_of(text: str, spec: LangSpec) -> Optional[int]:
    """A weekday index for ``text``, tolerating a trailing plural suffix
    ("fridays" -> friday)."""
    if text in spec.weekdays:
        return spec.weekdays[text]
    for suf in spec.connectors.get("plural", ()):
        if suf and text.endswith(suf) and text[:-len(suf)] in spec.weekdays:
            return spec.weekdays[text[:-len(suf)]]
    return None


def _nth_weekday(anchor: datetime, target: int, n: int, sign: int) -> datetime:
    """The ``n``-th occurrence of ``target`` weekday strictly after
    (``sign>0``) or before (``sign<0``) ``anchor``."""
    base = _midnight(anchor)
    if sign > 0:
        ahead = (target - anchor.weekday()) % 7 or 7
        return base + timedelta(days=ahead + 7 * (n - 1))
    back = (anchor.weekday() - target) % 7 or 7
    return base - timedelta(days=back + 7 * (n - 1))


def _counted(construction: str, start: int, end: int,
             span_of: Callable[[], DateSpan]
             ) -> Tuple[Match, Optional[Resolution]]:
    """The pair of a count over the tokens ``[start, end)``.  The resolution is
    ``None`` when the count passes the last or first day of a datetime."""
    match = Match(construction, (start, end), {})
    try:
        span = span_of()
    except OverflowError:
        return match, None
    return match, Resolution(span, tuple(range(start, end)))


def _match_at(tokens, i: int, surfaces) -> int:
    """Number of tokens a (possibly multi-word) surface consumes at ``i``,
    longest first; 0 if none matches ("a partir de", "il y a")."""
    best = 0
    for words in _phrases(surfaces):
        n = len(words)
        if i + n <= len(tokens) \
                and [t.text for t in tokens[i:i + n]] == words:
            best = max(best, n)
    return best


def _count_weekday(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"3 fridays from now" / "2 mondays ago" -> the N-th weekday from now.

    The trailing marker is either a past marker ("ago") or a future
    "<from> <now>" pair; both are matched as phrases, so multi-word
    connectors ("a partir de agora", "à partir de maintenant") work.
    """
    from_words = spec.connectors.get("from", frozenset())
    present = spec.connectors.get("present", frozenset())
    ago = (frozenset(spec.connectors.get("ago", ()))
           | frozenset(s for s, v in spec.directions.items() if v < 0))
    ambiguous = spec.connectors.get("weekday_counted_ambiguous", frozenset())
    for i, t in enumerate(tokens):
        if not (t.is_number and t.value and t.value >= 1):
            continue
        w = i + 1
        if w >= len(tokens):
            continue
        wd = _weekday_of(tokens[w].text, spec)
        if wd is None:
            continue
        # A count immediately before the weekday cannot be counting weekdays
        # when the surface also names a duration: Romanian "luni" is Monday
        # and "months" ("acum 2 luni" is 2 MONTHS ago), and the locales that
        # declare a surface count-ambiguous (Georgian "კვირა", Serbian
        # "nedelja" -- both Sunday and the week) refuse the counted reading
        # outright.  This holds whichever side the relative marker sits on,
        # so it gates every branch below rather than the leading one alone.
        if tokens[w].text in spec.units or tokens[w].text in ambiguous:
            continue
        p = w + 1
        ago_n = _match_at(tokens, p, ago)
        if ago_n:
            sign, start, end = -1, i, p + ago_n
        elif i > 0 and tokens[i - 1].text in ago:
            # a LEADING past marker before the count: Romance puts the past
            # particle first ("hace 2 lunes" == 2 mondays ago, "il y a 2
            # lundis"), where the trailing scan never sees it.  Consume it too.
            sign, start, end = -1, i - 1, p
        else:
            from_n = _match_at(tokens, p, from_words)
            pres_n = _match_at(tokens, p + from_n, present) if from_n else 0
            if pres_n:
                sign, start, end = 1, i, p + from_n + pres_n
            else:
                # A locale may also spell the same forward marker as one
                # multiword direction surface ("from now"), which the glue
                # hands over as a single token: the from/present pair above
                # never sees its halves.  Accept it only when it is itself
                # multiword, so a bare preposed "in" cannot close the count.
                fut = frozenset(w for w, v in spec.directions.items()
                                if v > 0 and " " in w)
                if p >= len(tokens) or tokens[p].text not in fut:
                    continue
                sign, start, end = 1, i, p + 1
        # "june 3, fridays from now on"
        if any(t.break_before for t in tokens[start + 1:end]):
            continue
        return _counted("weekday_count", start, end, lambda: _day_span(
            _nth_weekday(anchor, wd, int(t.value), sign)))
    return None


def _weekend_span(anchor, spec: LangSpec, rel: int) -> DateSpan:
    """The two-day weekend ``rel`` weeks from the anchor's own weekend."""
    base = _midnight(anchor)
    start_idx = _WEEK_START.get(spec.conventions.week_start, 0)
    week_start = base - timedelta(days=(anchor.weekday() - start_idx) % 7)
    wknd = spec.conventions.weekend_start
    first = (week_start + timedelta(days=(wknd - start_idx) % 7)
             + timedelta(weeks=rel))
    s = AstroDate.from_datetime(first)
    return DateSpan(s, s + timedelta(days=2))


def marker_names_a_reference(tokens, k: int, spec: LangSpec) -> bool:
    """True when the relative marker at ``k`` modifies the word after it.

    In "the day after next summer" the marker "next" belongs to "next
    summer", the reference the offset counts from.  The word is a season,
    a weekday or a holiday, matched by its whole surface.  It is then not
    the "after next" idiom, which ends the phrase ("the day after next").
    """
    following = " ".join(t.text for t in tokens[k + 1:]).split()
    return any(following[:len(words)] == words
               for surfaces in (spec.seasons, spec.weekdays, spec.holidays)
               for words in map(str.split, surfaces)
               if words)


def _weekend_after_next(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"the weekend after next": skip one weekend, take the following one."""
    after = spec.connectors.get("after", frozenset())
    if not after or not spec.weekend_words:
        return None
    nextw = frozenset(s for s, v in spec.rel_markers.items() if v > 0)
    gap = _gap_words(spec)
    n = len(tokens)
    for i, t in enumerate(tokens):
        if t.text not in spec.weekend_words or i + 1 >= n \
                or tokens[i + 1].text not in after:
            continue
        # "weekend after next" -- an article/of gap may sit between the
        # directional marker and the "next" it counts past ("nach *dem*
        # nächsten", "après *le* prochain", "depois *do* próximo")
        k = i + 2
        while k < n and tokens[k].text in gap:
            k += 1
        if k < n and tokens[k].text in nextw:
            start = i - 1 if i - 1 >= 0 and tokens[i - 1].text in gap else i
            match = Match("weekend_after_next", (start, k + 1), {})
            return match, Resolution(_weekend_span(anchor, spec, 2),
                                     tuple(range(start, k + 1)))
    return None


def _weekday_after_next(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"the <weekday> after next": the occurrence of the weekday one week past
    its next one -- next <weekday> + 7 days.

    The same skip-one "after next" family as "the day/weekend after next"
    (#303/#307), extended to the WEEKDAY unit.  The bare matcher reads the
    weekday as its own ``weekday_ref`` (next occurrence) and strands "the
    after next" -- a silent-wrong that pointed "the Saturday after next" at
    *next* Saturday instead of the one after.  Composed here beside the
    weekend skip-one so both share the anchor-relative machinery.
    """
    after = spec.connectors.get("after", frozenset())
    if not after:
        return None
    nextw = frozenset(s for s, v in spec.rel_markers.items() if v > 0)
    gap = _gap_words(spec)
    n = len(tokens)
    for i, t in enumerate(tokens):
        wd = _weekday_of(t.text, spec)
        if wd is None or i + 1 >= n:
            continue
        an = _match_at(tokens, i + 1, after)          # "after" (possibly multiword)
        if not an:
            continue
        k = i + 1 + an
        while k < n and tokens[k].text in gap:        # article/of gap before "next"
            k += 1
        # "the friday after next, monday is off"
        ends = k + 1 < n and tokens[k + 1].break_before
        if k < n and tokens[k].text in nextw and (
                ends or not marker_names_a_reference(tokens, k, spec)):
            start = i - 1 if i - 1 >= 0 and tokens[i - 1].text in gap else i
            value = _nth_weekday(anchor, wd, 1, 1) + timedelta(days=7)
            match = Match("weekday_after_next", (start, k + 1), {})
            return match, Resolution(_day_span(value),
                                     tuple(range(start, k + 1)))
    return None


def _weekend_before_last(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"the weekend before last": the mirror of ``_weekend_after_next`` -- two
    weekends into the PAST, the weekend before *last* weekend (rel == -2).

    The bare matcher reads only "the weekend" (its own ``weekend_ref``, rel 0
    == this/upcoming weekend) and strands "before last" -- a silent-wrong that
    pointed the phrase at the future.  Composed here beside the forward
    skip-one so the two directions share one anchor-relative weekend engine.
    """
    before = spec.connectors.get("before", frozenset())
    if not before or not spec.weekend_words:
        return None
    lastw = frozenset(s for s, v in spec.rel_markers.items() if v < 0)
    gap = _gap_words(spec)
    n = len(tokens)
    for i, t in enumerate(tokens):
        if t.text not in spec.weekend_words or i + 1 >= n \
                or tokens[i + 1].text not in before:
            continue
        k = i + 2
        while k < n and tokens[k].text in gap:      # article/of gap before "last"
            k += 1
        if k < n and tokens[k].text in lastw:
            start = i - 1 if i - 1 >= 0 and tokens[i - 1].text in gap else i
            match = Match("weekend_before_last", (start, k + 1), {})
            return match, Resolution(_weekend_span(anchor, spec, -2),
                                     tuple(range(start, k + 1)))
    return None


def _weekend_ago(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"<N> weekends ago" / "a weekend ago": the weekend N whole weekends before
    the anchor's own weekend (rel == -N).  "one/a weekend ago" == last weekend
    (rel -1); "two weekends ago" the weekend before that (rel -2).

    Mirrors ``_count_weekday`` ("2 mondays ago") for the weekend unit, which
    the bare matcher otherwise read as an upcoming ``weekend_ref`` with the
    count word stranded.
    """
    if not spec.weekend_words:
        return None
    ago = (frozenset(spec.connectors.get("ago", ()))
           | frozenset(s for s, v in spec.directions.items() if v < 0))
    if not ago:
        return None
    indef = frozenset(spec.connectors.get("indef", ()))
    n = len(tokens)
    for i, t in enumerate(tokens):
        if t.text not in spec.weekend_words:
            continue
        a = _match_at(tokens, i + 1, ago)
        if not a:
            continue
        end = i + 1 + a
        # the count preceding the weekend word: a digit ("two"), a quantifier
        # ("a"/"couple"), or an indefinite article ("a weekend ago" == one).
        start, qty = i, 1
        j = i - 1
        if j >= 0 and tokens[j].is_number and tokens[j].value is not None:
            qty, start = int(tokens[j].value), j
        elif j >= 0 and tokens[j].text in spec.quantifiers:
            qty, start = int(spec.quantifiers[tokens[j].text]), j
        elif j >= 0 and tokens[j].text in indef:
            start = j
        if qty < 1:
            continue
        return _counted("weekend_ago", start, end,
                        lambda: _weekend_span(anchor, spec, -qty))
    return None


def _is_ordinal_surface(tok) -> bool:
    """Whether a folded number token was written as an **ordinal**.

    Digits plus a non-digit tail in ``raw`` ("1st", "1º"); "2" and "1.5" are not.
    """
    return tok.is_number and bool(
        re.fullmatch(r"\d+\D+", tok.raw.strip().lower()))


def _is_day_of_month(tokens, at: int, counted: bool, spec: LangSpec) -> bool:
    """Whether the bare number ``at`` behind "after" is a day of the month and
    no hour or count: any number when the weekday is counted ("the first friday
    after 15"), an ordinal ("after the 5th", pl "po piętnastym") that does not
    end as the hour does (pl "po piątej", after five), a number before a word
    for the day (ru "15 числа"), or a number with an article that is not of the
    hours (fr "après le 15", he "אחרי החמישה עשר", but es "después de las 5")."""
    tok = tokens[at]
    follow = tokens[at + 1] if at + 1 < len(tokens) else None
    said = (tok.mention.text if tok.mention else tok.spelled).lower()
    if tok.ordinal or tok.day_ordinal:
        return counted or not said.endswith(tuple(spec.hour_ordinal_endings))
    if (counted or _is_ordinal_surface(tok)
            # ru "после 15-го"
            or (tok.trailing_hyphen and follow is not None
                and not follow.is_number)
            or said.startswith(tuple(spec.day_number_articles))):
        return True
    article, after = tokens[at - 1].text, follow and follow.text
    if (_match_at(tokens, at + 1, spec.day_number_tails)
            or after in spec.connectors.get("day_label", ())):
        return True
    return (article in _gap_words(spec)
            and article not in spec.connectors.get("at", ())
            and article not in spec.hour_articles | spec.hour_leads
            and after not in spec.connectors.get("oclock", ())
            and after not in spec.units and after not in spec.meridiems)


def _nth_weekday_after_daymonth(tokens, spec: LangSpec, anchor) -> Optional[Pair]:
    """"the <ordinal> <weekday> after the <day-of-month>": the N-th weekday dated after the day of the anchor's own month.

    The ordinal defaults to the first. No reference match exists to roll from,
    so the weekday stepping reuses :func:`_nth_weekday`.
    """
    after = spec.connectors.get("after", frozenset())
    if not after:
        return None
    gap = _gap_words(spec)
    n = len(tokens)
    for i, t in enumerate(tokens):
        wd = _weekday_of(t.text, spec)
        if wd is None:
            continue
        k = i + 1
        an = _match_at(tokens, k, after)          # "after" (possibly multiword)
        if not an:
            continue
        k += an
        while k < n and tokens[k].text in gap:    # skip article/of gap
            k += 1
        if k >= n:
            continue
        dtok = tokens[k]                          # the day-of-month digit
        if not (dtok.is_number and dtok.value is not None):
            continue
        day = int(dtok.value)
        if not 1 <= day <= 31:
            continue
        # only a BARE day-of-month anchors here.  A day followed by a month
        # ("monday after 1 april") is a full calendar date the offset pass
        # already rolls the weekday onto -- leave it to that pass rather than
        # re-reading the day as *this* month's.  A day followed by a WEEKDAY is
        # not a day-of-month at all but an ordinal count on that weekday ("the
        # 2nd MONDAY"): reading its "2" as June 2 fabricated a wrong date, so
        # bail here too and let the ordinal-weekday reading (or None) stand.
        m = k + 1
        while m < n and tokens[m].text in gap:
            m += 1
        if m < n and (tokens[m].text in spec.months
                      or tokens[m].text in spec.weekdays):
            continue
        # an optional ordinal ("first"/"second" -> 1/2, folded to a digit)
        # leads the weekday; absent, the first occurrence is meant.
        start, count = i, 1
        j = i - 1
        if j >= 0 and tokens[j].is_number and tokens[j].value is not None:
            val = int(tokens[j].value)
            if val >= 1:
                count, start = val, j
        # "june 5 friday after 8" counts no Fridays
        counted = start < i and not (
            j > 0 and not tokens[j].break_before
            and tokens[j - 1].text in spec.months)
        if not _is_day_of_month(tokens, k, counted, spec):
            continue
        if start - 1 >= 0 and tokens[start - 1].text in gap:  # leading article
            start -= 1
        try:
            base = datetime(anchor.year, anchor.month, day)
        except ValueError:                        # no such day this month
            continue
        return _counted("nth_weekday_after", start, k + 1, lambda: _day_span(
            _nth_weekday(base, wd, count, 1)))
    return None


def _count_from_anchor(
        tokens, spec: LangSpec, anchor
) -> Optional[Tuple[Match, Optional[Resolution]]]:
    return (_count_weekday(tokens, spec, anchor)
            or _weekday_after_next(tokens, spec, anchor)
            or _weekend_after_next(tokens, spec, anchor)
            or _weekend_before_last(tokens, spec, anchor)
            or _weekend_ago(tokens, spec, anchor))


def apply_ordinal_count(
        tokens, spec: LangSpec, anchor
) -> Optional[Tuple[Match, Optional[Resolution]]]:
    """The anchor-relative counting constructions (weekday count, weekend
    after next, Nth weekday after a day-of-month); the first that fires wins.
    A count out of reach still claims its words (:func:`_counted`)."""
    return (_count_from_anchor(tokens, spec, anchor)
            or _nth_weekday_after_daymonth(tokens, spec, anchor))


def _is_whole_idiom(tokens, match: Match, spec: LangSpec) -> bool:
    """Whether "next" or "last" closes the idiom ``match``, "the weekend after
    next".  In "the friday after next week" and "the weekend before last june"
    it belongs to the word behind it, and that word is a mention.  A day with a
    number is a date of its own: pt "na segunda depois da próxima dia 30"."""
    lo, hi = match.span
    if any(t.break_before for t in tokens[lo + 1:hi]):
        return False
    if hi == len(tokens) or tokens[hi].break_before:
        return True
    word = tokens[hi].text
    if spec.units.get(word) == "day" and hi + 1 < len(tokens) \
            and tokens[hi + 1].is_number:
        return True
    return not (word in spec.units or word in spec.singular_units
                or word in spec.months or word in spec.weekend_words
                or word in spec.connectors.get("quarter_word", ())
                or marker_names_a_reference(tokens, hi - 1, spec))


def ordinal_counts(tokens, spec: LangSpec, anchor) -> List[Pair]:
    """Each count from the anchor in ``tokens``, in no order: "3 fridays from
    now".  "Friday after 5" is none, because the 5 can be an hour."""
    out, at = [], 0
    while True:
        rest = tokens[at:]
        count = _count_from_anchor(rest, spec, anchor)
        if count is None:
            return out
        lo, hi = count[0].span
        # a count of another kind can stand in front of the first one found
        for m, r in ordinal_counts(rest[:lo], spec, anchor) + [count]:
            if r is not None:
                r = Resolution(r.value, tuple(i + at for i in r.consumed))
            moved = Match(m.construction, (m.span[0] + at, m.span[1] + at), {})
            if (not m.construction.endswith(("_after_next", "_before_last"))
                    or _is_whole_idiom(tokens, moved, spec)):
                out.append((moved, r))
        at += hi
