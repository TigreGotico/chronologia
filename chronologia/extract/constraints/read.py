"""Read the facts of each match as one event with one time."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import List, NamedTuple, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.choose import best
from chronologia.extract.constraints.clocks import ends_unread_range
from chronologia.extract.constraints.days import is_instant, on_date
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.gaps import (MONTH, WEEK, Event, dates_a_noun,
                                                  has, is_morning, is_of_the_deed,
                                                  names_period, sentence_at,
                                                  weeks_with)
from chronologia.extract.constraints.groups import (APART, SENTENCE_END, is_governed,
                                                     main_event, part_belongs_to, split_events)
from chronologia.extract.constraints.nights import holds_clock, late_night
from chronologia.extract.constraints.solve import SMALL_HOURS_END, solve
from chronologia.extract.constraints.values import (ENDS_RANGE, NO_SINGLE_DAY, NOT_ITS_DAY,
                                                     OTHER_WEEKDAY, DaySet, EventMatch,
                                                     Fact, Kind, LeftOut, Solution)
from chronologia.extract.constraints.words import (Words, is_repeated,
                                                    without_short_stops, words_of)
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.vetoes import _exclusion_governing_veto

#: the days whose night follows their evening; "tonight" is its own day
_NIGHT_AFTER = frozenset({"named_day", "weekday_ref", "daypart_ref"})

Pairs = Sequence[Tuple[Match, Resolution]]


class Reading(NamedTuple):
    """The time of one event."""
    resolution: Resolution
    joining: Set[int]       # the positions of the function words that it takes
    match: Match            # the one that represents it
    left_out: Tuple[LeftOut, ...] = ()      # the other times of the text


class DayInFront(NamedTuple):
    """The day of a clock in a list, for the clocks behind it."""
    days: Event
    start: AstroDate    # the time of that clock
    end: int            # the position behind its words


def read_event(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
               anchor: datetime, text: str, as_written: bool = False) -> Optional[Reading]:
    """The :func:`main_event` of a text.  One whose facts contradict each other gives no
    time, "15:00 in the morning" (ruling 20), and the next sentence is read.

    ``as_written`` is for an end of a range and the hours of a rule: the other end or the
    rule sets the day and the half of the day, so "8" is 08:00 and "morning" is today's.
    """
    ends = [] if as_written else _ends_of_ranges(resolved, tokens, words_of(spec))
    resolved = [pair for pair in resolved if pair[0] not in ends]
    facts, left_out = facts_of(resolved, spec, tokens, anchor, text, as_written)
    left_out += [LeftOut(match, ENDS_RANGE) for match in ends]
    if not facts:
        return None
    if all(fact.match is facts[0].match for fact in facts):
        reading = Reading(facts[0].resolution, set(), facts[0].match) if as_written \
            else _solved(facts, spec, tokens, anchor)
        return reading and reading._replace(left_out=(*left_out, *reading.left_out))
    words = words_of(spec)
    tokens = without_short_stops(tokens, facts, spec, text)
    events, rules = split_events(facts, tokens, words, text)
    # "two hours before my meeting on friday at 9": the count belongs to the meeting
    timed = [event for event in events if not _counts_back(event, anchor)] or events
    # the end of a range opens its words: "until friday | we meet this evening at 8"
    event = timed[0] if as_written else _with_later_period(
        main_event(timed, tokens, words), timed, tokens, words)
    reading = _read_one(event, timed, facts, spec, tokens, anchor, text, as_written)
    if reading is None:
        # ru "сегодня понедельник. встреча в среду", said on a tuesday: the next sentence
        _, end = sentence_at(event[-1].match.span[0], tokens)
        behind = [pair for pair in resolved if pair[0].span[0] >= end]
        reading = read_event(behind, spec, tokens, anchor, text, as_written) if behind else None
        return reading and reading._replace(left_out=(*(
            LeftOut(match, APART[SENTENCE_END]) for match, _ in resolved if match.span[0] < end),
            *reading.left_out))
    match, other = reading.match, _in_past_period(timed, tokens, words, anchor, spec)
    if other is not None:
        match = EventMatch(match.construction, match.span, match.slots, match.calendar,
                           match.doubt, match.reasons, (other,))
    apart = _apart(event, events, facts, rules)
    return reading._replace(match=match, left_out=(*left_out, *reading.left_out, *apart))


def _apart(event: Event, events: Sequence[Event], facts: Sequence[Fact],
           rules: Sequence[str]) -> List[LeftOut]:
    """Each time of the text that is not in ``event``, and what parts it from the event."""
    own = {id(fact.match) for fact in event}
    held = {id(fact.match) for one in events for fact in one}
    facts = sorted(facts, key=lambda fact: (fact.match.span, fact.kind.value))
    # a count that gives way to the date beside it stands at no boundary
    order = {id(fact.match): fact.match for fact in facts
             if fact.kind is Kind.CLOCK or id(fact.match) in held}
    found = [LeftOut(fact.match, NOT_ITS_DAY) for fact in facts if id(fact.match) not in order]
    first = next(at for at, key in enumerate(order) if key in own)
    for at, (key, match) in enumerate(order.items()):
        if key not in own:
            between = rules[min(at, first):max(at, first)]
            found.append(LeftOut(match, next(
                (APART[rule] for rule in between if rule in APART), NOT_ITS_DAY)))
    return found


def _ends_of_ranges(resolved: Pairs, tokens: Sequence[Token], words: Words) -> List[Match]:
    """Each clock that ends a range with a clock in front: fr "réunion de midi | à 14h demain"
    is at noon."""
    starts = {match.span[0] for match, _ in resolved if match.construction == "clock_time"}

    def ends_range(match):
        whole = match.span[0] in starts and ends_unread_range(match, tokens, words, ())
        return whole and any(whole[0] < start < match.span[0] for start in starts)

    return [match for match, _ in resolved if ends_range(match)]


def read_events(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
                anchor: datetime, text: str) -> List[Tuple[List[Match], Optional[Reading]]]:
    """Every event of a text, as its own matches and its time; the time is ``None`` when
    its facts contradict each other."""
    facts, _ = facts_of(resolved, spec, tokens, anchor, text)
    words = words_of(spec)
    tokens = without_short_stops(tokens, facts, spec, text)
    events, _ = split_events(facts, tokens, words, text)
    found, seen, front = [], set(), None
    for event in events:
        # a later event can have the day of the one before it: "tomorrow morning or evening"
        own = {id(fact.match): fact.match for fact in event if id(fact.match) not in seen}
        seen |= own.keys()
        shared = front is not None and _is_on_day_of(front, event, tokens, words, anchor)
        if shared:
            event = (*front.days, *event)
        reading = _read_one(event, events, facts, spec, tokens, anchor, text)
        later = _second_half(event) if shared and reading else None
        if later and _wall_start(reading) <= front.start < _wall_start(reading) + timedelta(hours=12):
            reading = _read_one(later, events, facts, spec, tokens, anchor, text)
        if has(event, Kind.DAY):
            days = _days_to_share(event, tokens, words)
            front = DayInFront(days, _wall_start(reading), event[-1].match.span[1]) \
                if days and reading and has(event, Kind.CLOCK) else None
        found.append((list(own.values()), reading))
    return found


def _wall_start(reading: Reading) -> AstroDate:
    return reading.resolution.value.start.replace(tzinfo=None)


def _days_to_share(event: Event, tokens: Sequence[Token], words: Words) -> Event:
    """The day of ``event`` that the clocks behind it share, ruling 42.  "Tonight" is a day
    only for its own hours."""
    parts = [fact.match for fact in event if fact.kind is Kind.PART]
    days = tuple(fact for fact in event if fact.kind is Kind.DAY
                 and not any(fact.match is part for part in parts))
    no_day = names_period(days) or dates_a_noun(event, tokens, words) \
        or any(is_instant(fact.match, words.spec) for fact in days)
    return () if no_day else days


def _is_on_day_of(front: DayInFront, event: Event, tokens: Sequence[Token], words: Words,
                  anchor: datetime) -> bool:
    """Whether ``event`` is a clock with no day on the day in front of it: "on friday the
    lawyer at 2 pm and the accountant at 4:30 pm" (ruling 42)."""
    clock = next((fact for fact in event if fact.kind is Kind.CLOCK), None)
    if clock is None or has(event, Kind.DAY):
        return False
    # "friday at 9 pm and at 2 am" is open
    if len(clock.times) == 1 and clock.times[0].hour < SMALL_HOURS_END \
            and front.start.hour >= 12:
        return False
    start = event[0].match.span[0]
    between = range(front.end, start)
    said = [tokens[at].text for at in between]
    # "the exam is friday at 10, remind me at 8"
    if not words.reminders.isdisjoint(said):
        return False
    commands = [at for at in between if tokens[at].text in words.spec.commands]
    is_past = front.start < AstroDate.from_datetime(
        anchor.replace(tzinfo=None))
    # "we met yesterday at 7, call me at 5", "dentist friday at 9. Call mum at 5"
    return not (commands and is_past) and not any(
        # "Please call mum"
        tokens[at].sentence_break_before or tokens[at - 1].sentence_break_before
        for at in commands)


