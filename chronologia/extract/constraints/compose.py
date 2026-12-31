"""Read the facts of each match as one event with one time."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import List, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.choose import rank
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.groups import Event, part_belongs_to, split_events
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import (NO_SINGLE_DAY, OTHER_WEEKDAY,
                                                     Fact, Kind, Solution)
from chronologia.extract.constraints.words import without_short_stops, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token

#: the days whose night follows their evening; "tonight" is its own day
_NIGHT_AFTER = frozenset({"named_day", "weekday_ref", "daypart_ref"})

_ONE_DAY = timedelta(days=1)

Pairs = Sequence[Tuple[Match, Resolution]]


def compose(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
            anchor: datetime, text: str
            ) -> Tuple[Optional[Resolution], Set[int], Optional[Match]]:
    """The main event of a text, as ``(resolution, positions of the function words that
    it takes, representative match)``: see :func:`_main_event`.

    A main event whose facts contradict each other refuses the whole text: "15:00
    in the morning" (ruling 20).
    """
    facts = facts_of(resolved, spec, tokens, anchor, text)
    tokens = without_short_stops(tokens, facts, spec, text)
    events, _ = split_events(facts, tokens, spec, text)
    event = with_clock_parts(_main_event(events, anchor), tokens, spec)
    ranked = rank(solve(event, anchor), anchor, spec)
    if not ranked:
        return None, set(), None
    solution = _in_running_period(ranked[0][0], event, anchor, spec)
    # a weekday beside a date that it does not fit is a word of that date
    taken = [*solution.used, *(fact for fact, reason in solution.unused
                               if reason is OTHER_WEEKDAY)]
    consumed = {i for fact in taken for i in fact.resolution.consumed}
    representative = min(solution.used, key=lambda fact: fact.kind.value)
    return (Resolution(solution.span, tuple(sorted(consumed))),
            _joining_words(taken, tokens, spec) - consumed,
            representative.match)


def with_clock_parts(event: Sequence[Fact], tokens: Sequence[Token],
                     spec: LangSpec) -> List[Fact]:
    """The event, with each part of the day on the date that its words give (ruling 40):
    "at 2 friday night" is on Saturday, "friday at 2 at night" on Friday, and so is
    "2 at night on june 5", because a date has its own small hours."""
    days = {fact.match.construction for fact in event if fact.kind is Kind.DAY}
    dated = bool(days) and days.isdisjoint(_NIGHT_AFTER)
    return [replace(fact, part=fact.part.on_the_date())
            if fact.kind is Kind.PART and fact.match.construction == "daypart_ref"
            and (dated or _has(event, Kind.DAY) and _has(event, Kind.CLOCK)
                 and part_belongs_to(fact, event, tokens, spec) is Kind.CLOCK) else fact
            for fact in event]


def _has(event: Sequence[Fact], kind: Kind) -> bool:
    return any(fact.kind is kind for fact in event)


def _main_event(events: Sequence[Event], anchor: datetime) -> Event:
    """The first event, with three exceptions.  A count back from now belongs to the
    event that it precedes ("two hours before my meeting on friday at 9").  "In the
    evening" yields to an event with a clock, and "in july" to one with a day and a
    clock."""
    events = [event for event in events if not _counts_back(event, anchor)] or events
    first = events[0]
    timed = [event for event in events if _has(event, Kind.CLOCK)]
    if first in timed:
        return first
    if _has(first, Kind.PART):
        return next(iter(timed), first)
    days = [fact.days for fact in first]
    if all(span.end - span.start > _ONE_DAY for day in days for span in day.spans[:1]) \
            and all(day.weekday is None and day.day is None for day in days):
        return next((event for event in timed if _has(event, Kind.DAY)), first)
    return first


def _counts_back(event: Event, anchor: datetime) -> bool:
    fact, now = event[0], AstroDate.from_datetime(anchor.replace(tzinfo=None))
    span = fact.resolution.value
    return (len(event) == 1 and fact.match.construction == "relative_offset"
            and span.end - span.start < _ONE_DAY
            and span.start.replace(tzinfo=None) < now)


def _in_running_period(solution: Solution, event: Sequence[Fact], anchor: datetime,
                       spec: LangSpec) -> Solution:
    """"At 5 am this week" is the next 5 am, when that is in the week.  Another period
    names no day for the clock, and stays without it."""
    now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
    timed = [fact for fact in event if fact.kind is not Kind.DAY]
    if (all(reason is not NO_SINGLE_DAY for _, reason in solution.unused)
            or not solution.span.contains(now)):
        return solution
    ranked = rank(solve(timed, anchor), anchor, spec)
    if not ranked or not solution.span.contains(ranked[0][0].span.start):
        return solution
    return replace(ranked[0][0], used=tuple(event))


def _joining_words(facts: Sequence[Fact], tokens: Sequence[Token],
                   spec: LangSpec) -> Set[int]:
    """The function words between two facts of one reading, and the article in front
    of it: "the morning of friday".  A gap with another word keeps them all."""
    spans = sorted({fact.match.span for fact in facts})
    if len(spans) < 2:
        return set()
    glue, taken = words_of(spec).glue, set()
    for (_, end), (start, _) in zip(spans, spans[1:]):
        if all(token.text in glue for token in tokens[end:start]):
            taken.update(range(end, start))
    first = spans[0][0]
    if first and tokens[first - 1].text in spec.connectors.get("article", ()):
        taken.add(first - 1)
    return taken
