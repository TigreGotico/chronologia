"""Read the facts of each match as one event with one time."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Callable, List, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.choose import best
from chronologia.extract.constraints.days import on_date
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.gaps import (MONTH, WEEK, Event, dates_a_noun,
                                                  has, is_of_the_deed, names_period,
                                                  weeks_with)
from chronologia.extract.constraints.groups import (main_event, part_belongs_to,
                                                     split_events)
from chronologia.extract.constraints.solve import SMALL_HOURS_END, solve
from chronologia.extract.constraints.values import (NO_SINGLE_DAY, OTHER_WEEKDAY,
                                                     DaySet, EventMatch, Fact, Kind,
                                                     Solution)
from chronologia.extract.constraints.words import (Words, is_repeated,
                                                    without_short_stops, words_of)
from chronologia.extract.model import LangSpec, Match, Resolution, Token

#: the days whose night follows their evening; "tonight" is its own day
_NIGHT_AFTER = frozenset({"named_day", "weekday_ref", "daypart_ref"})

#: from this hour a clock is in the evening and not in de "Nacht"
_LATE = 21

Pairs = Sequence[Tuple[Match, Resolution]]


def read_event(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
            anchor: datetime, text: str, is_night_of_clock: Callable = lambda *_: True,
            as_written: bool = False) -> Tuple[Optional[Resolution], Set[int], Optional[Match]]:
    """The :func:`main_event` of a text, as ``(resolution, positions of the function words
    that it takes, representative match)``.  One whose facts contradict each other refuses
    the whole text: "15:00 in the morning" (ruling 20).

    ``as_written`` is for an end of a range and the hours of a rule: the other end or the
    rule sets the day and the half of the day, so "8" is 08:00 and "morning" is today's.
    """
    facts = facts_of(resolved, spec, tokens, anchor, text)
    if not facts:
        return None, set(), None
    words, other = None, None
    if as_written:
        facts = [replace(fact, as_written=True) for fact in facts]
    if all(fact.match is facts[0].match for fact in facts):
        if as_written:
            return facts[0].resolution, set(), facts[0].match
        event = facts
    else:
        words = words_of(spec)
        tokens = without_short_stops(tokens, facts, spec, text)
        events, _ = split_events(facts, tokens, words, text)
        # "two hours before my meeting on friday at 9": the count belongs to the meeting
        events = [event for event in events if not _counts_back(event, anchor)] or events
        event = _with_later_period(main_event(events, tokens, words), events, tokens)
        event = with_clock_parts(event, tokens, words)
        event = _month_of_a_weekday(event, tokens, anchor, spec) or event
        late = _late_night(event)
        # "in der Nacht um 23 Uhr, Freitag frei": with no day of its own, every day counts
        near = event if has(event, Kind.DAY) else facts
        if late and not is_night_of_clock(*late, [(fact.match, fact.resolution) for fact in near],
                                          tokens, spec):
            return None, set(), None    # ruling 36
        halved = [other for other in events if any(
            fact.kind is Kind.PART or "MERIDIEM" in fact.match.slots for fact in other)]
        if not has(event, Kind.PART) and halved and not is_of_the_deed(
                event, halved[0], tokens, words):
            # "alarm for 7 and dinner at 8 pm": the other half would have been said
            event = [replace(fact, as_written=True) for fact in event]
        event = _on_first_day(event)
        other = _in_past_period(events, tokens, words, anchor, spec)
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
        if start >= end and names_period(other) and not names_period(other, MONTH) \
                and not any(token.break_before for token in tokens[end:start + 1]):
            return (*event, *other)
    return event


def with_clock_parts(event: Sequence[Fact], tokens: Sequence[Token],
                     words: Words) -> List[Fact]:
    """The event, with each part of the day on the date that its words give (ruling 40):
    "at 2 friday night" is on Saturday, "friday at 2 at night" and "2 at night on june 5"
    are on the named day.  So is each hour of a night that starts a written date: ru
    "ночью 3 июня"."""
    days = {fact.match.construction for fact in event if fact.kind is Kind.DAY}
    dated, timed = bool(days) and days.isdisjoint(_NIGHT_AFTER), has(event, Kind.CLOCK)
    return [replace(fact, part=fact.part.on_the_date())
            if fact.kind is Kind.PART and fact.match.construction == "daypart_ref"
            and (dated and fact.part.answer.start.hour < SMALL_HOURS_END
                 or days and timed
                 and part_belongs_to(fact, event, tokens, words) is Kind.CLOCK) else fact
            for fact in event]


def _late_night(event: Event) -> Optional[Tuple[Match, Match]]:
    """The clock and the night of de "in der Nacht um 23 Uhr", where the band of the night
    starts after midnight and its words name no day of their own.  An evening beside them
    holds the clock: "am Freitagabend in der Nacht um 23 Uhr"."""
    dated = [fact.match for fact in event if fact.kind is Kind.DAY]
    if sum(fact.kind is Kind.PART for fact in event) > 1:
        return None
    return next(((clock.match, night.match) for night in event for clock in event
                 if clock.kind is Kind.CLOCK and clock.times[0].hour >= _LATE
                 and night.kind is Kind.PART and night.part.yields_to
                 and night.part.answer.start.hour < SMALL_HOURS_END
                 and night.match not in dated), None)


def _month_of_a_weekday(event: Event, tokens: Sequence[Token], anchor: datetime,
                        spec: LangSpec) -> List[Fact]:
    """The month of "friday in october at 8 pm", which names no one day.  "Friday this
    month" is the next one, and "every friday in april" starts on the first."""
    now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
    return [fact for fact in weeks_with(event, event)
            if fact.resolution.value.end - fact.resolution.value.start < timedelta(days=32)
            and not (fact.match.construction == "rel_period"
                     and fact.resolution.value.contains(now))
            and not any(is_repeated(day.match, tokens, spec) for day in event)]