def _second_half(event: Event) -> Optional[Event]:
    """The event with the second half of the day for an hour that leaves it open."""
    clock = next(fact for fact in event if fact.kind is Kind.CLOCK)
    if len(clock.times) == 1 or has(event, Kind.PART):
        return None
    return tuple(replace(fact, times=fact.times[1:]) if fact is clock else fact
                 for fact in event)


def _read_one(event: Event, events: Sequence[Event], facts: Sequence[Fact], spec: LangSpec,
              tokens: Sequence[Token], anchor: datetime, text: str,
              as_written: bool = False) -> Optional[Reading]:
    """The time of ``event``, one of the ``events`` of a text."""
    words = words_of(spec)
    event = with_clock_parts(event, tokens, words)
    running = _running_periods(event, anchor, spec)
    event = [fact for fact in event if fact not in running]     # "friday this month"
    months = _month_of_a_weekday(event, tokens, spec, as_written)
    if months and _exclusion_governing_veto(
            tokens, {at for fact in event for at in range(*fact.match.span)}, text, spec):
        return None     # "not friday evening next month"
    event = months or event
    late = late_night(event)
    # "in der Nacht um 23 Uhr, Freitag frei": with no day of its own, every day counts
    near = event if has(event, Kind.DAY) else facts
    if late and not holds_clock(*late, near, tokens, words):
        return None     # ruling 36
    halved = [other for other in events if any(
        fact.kind is Kind.PART or "MERIDIEM" in fact.match.slots for fact in other)]
    if not has(event, Kind.PART) and halved and not is_of_the_deed(
            event, halved[0], tokens, words):
        # "wake me at 7. This evening I go out": the other half would have been said
        apart = _has_own_hour(event, halved[0], tokens, words)
        event = [replace(fact, as_written=not apart) for fact in event]
    reading = _solved(_on_first_day(event), spec, tokens, anchor, running)
    if weeks_with(event, running) and reading and not any(
            period.resolution.value.contains(reading.resolution.value.start)
            for period in running):
        # "friday in this month at 9", said after the last one of the month
        return _solved([*event, *running], spec, tokens, anchor)
    return reading


