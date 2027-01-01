"""Which facts of a text belong to one event: the only place that decides it."""
from __future__ import annotations

from dataclasses import replace
from typing import List, Optional, Sequence, Tuple

from chronologia.extract.constraints.gaps import (Event, beside_reminder, dates_a_noun,
                                                  has, is_frame, labels, names_period,
                                                  names_topic, says_only_time,
                                                  sentence_ends)
from chronologia.extract.constraints.solve import (SMALL_HOURS_END, is_single_day,
                                                   misfit_weekdays, solve)
from chronologia.extract.constraints.values import DaySet, Fact, Kind
from chronologia.extract.constraints.words import Words, touches
from chronologia.extract.model import Token

#: the rules, in the order in which they apply; the first that applies decides
SENTENCE_END = "G1"     # two events
TWO_CLOCKS = "G2"       # two events
TOUCH = "G3"            # one event
NOTHING_SHARED = "G4"   # two events
NEW_CLAUSE = "G5"       # two events
FILLS_KIND = "G6"       # one event
UNDECIDED = "G7"        # as the composer reads it


def split_events(facts: Sequence[Fact], tokens: Sequence[Token], words: Words,
                 text: str) -> Tuple[List[Event], List[str]]:
    """The events in text order, and the rule that decided each boundary between
    two neighbouring matches: ``rules[n]`` stands between matches ``n`` and
    ``n + 1``.

    An event that shares no time with the one before it in its clause, and names no
    day, has the day fact of that one too: "tomorrow evening i eat
    at noon", "tomorrow morning or evening".

    ``tokens`` come from :func:`without_short_stops`.  Facts that touch bind first, so
    that "in the afternoon about the meeting on friday at 10" compares the afternoon with
    "friday at 10" as a whole.
    """
    events: List[Event] = []
    for fact in sorted(facts, key=lambda fact: (fact.match.span, fact.kind.value)):
        if events and events[-1][0].match is fact.match:
            events[-1] += (fact,)
        else:
            events.append((fact,))
    if len(events) < 2:
        return events, []
    rules: List[Optional[str]] = [None] * (len(events) - 1)
    for decide in (_date_rule, _touch_rule, _clause_rule):
        events, decided = _join(
            events, lambda event, part: decide(event, part, tokens, words, text))
        left = iter(decided)
        rules = [rule if rule == TOUCH else next(left) for rule in rules]
    return _with_day_before(events, rules, tokens, words), rules


def _with_day_before(events: List[Event], rules: Sequence[str], tokens,
                     words: Words) -> List[Event]:
    dated, matches = events[:1], 0
    for event, following in zip(events, events[1:]):
        matches += len({id(fact.match) for fact in event})
        gap = tokens[event[-1].match.span[1]:following[0].match.span[0] + 1]
        parts = [fact.match for fact in dated[-1] if fact.kind is Kind.PART]
        # "tonight" is a day only for its own hours
        days = [fact for fact in dated[-1] if fact.kind is Kind.DAY
                and all(fact.match is not part for part in parts)]
        if rules[matches - 1] == NOTHING_SHARED and not has(following, Kind.DAY) \
                and not any(token.break_before for token in gap) \
                and words.clause.isdisjoint(token.text for token in gap):
            following = (*days, *following)
        dated.append(following)
    return dated


def main_event(events: Sequence[Event], tokens: Sequence[Token],
               words: Words) -> Event:
    """The event that a reader of one time gives: the first, when it names one day
    or a clock.  "This evening" and "in july" yield to an event with a day and a clock
    ("i am busy this evening, let's meet tomorrow at 9"), and "in the evening" to
    any clock.

    The time of a thing does not count: "remind me tonight that the meeting is on
    friday at 9", "remind me tonight about the exam on friday at 9".  Nor does the
    day of the first event in another one, "remind me sunday evening about school at 8
    am", unless that event opens the text: "tomorrow evening i eat at noon".  With no word
    such as "about", the time beside "remind" counts: :func:`beside_reminder`."""
    events = [event for event in events if not dates_a_noun(event, tokens, words)] or events
    asked = beside_reminder(events, tokens, words)
    if asked:
        return asked
    first = events[0]
    if has(first, Kind.CLOCK) or not has(first, Kind.PART) and (
            # "in twelve weeks" counts to a day
            first[0].match.construction == "relative_offset" or not names_period(first)):
        return first
    for before, event in zip(events, events[1:]):
        own = [fact for fact in event if fact not in before]
        start, end = before[-1].match.span[1], own[0].match.span[0]
        of_a_thing = (
            any(token.text in words.subordinators for token in tokens[start:end])
            or has(first, Kind.DAY) and not names_period(first)
            and names_topic(start, end, tokens, words))
        if has(event, Kind.CLOCK) and not of_a_thing and (
                not has(first, Kind.DAY) or has(own, Kind.DAY)
                or has(event, Kind.DAY) and is_frame(first, tokens, words)):
            return event
    return first


