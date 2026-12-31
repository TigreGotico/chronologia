"""Which facts of a text belong to one event: the only place that decides it."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import List, Optional, Sequence, Tuple

from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import (OTHER_WEEKDAY, WRITTEN_DATES,
                                                    DaySet, Fact, Kind)
from chronologia.extract.constraints.words import (Words, without_short_stops,
                                                   words_of)
from chronologia.extract.model import LangSpec, Token

Event = Tuple[Fact, ...]

#: the rules, in the order in which they apply; the first that applies decides
SENTENCE_END = "G1"     # two events
TWO_CLOCKS = "G2"       # two events
TOUCH = "G3"            # one event
NOTHING_SHARED = "G4"   # two events
NEW_CLAUSE = "G5"       # two events
FILLS_KIND = "G6"       # one event
UNDECIDED = "G7"        # as the composer reads it

#: written dates that a weekday beside them labels
_DATES = WRITTEN_DATES | {"month_day_ref"}
#: the longest span that names one day
_ONE_DAY = timedelta(hours=36)


def split_events(facts: Sequence[Fact], tokens: Sequence[Token], spec: LangSpec,
                 text: str) -> Tuple[List[Event], List[str]]:
    """The events in text order, and the rule that decided each boundary between
    two neighbouring matches: ``rules[n]`` stands between matches ``n`` and
    ``n + 1``.

    An event that shares no time with the one before it in its clause, and names no
    day, has the day fact of that one too, but no past day: "tomorrow evening i eat
    at noon", "tomorrow morning or evening".

    Facts that touch bind first, so that "in the afternoon about the meeting on
    friday at 10" compares the afternoon with "friday at 10" as a whole.
    """
    events: List[Event] = []
    for fact in sorted(facts, key=lambda fact: (fact.match.span, fact.kind.value)):
        if events and events[-1][0].match is fact.match:
            events[-1] += (fact,)
        else:
            events.append((fact,))
    if len(events) < 2:
        return events, []
    words = words_of(spec)
    tokens = without_short_stops(tokens, facts, spec, text)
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
        days = [fact for fact in dated[-1] if fact.kind is Kind.DAY]
        if rules[matches - 1] == NOTHING_SHARED and not _has(following, Kind.DAY) \
                and not any(token.break_before for token in gap) \
                and words.clause.isdisjoint(token.text for token in gap) \
                and not any(_names_past(day, words) for day in days):
            following = (*days, *following)
        dated.append(following)
    return dated


def main_event(events: Sequence[Event]) -> Event:
    """The event that a reader of one time gives: the first, unless it names no
    clock and a later one has a day and a clock: "i am busy this evening, let's meet
    tomorrow at 9", but "remind me at 5, the exam is tomorrow at 9"."""
    if _has(events[0], Kind.CLOCK):
        return events[0]
    return next((event for event in events if _has(event, Kind.DAY)
                 and _has(event, Kind.CLOCK)), events[0])


