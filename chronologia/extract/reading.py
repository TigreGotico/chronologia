"""The readings of a text, which ``extract_timespan`` and ``extract_candidates``
select from.

:func:`read` tokenizes the text once.  A span reading comes first: a range
("from A to B", "between A and B"), an open range ("until X", "since X"), or a
bare "now" or "new year".  The point readings follow in scoring order: the
winner the single-span core composes and every other match the matcher found.
The winner is not always the first point, so a caller selects it by
``primary``.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime
from typing import FrozenSet, List, Optional, Tuple

from chronologia.astrodate import DateSpan
from chronologia.extract.confidence import score_candidates
from chronologia.extract.constraints.values import EventMatch
from chronologia.extract.matcher import week_idiom_state
from chronologia.extract.model import Match, Token
from chronologia.extract.pipeline import (consumed_extent, fold_tokens,
                                          join_extents, pretokens,
                                          render_remainder)
from chronologia.extract.timespan import (WHOLE_REFUSAL,
                                          _composed_reasons,
                                          _with_reasons,
                                          _compose_core,
                                          _extract_directional_range,
                                          _extract_open_range, _extract_range,
                                          _is_new_year_slice, _is_now_slice,
                                          _lone_spoken_hour, _new_year_span,
                                          _now_span, _resolve_scale_mode,
                                          _timespan_engine)
from chronologia.extract.vetoes import (_candidate_veto, _indefinite_daypart_phrase,
                                        _marks)


@dataclass(frozen=True)
class Reading:
    """One reading of a text.

    ``kind`` is ``"span"``, ``"point"`` or ``"bound"``.  ``claimed`` holds
    the ``index`` of each token of ``tokens`` the reading reads: a span reads
    the stream before the number fold and claims every token inside
    ``chars``, a point reads the folded stream, so a caller that compares a
    span with a point uses ``chars``.  ``primary`` marks the winner of each
    kind: the range and the composed point.  ``selected`` marks a point the
    matcher selected, against a runner-up.  ``confidence`` is set on the
    points of a full read only.  ``reasons`` holds the reasons of every
    reading the range or the composed point is built from.

    A range carries its bounds in ``left`` and ``right``; an open range has
    one of them.  A bound reads the stream before the number fold and claims
    exactly the tokens its endpoint reads.  Its ``span`` is the endpoint as
    its own slice reads it, before the range rolls it (see ``RangeBound``).
    """

    kind: str
    span: DateSpan
    remainder: str
    construction: str
    tokens: Tuple[Token, ...]
    claimed: FrozenSet[int]
    chars: Optional[Tuple[int, int]]
    primary: bool = False
    selected: bool = False
    match: Optional[Match] = None
    confidence: Optional[float] = None
    left: Optional[Reading] = None
    right: Optional[Reading] = None
    reasons: FrozenSet = frozenset()


def _daypart_across_days(tokens: Tuple[Token, ...], spec) -> bool:
    """A part of the day named by a range of days: fr "la nuit de samedi à
    dimanche", "le soir du 3 au 5 mai", "l'après-midi du lundi au vendredi".

    The night from one day into the next, or the evenings of several days,
    is no band of one day, and reading the part of the day alone gives the
    anchor's band with the days left over.  A locale lists the day-part words
    that head such a range in ``marker_daypart_across_days.voc``; a phrase
    with one of them, then a from or of word, a day, a to word and a day in
    the same sentence, has no reading.

    A day is a weekday, a day word or a day number.  After a weekday or a day
    word the right end must be one too: a number there is a clock or an
    address ("le soir de samedi à 9", "au 12 rue Victor Hugo").  After a whole
    date a bare number is a clock after an at word ("le soir du 28 novembre à
    9") and a day after another to word ("le soir du 28 novembre au 30").  A
    relative word may follow the left day ("la nuit de samedi prochain à
    dimanche").  A clock range ("la nuit de 22 h à 6 h") is not a range of
    days.
    """
    heads = sorted((h.split() for h in
                    spec.connectors.get("daypart_across_days", ())),
                   key=len, reverse=True)
    if not heads:
        return False
    leads = (set(spec.connectors.get("from", ()))
             | set(spec.connectors.get("of", ())))
    tos = set(spec.connectors.get("to", ()))
    ats = set(spec.connectors.get("at", ()))
    hour_words = (set(spec.connectors.get("oclock", ()))
                  | set(spec.connectors.get("hours", ()))
                  | {s for s, k in spec.units.items()
                     if k in ("hour", "minute", "second")})

    def number_end(i):
        """The index after the number run that starts at ``i``."""
        j = i + 1
        while j < len(tokens) and tokens[j].mention is not None \
                and tokens[j].mention is tokens[i].mention:
            j += 1
        return j

    def day_kind(i):
        if i >= len(tokens) or tokens[i].break_before:
            return None
        tok = tokens[i]
        if tok.text in spec.weekdays or tok.text in spec.named_days:
            return "word"
        if not (tok.is_number or tok.mention is not None) or ":" in tok.text:
            return None
        j = number_end(i)
        return ("num" if j >= len(tokens) or tokens[j].text not in hour_words
                else None)

    def in_endpoint(tok):
        # what may stand inside the left end before the to word: "du 28
        # novembre au", "de samedi 28 à", "de samedi prochain à"
        return (tok.text in spec.months or tok.text in spec.weekdays
                or tok.is_number or tok.mention is not None
                or tok.text in leads or tok.text in spec.rel_markers)

    words = [t.text for t in tokens]
    for i in range(len(tokens)):
        n = next((len(h) for h in heads if words[i:i + len(h)] == h), 0)
        if (not n or i + n + 1 >= len(tokens) or words[i + n] not in leads
                or tokens[i + n].break_before):
            continue
        left = day_kind(i + n + 1)
        if left is None:
            continue
        dated = False
        for j in range(i + n + 2, len(tokens)):
            if tokens[j].break_before:
                break
            if words[j] in tos:
                right = day_kind(j + 1)
                if right == "word":
                    return True
                if right == "num" and left == "num":
                    # after a whole date ("du 28 novembre") a bare number is
                    # a clock after an at word ("à 9"), and a day of the same
                    # month after a to word that is no at word ("au 30"), as
                    # the range reader lends it the month; a day may also
                    # name its month ("à 3 décembre")
                    end = number_end(j + 1)
                    if (not dated or words[j] not in ats
                            or (end < len(tokens)
                                and words[end] in spec.months)):
                        return True
                break
            if not in_endpoint(tokens[j]):
                break
            dated = dated or words[j] in spec.months
    return False


def _week_idiom_refuses(raw, engine, anchor, enable, jurisdiction, text,
                        scale_mode) -> bool:
    """Whether a week idiom ("lundi en huit") makes the whole utterance refuse,
    as :func:`_compose_core` decides it, so that a range reading of the rest of
    the words does not stand either."""
    spec = engine.spec
    tokens = fold_tokens(raw, spec, text)
    if not any(week_idiom_state(tokens, i, spec) for i in range(len(tokens))):
        return False
    resolved, _ = _compose_core(tokens, engine, anchor, enable, jurisdiction,
                                text, scale_mode, whole=True)
    return resolved is WHOLE_REFUSAL


def read(text: str, lang: str, anchor: datetime,
         jurisdiction: Optional[str] = None, enable: Tuple[str, ...] = (),
         scale: Optional[str] = None, first: bool = False,
         endpoint: bool = False) -> List[Reading]:
    """Every reading of ``text``; only the first one when ``first`` is set.
    ``endpoint`` marks the payload of a range or "until" word, which is the
    cue that keeps a homograph date word.

    ``anchor`` is a naive datetime.  ``first`` stops before the runner-up
    points are enumerated, which ``extract_timespan`` never needs.
    """
    token = _marks.set([])
    try:
        return _read(text, lang, anchor, jurisdiction, enable, scale, first,
                     endpoint)
    finally:
        _marks.reset(token)


def _span_reasons(got, marks) -> Tuple[FrozenSet, bool]:
    """The reasons of each reading in ``marks`` whose words all lie in a
    bound of the range ``got``, and whether a refused reading shares a word
    with a bound."""
    pieces = [p for b in got[3:] if b is not None for p in b.pieces]
    if not pieces and got[2] is not None:
        pieces = [got[2]]

    def inside(s, e):
        return any(lo <= s and e <= hi for lo, hi in pieces)

    def touches(s, e):
        return any(lo < e and s < hi for lo, hi in pieces)

    reasons = frozenset().union(*(r for ps, r, refused in marks if not refused
                                  and all(inside(*p) for p in ps)))
    hit = any(refused and any(touches(*p) for p in ps)
              for ps, r, refused in marks)
    return reasons, hit


def _read(text, lang, anchor, jurisdiction, enable, scale, first, endpoint):
    engine = _timespan_engine(lang)
    spec = engine.spec
    scale_mode = _resolve_scale_mode(lang, scale)
    raw = pretokens(text, spec)
    if _daypart_across_days(raw, spec):
        return []
    readings = []
    # a "since A until B" directional range comes first: its "since" would let
    # the closed range split on "until" and lose the past anchoring
    # a range that reads a word of a refused reading is no range: the next
    # reader takes the words, as if the refused endpoint were not a date
    for construction, find in (("date_range", _extract_directional_range),
                               ("date_range", _extract_range),
                               ("open_range", _extract_open_range)):
        got = find(text, raw, engine, anchor, scale_mode)
        if got is not None:
            reasons, hit = _span_reasons(got, _marks.get())
            if not hit:
                break
            got = None
    else:
        reasons = frozenset()
    # a bare "now" or "new year" is recognised as the whole utterance only
    if got is None and _is_now_slice(raw, spec):
        got = _now_span(anchor), "", consumed_extent(raw), None, None
        construction = "now"
    if got is None and _is_new_year_slice(raw, spec):
        got = _new_year_span(anchor), "", consumed_extent(raw), None, None
        construction = "new_year"
    if got is not None and _week_idiom_refuses(raw, engine, anchor, enable,
                                               jurisdiction, text, scale_mode):
        # fr "lundi en huit entre 10h et 11h": the idiom names no day, so the
        # clock range must not time the anchor's day either
        return []
    if got is not None:
        span, remainder, chars, left, right = got
        claimed = frozenset() if chars is None else frozenset(
            t.index for t in raw if t.char_start is not None
            and chars[0] <= t.char_start and t.char_end <= chars[1])
        readings.append(Reading("span", span, remainder, construction, raw,
                                claimed, chars, primary=True,
                                left=_bound(left, raw, construction),
                                right=_bound(right, raw, construction),
                                reasons=reasons))
        if first:
            return readings

    tokens = fold_tokens(raw, spec, text)
    # the composed point answers for the whole utterance only when no span
    # reading claims it; under a range it is one more reading of the words
    resolved, winner = _compose_core(tokens, engine, anchor, enable,
                                     jurisdiction, text, scale_mode,
                                     whole=not readings, endpoint=endpoint)
    if resolved is WHOLE_REFUSAL:
        return readings
    if winner is not None:
        tokens, resolved, winner = _without_indefinite_daypart(
            tokens, resolved, winner, engine, anchor, enable, jurisdiction,
            text, scale_mode, not readings, endpoint)
    rep = None
    if winner is not None:
        res, won, rep = winner
        # a clock standing alone reads its next twelve-hour hour
        res = _lone_spoken_hour(res, rep, anchor, spec, tokens,
                                [m for m, _ in resolved], text)
        won = frozenset(won)

    def point(res, match, claimed, **flags):
        remainder = render_remainder(text, [t for t in tokens
                                            if t.index not in claimed])
        return Reading("point", res.value, remainder, match.construction,
                       tokens, claimed, consumed_extent(tokens, claimed),
                       match=match, reasons=flags.pop("reasons", match.reasons),
                       **flags)

    if first:
        if rep is not None:
            readings.append(point(res, rep, won, primary=True, selected=True,
                                  reasons=_composed_reasons(resolved, won)))
        return readings

    # The winner is scored as one match over every token it claims, so its
    # confidence covers the whole composed reading and not one part of it.
    wide = None
    if rep is not None:
        composed = _composed_reasons(resolved, won)
        wide = replace(rep, span=(min(won), max(won) + 1))
        if all(m is not rep for m, _ in resolved):
            # the constraint core made the match: "the 24th at 23:00" has none for the day
            resolved = [(rep, res), *resolved]
        resolved = [(wide, res) if m is rep else (m, r) for m, r in resolved]
        if isinstance(rep, EventMatch):
            resolved += [(replace(rep, span=(min(r.consumed), max(r.consumed) + 1)), r)
                         for r in rep.others]
    chosen = {id(m): r for m, r in resolved}
    flagged = (_with_reasons(tokens, c.match, spec)
               for c in engine.matcher._candidates(tokens))
    runner_ups = [m for m in flagged
                  if spec.construction_flags.get(
                      m.construction, {}).get("group") in (None, *enable)
                  and not _candidate_veto(tokens, m, spec)]
    matches = [m for m, _ in resolved] + runner_ups

    def resolve(match):
        res = chosen.get(id(match))
        if res is None:
            res = engine.resolver.resolve(match, anchor, scale_mode,
                                           jurisdiction)
        # the winner has its hour: "at 12 at noon"
        if res is None or match is wide:
            return res
        return _lone_spoken_hour(res, match, anchor, spec, tokens, matches,
                                 text)

    for scored in score_candidates(matches, resolve, spec, tokens):
        if scored.match is wide:
            readings.append(point(scored.resolution, rep, won, primary=True,
                                  selected=True,
                                  confidence=scored.confidence,
                                  reasons=composed))
        else:
            readings.append(point(
                scored.resolution, scored.match,
                frozenset(scored.resolution.consumed),
                selected=id(scored.match) in chosen,
                confidence=scored.confidence))
    return readings


#: the constructions that name no day
_DAYLESS = frozenset({"clock_time", "daypart_ref"})


def _without_indefinite_daypart(tokens, resolved, winner, engine, anchor,
                                enable, jurisdiction, text, scale_mode, whole,
                                endpoint):
    """``(tokens, resolved, winner)`` with an indefinite daypart phrase
    ("eines Morgens") taken out of the stream, when the rest of the text
    holds a date of its own.

    The phrase names no date, and the veto drops a reading that touches it.
    A date that stands elsewhere in the text keeps its reading: the phrase
    tokens go blank and the stream is read again.  The second reading stands
    only when it names a day of its own.  A bare clock or day part, and a
    season or month with no year ("im Januar"), stay vetoed.
    """
    spec = engine.spec
    phrase = _indefinite_daypart_phrase(tokens, winner[1], text, spec)
    if phrase is None:
        return tokens, resolved, winner
    # a break inside the phrase ("einen. Morgen um 10") means the words
    # belong to two sentences, and blanking them would strand the clock
    inside = text[tokens[min(phrase)].char_start:tokens[max(phrase)].char_end]
    if any(c == "\n" or unicodedata.category(c)[0] in "PS" for c in inside):
        return tokens, resolved, winner
    blank = tuple(replace(t, text="", is_number=False, value=None)
                  if t.index in phrase else t for t in tokens)
    again, won = _compose_core(blank, engine, anchor, enable, jurisdiction,
                               text, scale_mode, whole=whole,
                               endpoint=endpoint)
    if won is None or again is WHOLE_REFUSAL:
        return tokens, resolved, winner
    # a clock or day part with no day of its own belongs to the indefinite
    # phrase ("eines Morgens um sieben"), and so does a month or season
    # with no day or year ("im Januar")
    slots = won[2].slots
    if won[2].construction in _DAYLESS or (
            ("MONTH" in slots or "SEASON" in slots)
            and "DAY" not in slots and "YEAR" not in slots):
        return tokens, resolved, winner
    return blank, again, won


def _bound(bound, raw, construction):
    """The reading of one range bound over the stream ``raw``, or ``None``.

    The bound claims each token that one of its words covers, also in part:
    an affix bound reads its host word without the suffix."""
    if bound is None:
        return None
    claimed = frozenset(t.index for t in raw if t.char_start is not None
                        and any(s < t.char_end and t.char_start < e
                                for s, e in bound.pieces))
    return Reading("bound", bound.span, bound.remainder, construction, raw,
                   claimed, join_extents(*bound.pieces))