def _has_own_hour(event: Event, other: Event, tokens: Sequence[Token], words: Words) -> bool:
    """Whether a clock before 6 has nothing of the evening of ``other`` behind it: "dentist at
    3, tonight we party", "remind me at 2 about the party tonight" and es "a las 2 la fiesta de
    esta noche" are in the afternoon, and "at 2 we leave the bar tonight" in the night."""
    end, start = event[-1].match.span[1], other[0].match.span[0]
    between = tokens[end:start]
    if any(is_morning(fact) for fact in other):
        return False    # gl "ás 2 en punto | da mañá"
    said = {token.text for token in between}
    return any(
        fact.kind is Kind.CLOCK and fact.times[0].hour < SMALL_HOURS_END for fact in event) \
        and (any(token.break_before for token in tokens[end:start + 1])
             or bool(between) and words.limits.isdisjoint(said) and (
                 tokens[start].text in words.source or between[-1].text in words.source
                 or has(other, Kind.PART) and not words.topics.isdisjoint(said)))


def _solved(event: Sequence[Fact], spec: LangSpec, tokens: Sequence[Token],
            anchor: datetime, running: Event = ()) -> Optional[Reading]:
    solution = best(solve(event, anchor), anchor, spec)
    if solution is None:
        return None
    solution = _in_running_period(solution, event, anchor, spec)
    # a weekday beside a date that it does not fit is a word of that date
    taken = [*solution.used, *(fact for fact, reason in solution.unused
                               if reason is OTHER_WEEKDAY),
             *(period for period in running
               if period.resolution.value.contains(solution.span.start))]
    consumed = {i for fact in taken for i in fact.resolution.consumed}
    joining = _joining_words(taken, tokens, words_of(spec), spec) - consumed \
        if len({id(fact.match) for fact in event}) > 1 else set()
    return Reading(Resolution(solution.span, tuple(sorted(consumed))), joining,
                   min(solution.used, key=lambda fact: fact.kind.value).match,
                   tuple(LeftOut(fact.match, reason) for fact, reason in solution.unused))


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
                       tokens: Sequence[Token], words: Words) -> Event:
    """A clock with no day, and the month or the week behind it in the sentence: "i work
    at 7 am all next week" is not today; "every day at 6 until december" is."""
    if not has(event, Kind.CLOCK) or has(event, Kind.DAY):
        return event
    end = event[-1].match.span[1]
    for other in events:
        start = other[0].match.span[0]
        if start >= end and other[0].match.construction == "rel_period" \
                and names_period(other) and not names_period(other, MONTH) \
                and not is_governed(other, event, tokens, words) \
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