def _on_first_day(event: Sequence[Fact]) -> List[Fact]:
    """The event, with its one month or year as the first day when a clock stands beside
    it: pt "junho às três".  With a part of the day the period stays: "march evening"."""
    days = [fact for fact in event if fact.kind is Kind.DAY]
    if len(days) != 1 or not has(event, Kind.CLOCK) \
            or not names_period(days, WEEK) \
            or days[0].match.construction not in ("calendar_date", "year_ref"):
        return event
    first = DaySet((on_date(days[0].resolution.value.start),))
    return [replace(fact, days=first) if fact is days[0] else fact for fact in event]


def _counts_back(event: Event, anchor: datetime) -> bool:
    fact, now = event[0], AstroDate.from_datetime(anchor.replace(tzinfo=None))
    span = fact.resolution.value
    return (len(event) == 1 and fact.match.construction == "relative_offset"
            and span.end - span.start < timedelta(days=1)
            and span.start.replace(tzinfo=None) < now)


def _in_running_period(solution: Solution, event: Sequence[Fact], anchor: datetime,
                       spec: LangSpec) -> Solution:
    """"At 5 am this week" is the next 5 am, when that is in the week.  The week stays in
    the remainder, as in "every day this week".  Another period names no day for the
    clock, and stays without it."""
    now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
    timed = [fact for fact in event if fact.kind is not Kind.DAY]
    if (all(reason is not NO_SINGLE_DAY for _, reason in solution.unused)
            or not solution.span.contains(now)):
        return solution
    timed_alone = best(solve(timed, anchor), anchor, spec)
    if timed_alone is None or not solution.span.contains(timed_alone.span.start):
        return solution
    return replace(timed_alone, used=tuple(
        fact for fact in event if fact.match.construction != "rel_period"))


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
    for start in {fact.match.span[0] for fact in facts if fact.kind is Kind.PART
                  } - {spans[0][0]}:
        # "at 8 in the cinema in the evening"
        while start and not tokens[start].break_before and tokens[start - 1].text in (
                words.articles | words.day_articles | words.of_part):
            start -= 1
            taken.add(start)
    first = spans[0][0]
    if first and tokens[first - 1].text in spec.connectors.get("article", ()):
        taken.add(first - 1)
    return taken
