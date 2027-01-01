"""Read the facts of each match as one event with one time."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import List, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.choose import best
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.gaps import (Event, dates_a_noun, has,
                                                  names_period)
from chronologia.extract.constraints.groups import (main_event, part_belongs_to,
                                                     split_events)
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import (NO_SINGLE_DAY, OTHER_WEEKDAY,
                                                     EventMatch, Fact, Kind,
                                                     Solution)
from chronologia.extract.constraints.words import (Words, without_short_stops,
                                                    words_of)
from chronologia.extract.model import LangSpec, Match, Resolution, Token

#: the days whose night follows their evening; "tonight" is its own day
_NIGHT_AFTER = frozenset({"named_day", "weekday_ref", "daypart_ref"})

Pairs = Sequence[Tuple[Match, Resolution]]


def compose(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
            anchor: datetime, text: str
            ) -> Tuple[Optional[Resolution], Set[int], Optional[Match]]:
    """The :func:`main_event` of a text, as ``(resolution, positions of the function words
    that it takes, representative match)``.  One whose facts contradict each other refuses
    the whole text: "15:00 in the morning" (ruling 20).
    """
    facts = facts_of(resolved, spec, tokens, anchor, text)
    if not facts:
        return None, set(), None
    words, other = None, None
    if all(fact.match is facts[0].match for fact in facts):
        event = facts
    else:
        words = words_of(spec)
        tokens = without_short_stops(tokens, facts, spec, text)
        events, _ = split_events(facts, tokens, words, text)
        # "two hours before my meeting on friday at 9": the count belongs to the meeting
        events = [event for event in events if not _counts_back(event, anchor)] or events
        event = _with_later_period(main_event(events, tokens, words), events, tokens)
        event = with_clock_parts(event, tokens, words)
        other = _in_past_period(events, tokens, words, anchor, spec)
        if has(facts, Kind.PART) and not has(event, Kind.PART):
            # "wake me at 8 and we leave tonight": the other half would have been said
            event = [replace(fact, as_written=True) for fact in event]
    solution = best(solve(event, anchor), anchor, spec)
    if solution is None:
        return None, set(), None
    solution = _in_running_period(solution, event, anchor, spec)
    # a weekday beside a date that it does not fit is a word of that date
    taken = [*solution.used, *(fact for fact, reason in solution.unused
                               if reason is OTHER_WEEKDAY)]
    consumed = {i for fact in taken for i in fact.resolution.consumed}
    match = min(solution.used, key=lambda fact: fact.kind.value).match
    if other is not None:
        match = EventMatch(match.construction, match.span, match.slots, match.calendar,
                           match.doubt, match.reasons, (other,))
    return (Resolution(solution.span, tuple(sorted(consumed))),
            _joining_words(taken, tokens, words, spec) - consumed if words else set(),
            match)


def _in_past_period(events: Sequence[Event], tokens: Sequence[Token], words: Words,
                    anchor: datetime, spec: LangSpec) -> Optional[Resolution]:
    """The time in the past period that names a thing, as another reading: "the footage
    from last week on friday at 9" shows last friday."""
    for thing, event in zip(events, events[1:]):
        if dates_a_noun(thing, tokens, words):
            whole = with_clock_parts((*thing, *event), tokens, words)
            solution = best(solve(whole, anchor), anchor, spec)
            if solution is not None and not solution.unused:
                consumed = {i for fact in solution.used for i in fact.resolution.consumed}
                return Resolution(solution.span, tuple(sorted(consumed)))
    return None


def _with_later_period(event: Event, events: Sequence[Event],
                       tokens: Sequence[Token]) -> Event:
    """A clock with no day, and the month or the week behind it in the sentence: "i work
    at 7 am all next week" is not today."""
    if not has(event, Kind.CLOCK) or has(event, Kind.DAY):
        return event
    end = event[-1].match.span[1]
    for other in events:
        start = other[0].match.span[0]
        if start >= end and names_period(other) \
                and not any(token.break_before for token in tokens[end:start + 1]):
            return (*event, *other)
    return event


def with_clock_parts(event: Sequence[Fact], tokens: Sequence[Token],
                     words: Words) -> List[Fact]:
    """The event, with each part of the day on the date that its words give (ruling 40):
    "at 2 friday night" is on Saturday, "friday at 2 at night" and "2 at night on june 5"
    are on the named day.  With no clock, a written date holds its own small hours: ru
    "ночью 3 июня"."""
    days = {fact.match.construction for fact in event if fact.kind is Kind.DAY}
    if not days:
        return list(event)
    timed, dated = has(event, Kind.CLOCK), days.isdisjoint(_NIGHT_AFTER)
    return [replace(fact, part=fact.part.on_the_date())
            if fact.kind is Kind.PART and fact.match.construction == "daypart_ref"
            and (part_belongs_to(fact, event, tokens, words) is Kind.CLOCK if timed
                 else dated) else fact
            for fact in event]


def _counts_back(event: Event, anchor: datetime) -> bool:
    fact, now = event[0], AstroDate.from_datetime(anchor.replace(tzinfo=None))
    span = fact.resolution.value
    return (len(event) == 1 and fact.match.construction == "relative_offset"
            and span.end - span.start < timedelta(days=1)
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
    timed_alone = best(solve(timed, anchor), anchor, spec)
    if timed_alone is None or not solution.span.contains(timed_alone.span.start):
        return solution
    return replace(timed_alone, used=tuple(event))


def _joining_words(facts: Sequence[Fact], tokens: Sequence[Token], words: Words,
                   spec: LangSpec) -> Set[int]:
    """The function words between two facts of one reading, and the article in front
    of it: "the morning of friday".  A gap with another word keeps them all."""
    spans = sorted({fact.match.span for fact in facts})
    if len(spans) < 2:
        return set()
    taken = set()
    for (_, end), (start, _) in zip(spans, spans[1:]):
        if all(token.text in words.glue for token in tokens[end:start]):
            taken.update(range(end, start))
    first = spans[0][0]
    if first and tokens[first - 1].text in spec.connectors.get("article", ()):
        taken.add(first - 1)
    return taken