def _running_periods(event: Event, anchor: datetime, spec: LangSpec) -> List[Fact]:
    """The present month or year beside a weekday, "friday this month" is the next one, and
    today beside a count of hours: "today in 5 hours", said at 22:00.  So is the one that
    runs beside a clock: "june at 3"."""
    now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
    beside = [fact for fact in event if fact.match.construction == "named_day"] \
        if any(is_instant(fact.match, spec) for fact in event) else weeks_with(event, event)
    days = [fact for fact in event if fact.kind is Kind.DAY]
    timed = len(days) == 1 and names_period(days, WEEK) and has(event, Kind.CLOCK)
    return [fact for fact in (days if timed else beside)
            if (fact.match.construction in ("rel_period", "year_ref", "named_day")
                or timed and fact.match.construction == "calendar_date"
                or "REL_MARKER" in fact.match.slots)    # "this summer", not "in summer"
            and fact.resolution.value.contains(now)]


def _month_of_a_weekday(event: Event, tokens: Sequence[Token], spec: LangSpec,
                        as_written: bool) -> List[Fact]:
    """The month of "friday in october at 8 pm", which names no one day.  "Every friday in
    april" starts on the first.  The end of "every friday until june" is june."""
    repeated = any(is_repeated(day.match, tokens, spec) for day in event)
    return weeks_with(event, event) if as_written or not repeated else []


def _on_first_day(event: Sequence[Fact]) -> List[Fact]:
    """The event, with its one month, year or weekend as the first day when a clock stands
    beside it: pt "julho às três".  With a part of the day the period stays: "march evening"."""
    days = [fact for fact in event if fact.kind is Kind.DAY]
    if len(days) != 1 or not has(event, Kind.CLOCK):
        return event
    named = days[0].match.construction
    if not (named.startswith("weekend")
            or names_period(days, WEEK) and named in ("calendar_date", "year_ref")):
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
    spans, taken = sorted({fact.match.span for fact in facts}), set()
    for (_, end), (start, _) in zip(spans, spans[1:]):
        if all(token.text in words.glue | words.opens for token in tokens[end:start]):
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