def part_belongs_to(part: Fact, event: Event, tokens: Sequence[Token],
                    spec: LangSpec) -> Kind:
    """Whether the word ``part`` of an event with a day and a clock belongs to
    the ``DAY`` ("at 2 friday night" is Saturday 02:00) or to the ``CLOCK``
    ("friday at 2 at night" is Friday 02:00), by ruling 40."""
    words = words_of(spec)
    days = [fact for fact in event if fact.kind is Kind.DAY]
    if any(day.match is part.match for day in days):
        return Kind.DAY
    if any(fact.match is part.match for fact in event if fact.kind is Kind.CLOCK):
        return Kind.CLOCK
    before = [fact for fact in event if fact.match.span[1] <= part.match.span[0]]
    last = max(before, key=lambda fact: fact.match.span, default=None)
    behind_clock = (last is not None and last.kind is Kind.CLOCK
                    and _touches(last, part, tokens, words))
    for day in days:
        first, second = sorted((day, part), key=lambda fact: fact.match.span)
        gap = tokens[first.match.span[1]:second.match.span[0]]
        if _touches(first, second, tokens, words) and (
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
    if _labels(event, part, tokens, words) and part[0].match.construction in _DATES \
            and not _sentence_ends(event[-1], part[0], tokens, text):
        return TOUCH, True
    return None


def _touch_rule(event: Event, part: Event, tokens, words: Words,
                text: str) -> Optional[Tuple[str, bool]]:
    """G1 to G4, or ``None`` when only the clause can decide."""
    if _sentence_ends(event[-1], part[0], tokens, text):
        return SENTENCE_END, False
    if _has(event, Kind.CLOCK) and _has(part, Kind.CLOCK):
        return TWO_CLOCKS, False
    # "am 12. Jun. Samstag Abend": the stop can be a sentence end, so the date
    # is the one that it names alone, and a weekday that is not its own is no label
    stop = text.startswith(".", tokens[event[-1].match.span[1] - 1].char_end)
    said = [replace(fact, days=DaySet((fact.resolution.value,)))
            if stop and fact.kind is Kind.DAY else fact for fact in event]
    shares = _shares_time((*said, *part))
    if _dates_a_noun(event[-1], tokens, words):
        return NEW_CLAUSE, False
    if _labels(event, part, tokens, words) and (shares or not stop) \
            or _touches(event[-1], part[0], tokens, words) and (
                shares or _contradicts_own_part(event, part)):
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
    breaks = [at for at in range(end, start + 1) if tokens[at].break_before]
    frame = _is_frame(event, tokens, words)
    ends_text = closing == len(tokens) or tokens[closing].break_before
    if not words.clause.isdisjoint(gap) or lead in words.joins \
            or opening in breaks and not (ends_text or frame):
        return NEW_CLAUSE, False

    one_clause = all(at == opening or at == end and frame for at in breaks)
    # "on friday, at 9 we meet"; not "at 8 we watch the morning show"
    closes = ends_text or tokens[closing].text in words.tails or frame and opening == end \
        or not breaks and _has(phrase, Kind.CLOCK)
    new_kinds = {fact.kind for fact in event}.isdisjoint(fact.kind for fact in phrase)
    about_a_thing = not words.topics.isdisjoint(gap) and (
        _has(phrase, Kind.DAY) or not _has(phrase, Kind.CLOCK))
    if one_clause and closes and new_kinds and not about_a_thing \
            and lead not in words.operators and not _names_period(event + phrase):
        return FILLS_KIND, True
    # "we have guests tomorrow, wake me at 7"
    return UNDECIDED, (
        breaks == [end] and closes and new_kinds and _has(phrase, Kind.CLOCK)
        and not _names_period(event))


def _has(event: Event, kind: Kind) -> bool:
    return any(fact.kind is kind for fact in event)


def _shares_time(event: Event) -> bool:
    """Whether one time obeys every fact, a weekday beside its date included.  The
    repeating days are counted from the day of the first fact."""
    first = next(solve(event, event[0].resolution.value.start), None)
    return first is not None and all(reason != OTHER_WEEKDAY for _, reason in first.unused)


def _sentence_ends(last: Fact, first: Fact, tokens, text: str) -> bool:
    end = last.match.span[1]
    ends = [at for at in range(end, first.match.span[0] + 1)
            if tokens[at].sentence_break_before]
    # de "am Freitag dem 13. um 9": the stop is of the ordinal, and its token holds it
    if ends[:1] == [end] and last.kind is Kind.DAY and tokens[end - 1].ordinal \
            and not text[tokens[end - 1].char_end:tokens[end].char_start].strip():
        ends = ends[1:]
    return bool(ends)


def _touches(last: Fact, first: Fact, tokens, words: Words) -> bool:
    """Only function words stand between the two facts, and no punctuation."""
    end, start = last.match.span[1], first.match.span[0]
    return (all(token.text in words.glue for token in tokens[end:start])
            and not any(token.break_before for token in tokens[end:start + 1]))


def _labels(event: Event, part: Event, tokens, words: Words) -> bool:
    """A weekday beside a written date, or behind a day word (ruling 15a), names
    the same day; a comma may stand between: "friday, july 13"."""
    last, first = event[-1], part[0]
    if [fact.kind for fact in event].count(Kind.DAY) != 1 \
            or [fact.kind for fact in part].count(Kind.DAY) != 1:
        return False
    names = last.match.construction, first.match.construction
    return (names[0] == "weekday_ref" and names[1] in _DATES
            or names[1] == "weekday_ref" and names[0] in _DATES | {"named_day"}) \
        and all(token.text in words.glue for token in
                tokens[last.match.span[1]:first.match.span[0]])


def _names_past(fact: Fact, words: Words) -> bool:
    return any(token.text in words.past for token in fact.match.slots.values())


def _dates_a_noun(last: Fact, tokens, words: Words) -> bool:
    """Whether a past period says which thing is meant, and no time: "send the
    invoices of last month on friday"; not "last week on friday"."""
    start = last.match.span[0]
    if not _names_past(last, words) or not _names_period((last,)):
        return False
    phrase = [token.text for token in tokens[:start + 1]]
    while phrase and phrase[-1] not in words.of:
        if len(phrase) <= start and phrase[-1] not in words.glue:
            return False
        phrase.pop()
    return len(phrase) > 1 and phrase[-2] not in words.glue


def _contradicts_own_part(event: Event, part: Event) -> bool:
    """A clock and the part of the day beside it that does not hold it: "15:00 in
    the morning" is one event with no time (ruling 20)."""
    beside = [fact for fact in event if fact.match is event[-1].match]
    pair = [fact for fact in (*beside, *part) if fact.kind is not Kind.DAY]
    return _has(pair, Kind.CLOCK) and _has(pair, Kind.PART) and not _shares_time(pair)


def _is_frame(event: Event, tokens, words: Words) -> bool:
    """Whether the clause up to the end of ``event`` holds a day or a part of the
    day and nothing else: "on friday, we meet at 8" is one clause."""
    if _has(event, Kind.CLOCK):
        return False
    named = {at for fact in event for at in range(*fact.match.span)}
    for at in reversed(range(event[-1].match.span[1])):
        if at not in named and tokens[at].text not in words.glue:
            return False
        if tokens[at].break_before and at <= event[0].match.span[0]:
            return True
    return True


def _names_period(event: Event) -> bool:
    """Whether the days of ``event`` are a week, a month or a season, so that no
    one day holds the clock."""
    spans = [fact.resolution.value for fact in event if fact.kind is Kind.DAY]
    return bool(spans) and all(span.end - span.start > _ONE_DAY for span in spans)