def part_belongs_to(part: Fact, event: Event, tokens: Sequence[Token],
                    words: Words) -> Kind:
    """Whether the word ``part`` of an event with a day and a clock belongs to
    the ``DAY`` ("at 2 friday night" is Saturday 02:00) or to the ``CLOCK``
    ("friday at 2 at night" is Friday 02:00), by ruling 40."""
    days = [fact for fact in event if fact.kind is Kind.DAY]
    if any(day.match is part.match for day in days):
        return Kind.DAY
    if any(fact.match is part.match for fact in event if fact.kind is Kind.CLOCK):
        return Kind.CLOCK
    before = [fact for fact in event if fact.match.span[1] <= part.match.span[0]]
    last = max(before, key=lambda fact: fact.match.span, default=None)
    behind_clock = (last is not None and last.kind is Kind.CLOCK
                    and touches(last.match.span, part.match.span, tokens, words))
    for day in days:
        first, second = sorted((day, part), key=lambda fact: fact.match.span)
        gap = tokens[first.match.span[1]:second.match.span[0]]
        if touches(first.match.span, second.match.span, tokens, words) and (
                not behind_clock
                or first is part and any(token.text in words.of for token in gap)):
            return Kind.DAY
    return Kind.CLOCK


def _join(parts, decide) -> Tuple[List[Event], List[Optional[str]]]:
    """Join each part to the event before it when its rule says so."""
    events, rules = list(parts[:1]), []
    for part in parts[1:]:
        decided = decide(events[-1], part)
        rule, joins = decided or (None, False)
        rules.append(rule)
        if joins:
            events[-1] += part
        else:
            events.append(part)
    return events, rules


def _date_rule(event: Event, part: Event, tokens, words: Words,
               text: str) -> Optional[Tuple[str, bool]]:
    """G3 for a weekday and the date behind it: they bind before "june 5, monday"
    does in "june 5, monday june 8"."""
    if labels(event, part, tokens, words) and part[0].is_written_date() \
            and not sentence_ends(event[-1], part[0], tokens, text):
        return TOUCH, True
    return None


def _touch_rule(event: Event, part: Event, tokens, words: Words,
                text: str) -> Optional[Tuple[str, bool]]:
    """G1 to G4, or ``None`` when only the clause can decide."""
    if sentence_ends(event[-1], part[0], tokens, text):
        return (TOUCH, True) if _same_date(event, part) \
            and says_only_time(part, tokens, words) else (SENTENCE_END, False)
    if has(event, Kind.CLOCK) and has(part, Kind.CLOCK):
        return TWO_CLOCKS, False
    # "am 12. Jun. Samstag Abend": the stop can be a sentence end, so the date
    # is the one that it names alone, and a weekday that is not its own is no label
    stop = text.startswith(".", tokens[event[-1].match.span[1] - 1].char_end)
    said = [replace(fact, days=DaySet((fact.resolution.value,)))
            if fact.kind is Kind.DAY else fact for fact in event] if stop else event
    shares = _shares_time((*_agreeing(said), *_agreeing(part)))
    if dates_a_noun(event, tokens, words) and (has(part, Kind.DAY) or names_period(event)):
        return NEW_CLAUSE, False
    if labels(event, part, tokens, words) and (shares or not stop) \
            or touches(event[-1].match.span, part[0].match.span, tokens, words) and (
                shares or _contradicts_own_part(event, part)) \
            or has(part, Kind.CLOCK) and _same_date(event, part) and all(
                # "dentist on june 12, at 9 on friday"
                token.text in words.glue
                for token in tokens[event[-1].match.span[1]:part[0].match.span[0]]):
        return TOUCH, True
    return None if shares else (NOTHING_SHARED, False)


def _clause_rule(event: Event, phrase: Event, tokens, words: Words,
                 text: str) -> Tuple[str, bool]:
    """G5 to G7, for two phrases that share a time and do not touch."""
    decided = _touch_rule(event, phrase, tokens, words, text)
    if decided is not None:
        return decided
    end, start = event[-1].match.span[1], phrase[0].match.span[0]
    closing = phrase[-1].match.span[1]
    gap = [token.text for token in tokens[end:start]]
    opening = start     # with the function words in front of the phrase
    while opening > end and not tokens[opening].break_before \
            and tokens[opening - 1].text in words.glue:
        opening -= 1
    lead = tokens[opening - 1].text if opening > end else ""
    if lead in words.limits and opening - 1 > end:
        lead = tokens[opening - 2].text     # "not before 11 am"
    breaks = [at for at in range(end, start + 1) if tokens[at].break_before]
    frame = is_frame(event, tokens, words)
    ends_text = closing == len(tokens) or tokens[closing].break_before
    # "party on saturday, 8 pm at tom's place", but not "exam tomorrow at 9, in the
    # evening we celebrate"
    clock_beside = opening == end and all(fact.kind is Kind.CLOCK for fact in phrase)
    if not words.clause.isdisjoint(gap) or lead in words.joins \
            or opening in breaks and not (ends_text or frame or clock_beside):
        return NEW_CLAUSE, False

    one_clause = all(at == opening or at == end and frame for at in breaks)
    # "on friday, at 9 we meet"; not "at 8 we watch the morning show"
    closes = ends_text or tokens[closing].text in words.tails or frame and opening == end \
        or clock_beside or not breaks and has(phrase, Kind.CLOCK)
    # de "Freitag Nacht, morgens um 2": the clock can bring a part of the day of its own
    new_kinds = {fact.kind for fact in event} & {fact.kind for fact in phrase} <= {Kind.PART}
    # pt "lembra-me às 9 de ligar à mãe esta noite" is one time, "remind me at 9 about the
    # party tonight" is not
    topic = names_topic(end, start, tokens, words)
    about_a_thing = topic and not (not words.deeds.isdisjoint(gap)
                                   if has(event, Kind.CLOCK) else
                                   phrase[0].kind is phrase[-1].kind is Kind.CLOCK)
    in_named_time = _in_named_time(event, phrase, topic)
    limited = lead in words.operators
    if one_clause and closes and new_kinds and not about_a_thing \
            and in_named_time \
            and not limited and not names_period(event + phrase):
        return FILLS_KIND, True
    # "we have guests tomorrow, wake me at 7"
    return UNDECIDED, (
        breaks == [end] and closes and new_kinds and has(phrase, Kind.CLOCK)
        and in_named_time and not limited
        and not names_period(event))


def _agreeing(event: Sequence[Fact]) -> Sequence[Fact]:
    """The facts of an event without the weekday that is not the one of its date:
    "friday, july 13 at 9" has a clock on july 13."""
    misfits = misfit_weekdays(event, event[0].resolution.value.start)
    return [fact for fact in event if fact not in misfits]


def _shares_time(event: Sequence[Fact]) -> bool:
    """Whether one time obeys every fact, a weekday beside its date included.  The
    repeating days are counted from the day of the first fact."""
    if {fact.kind for fact in event} == {Kind.DAY, Kind.CLOCK} and len(event) == 2 \
            and any(fact.days.spans or fact.is_weekday() for fact in event if fact.days):
        return True     # each hour is on each day
    start = event[0].resolution.value.start
    return not misfit_weekdays(event, start) and next(solve(event, start), None) is not None


def _in_named_time(event: Event, phrase: Event, topic: bool) -> bool:
    """Whether the part of the day of ``event`` can mean a clock behind other words:
    "tomorrow night we leave at 2", but not "tomorrow evening, the flight is at 5 am".
    Behind a ``topic`` word a night holds no hour of the next day: "remind me tomorrow
    night about the flight at 2"."""
    parts = [fact.part for fact in event if fact.kind is Kind.PART]
    for clock in (fact for fact in phrase if fact.kind is Kind.CLOCK):
        named = [part.hours.get(clock.times[0].hour) for part in parts]
        if topic and any(hour and hour[1] for hour in named):
            return False
        if all(at.hour < SMALL_HOURS_END for at in clock.times) and any(
                hour and hour[0] != clock.times[0].hour for hour in named):
            return False
    return True


def _same_date(event: Event, part: Event) -> bool:
    """Whether the days of two sentences are one written date: "dentist on june 12.
    at 9 on friday", when june 12 is a friday."""
    sides = [[fact for fact in side if fact.kind is Kind.DAY] for side in (event, part)]
    dates = [fact for days in sides for fact in days if fact.is_written_date()]
    return (all(sides) and len(dates) == 1 and is_single_day(dates[0].resolution.value)
            and _shares_time((*sides[0], *sides[1]))
            and not (has(event, Kind.CLOCK) and has(part, Kind.CLOCK)))


def _contradicts_own_part(event: Event, part: Event) -> bool:
    """A clock and the part of the day beside it that does not hold it: "15:00 in
    the morning" is one event with no time (ruling 20)."""
    beside = [fact for fact in event if fact.match is event[-1].match]
    pair = [fact for fact in (*beside, *part) if fact.kind is not Kind.DAY]
    return has(pair, Kind.CLOCK) and has(pair, Kind.PART) and not _shares_time(pair)
