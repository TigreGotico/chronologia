"""Which facts of a text belong to one event.

:func:`split_events` joins in four passes: a weekday and the date behind it, the facts that
touch, and twice the phrases of one clause.  The steps around the passes take out a fact
that another one replaces, or give an event the day of its neighbour.

Some rules for one kind of word stand elsewhere: a holiday and its year (``facts``), a noon
as a part of the day (``clocks``), a late clock in a night (``nights``), and a period of the
sentence (``read``).
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from chronologia.extract.constraints.clocks import ends_unread_range, is_noon
from chronologia.extract.constraints.days import counts_days, is_instant
from chronologia.extract.constraints.gaps import (MONTH, WEEK, YEAR, Event, Gap, beside_reminder,
                                                  dates_a_noun, distinct, end_before,
                                                  gap_between, has, is_frame, is_reminder, labels,
                                                  names_past, names_period, names_topic,
                                                  one_day_each, opens_clause,
                                                  phrase_end, says_only_time, sentence_ends,
                                                  stands_behind_a_place, tells_content,
                                                  times_the_clock, weeks_with)
from chronologia.extract.constraints.parts import is_night
from chronologia.extract.constraints.solve import (SMALL_HOURS_END, is_single_day,
                                                   misfit_weekdays, solve)
from chronologia.extract.constraints.values import Fact, Kind
from chronologia.extract.constraints.words import Words, touches
from chronologia.extract.model import Token
from chronologia.extract.places import postposition_at

#: why two facts are one event or two; the numbers are names and no order
SENTENCE_END = "G1"     # two events
TWO_CLOCKS = "G2"       # two events
TOUCH = "G3"            # one event
NOTHING_SHARED = "G4"   # two events
NEW_CLAUSE = "G5"       # two events
FILLS_KIND = "G6"       # one event
UNDECIDED = "G7"        # two events

#: what a boundary says of the time that it parts from the reading, for ``explain()``
APART = {SENTENCE_END: "in another sentence", TWO_CLOCKS: "another clock",
         NOTHING_SHARED: "on another day or at another hour",
         NEW_CLAUSE: "in another clause", UNDECIDED: "no rule joins it to the time"}
#: an event with the rule that parts it from the one in front
Parted = Tuple[Optional[str], Event]


def split_events(facts: Sequence[Fact], tokens: Sequence[Token], words: Words,
                 text: str) -> Tuple[List[Event], List[str]]:
    """The events in text order, and the rule that decided each boundary: ``rules[n]``
    stands between the matches ``n`` and ``n + 1``.

    An event with no day that shares no time with the one before it in its clause has the
    day of that one too: "tomorrow evening i eat at noon", "tomorrow morning or evening".
    Facts that touch bind first: "in the afternoon about the meeting on friday at 10"
    compares the afternoon with "friday at 10" as a whole.
    """
    events: List[Event] = []
    for fact in sorted(facts, key=lambda fact: (fact.match.span, fact.kind.value)):
        if events and events[-1][0].match is fact.match:
            events[-1] += (fact,)
        else:
            events.append((fact,))
    if len(events) < 2:
        return events, []
    events = _without_today(_without_other_count(events, tokens, words), tokens, words)
    rules: List[Optional[str]] = [rule for event in events for rule in (
        *[TOUCH] * (len({id(fact.match) for fact in event}) - 1), None)][:-1]
    # the clause twice, for a phrase that gets its clock only in the first pass:
    # "tomorrow we have [in the evening a meeting at 8]"
    for decide in (_date_rule, _touch_rule, _clause_rule, _clause_rule):
        events, decided = _join(
            events, lambda event, part: decide(event, part, tokens, words, text))
        left = iter(decided)
        rules = [rule if rule in (TOUCH, FILLS_KIND) else next(left) for rule in rules]
    parting = [None, *(rule for rule in rules if rule not in (TOUCH, FILLS_KIND))]
    parted = _without_far_noon(list(zip(parting, events)), tokens, words)
    return _with_day_before(_with_day_behind_place(parted, tokens, words), tokens, words), rules


def _with_day_behind_place(parted: List[Parted], tokens, words: Words) -> List[Parted]:
    """The events, where a clock and its place have the day that two clocks share: "at 8 in
    the cinema | tuesday evening at 9 in the bar"."""
    dated = list(parted)
    for at, ((rule, one), (_, other)) in enumerate(zip(parted, parted[1:])):
        # "tuesday | at 24:00": the midnight belongs to its clock
        clocks = [fact.match for fact in other if fact.kind is Kind.CLOCK]
        day = tuple(fact for fact in other if all(fact.match is not clock for clock in clocks))
        between = tokens[one[-1].match.span[1]:other[0].match.span[0] + 1]
        if {fact.kind for fact in one} == {Kind.CLOCK} and has(other, Kind.CLOCK) \
                and has(day, Kind.DAY) and day[0] is other[0] \
                and not any(token.break_before for token in between) \
                and stands_behind_a_place(one, day, tokens, words) and _share_time(one, day):
            dated[at] = (rule, (*one, *day))
    return dated


def _without_far_noon(parted: List[Parted], tokens, words: Words) -> List[Parted]:
    """The events, with no clock on a day where "noon" or "midnight" touches one that it
    does not hold: nl "morgen om drie uur in de middag".  In a list of clocks each one
    counts, "friday 8 am, noon and 6 pm"; with no day, the first.  In sv "middag
    | klockan sex på onsdag" the day has its clock, and the noon is a meal."""
    linked, events = words.glue | words.joins, [event for _, event in parted]

    def is_listed(one, other):
        return has(one, Kind.CLOCK) and has(other, Kind.CLOCK) and all(
            token.text in linked for token in
            tokens[one[-1].match.span[1]:other[0].match.span[0]])

    for at, (one, other) in enumerate(zip(events, events[1:])):
        pair = (*one, *other)
        if (is_listed(one, other) and has(pair, Kind.DAY) and any(map(is_noon, pair))
                and touches(one[-1].match.span, other[0].match.span, tokens, words)
                # fr "de midi | à 14h demain"
                and not ends_unread_range(other[0].match, tokens, words, ())
                and not any(is_listed(*beside) for beside in (
                    events[at - 1:at + 1], events[at + 1:at + 3]) if len(beside) == 2)):
            # sv "klockan 20 på fredag | middag", es "el domingo al mediodía | dos p. m."
            left = tuple(fact for fact in pair if fact.kind is not Kind.CLOCK
                         or not is_noon(fact) and fact.times[0].hour > 12)
            if not has(one, Kind.DAY) and any(map(is_noon, one)):
                left = other
            return [*parted[:at], (parted[at][0], left), *parted[at + 2:]]
    return parted


def _without_other_count(events: List[Event], tokens, words: Words) -> List[Event]:
    """The matches without a count that does not reach the written date beside it, and its
    weekday and its date as one: "friday in a week, october 30"."""
    kept: List[Event] = []
    for at, event in enumerate(events):
        near = [*events[max(at - 2, 0):at], *events[at + 1:at + 3]]
        weekdays = [other for other in near if other[0].is_weekday()]
        labelled = {to for other in weekdays for to in range(*other[0].match.span)}
        dates = [other for other in near if other[0].is_written_date() and all(
            to in labelled or tokens[to].text in words.glue for to in _between(event, other))
            and not _share_time(event, other)]
        if event[0].match.construction != "relative_offset" or not dates \
                or is_instant(event[0].match, words.spec):
            kept.append(event)
        elif kept and events[at + 1:] and sorted((
                kept[-1] in weekdays, events[at + 1] in dates,
                kept[-1] in dates, events[at + 1] in weekdays)) == [False, False, True, True]:
            kept[-1] += events[at + 1]
            return [*kept, *events[at + 2:]]
    return kept


def _between(one: Event, other: Event) -> range:
    """The positions between two matches."""
    first, last = sorted((one[0].match.span, other[0].match.span))
    return range(first[1], last[0])


def _without_today(events: List[Event], tokens, words: Words) -> List[Event]:
    """The matches, with "tonight" as an evening alone beside a day that it is not on.  That
    day ends the clause, "at 12 tonight tomorrow", or stands in front of the two words, sv
    "på julaften i kveld klokken 21", "tomorrow at 7 tonight"."""
    def is_day(event):
        return len(event) == 1 and event[0].kind is Kind.DAY and not names_period(event)

    def touch(*row):
        return all(touches(one[0].match.span, other[0].match.span, tokens, words)
                   for one, other in zip(row, row[1:]))

    kept = []
    padded = [(), (), *events, ()]
    for first, before, event, following in zip(padded, padded[1:], padded[2:], padded[3:]):
        is_tonight = len(event) > 1 and event[0].match.construction == "daypart_ref"
        if is_tonight and (
                is_day(following) and touch(event, following)
                and phrase_end(following, tokens, words)[1]
                or is_day(before) and has(following, Kind.CLOCK)
                and touch(before, event, following) and not _share_time(before, event)
                or is_day(first) and len(before) == 1 and has(before, Kind.CLOCK)
                and touch(first, before, event) and not _share_time(first, event)):
            event = tuple(fact for fact in event if fact.kind is not Kind.DAY)
        kept.append(event)
    return kept


def _with_day_before(parted: List[Parted], tokens, words: Words) -> List[Event]:
    dated = [parted[0][1]]
    for (_, event), (rule, following) in zip(parted, parted[1:]):
        gap = tokens[event[-1].match.span[1]:following[0].match.span[0] + 1]
        parts = [fact.match for fact in dated[-1] if fact.kind is Kind.PART]
        # "tonight" is a day only for its own hours
        days = [fact for fact in dated[-1] if fact.kind is Kind.DAY
                and all(fact.match is not part for part in parts)]
        if rule == NOTHING_SHARED and not has(following, Kind.DAY) \
                and not any(is_instant(fact.match, words.spec) for fact in days) \
                and not any(token.break_before for token in gap) \
                and words.clause.isdisjoint(token.text for token in gap):
            following = (*days, *following)
        dated.append(following)
    return dated


def main_event(events: Sequence[Event], tokens: Sequence[Token],
               words: Words) -> Event:
    """The event that a reader of one time gives: the one beside a reminder word, or else
    the first that names one day or a clock.  "This evening" and "in july" yield to an event with a day and a clock ("i am
    busy this evening, let's meet tomorrow at 9"), and "in the evening" to any clock.

    The time of a thing does not count: "remind me tonight that the meeting is on
    friday at 9", "remind me tonight about the exam on friday at 9".  Nor does the
    day of the first event in another one, "remind me sunday evening about school at 8
    am", unless that event opens the text: "tomorrow evening i eat at noon".  With no word
    such as "about", the time beside "remind" counts: :func:`beside_reminder`."""
    # a noon far behind is a meal: he "צהריים"
    timed = any(fact.kind is Kind.CLOCK and not is_noon(fact) for event in events for fact in event)
    events = [event for at, event in enumerate(events)
              # "the meeting of yesterday was long, today i rest" has no other time
              if not ((timed or names_period(event)) and dates_a_noun(event, tokens, words))
              and not (_names_by_hour(event, tokens, words)
                       and any(has(other, Kind.DAY) and not names_period(other)
                               and not _is_new_time(event, other, tokens, words)
                               # "the noon alarm | this evening"
                               and not (has(other, Kind.PART) and touches(
                                   event[-1].match.span, other[0].match.span, tokens, words))
                               for other in events[at + 1:]))] or events
    return (beside_reminder(events, tokens, words)
            or _first_of_two_parts(events, tokens, words)
            or _first_that_names_a_time(events, tokens, words))


def _names_by_hour(event: Event, tokens, words: Words) -> bool:
    """Whether a clock says which thing is meant: it "la riunione delle ore 9"."""
    at = event[0].match.span[0]
    return (at > 1 and {fact.kind for fact in event} == {Kind.CLOCK}
            and tokens[at - 1].text in words.of and tokens[at - 2].text not in words.glue)


def _first_that_names_a_time(events: Sequence[Event], tokens, words: Words) -> Event:
    first = events[0]
    if not has(first, Kind.CLOCK):
        # "the exam is on friday, we meet this evening at 8"
        first = next((event for event in events
                      if has(event, Kind.CLOCK) and has(event, Kind.PART)
                      and not any(fact.is_weekday() or names_past(fact, words)
                                  for fact in event)), first)
    if has(first, Kind.CLOCK) or not has(first, Kind.PART) and (
            # "in twelve weeks" counts to a day
            first[0].match.construction == "relative_offset" or not names_period(first)):
        return first
    return next((event for before, event in zip(events, events[1:])
                 if _yields_to(first, event, before, tokens, words)), first)


def _yields_to(first: Event, event: Event, before: Event, tokens, words: Words) -> bool:
    """Whether the period or the part of the day ``first`` yields to a later event;
    ``before`` is the one in front of that."""
    own = [fact for fact in event if fact not in before]
    start, end = before[-1].match.span[1], own[0].match.span[0]
    if not has(event, Kind.CLOCK) \
            or any(token.text in words.subordinators for token in tokens[start:end]) \
            or has(first, Kind.DAY) and not names_period(first) \
            and names_topic(start, end, tokens, words):
        return False    # the time of a thing
    if names_period(first, MONTH):
        # "the summer concert starts at 6 pm", and not "in summer we start at 9"
        leads = tokens[max(first[0].match.span[0] - 1, 0):start]
        if words.on.isdisjoint(token.text for token in leads) \
                and first[0].resolution.value.contains(
                    own[0].resolution.value.start.replace(tzinfo=None)):
            return True
    return (not has(first, Kind.DAY) or has(own, Kind.DAY)
            or has(event, Kind.DAY) and is_frame(first, tokens, words))


def _first_of_two_parts(events: Sequence[Event], tokens: Sequence[Token],
                        words: Words) -> Optional[Event]:
    """What a day and its part give when "and" joins another part to them: the whole day
    for "tomorrow morning and evening", and the first part when the other one has a day of
    its own, "yesterday evening and this morning at 8"."""
    first = events[0]
    parts = [fact for event in events for fact in event if fact.kind is Kind.PART]
    days = tuple(fact for fact in first if fact.kind is Kind.DAY
                 and all(fact.match is not part.match for part in parts))
    if not days or has(first, Kind.CLOCK) or not has(first, Kind.PART):
        return None
    read = {at for part in parts for at in range(*part.match.span)}
    for event in events[1:]:
        own = [fact for fact in event if fact not in first]
        between = tokens[first[-1].match.span[1]:own[0].match.span[0]]
        if any(token.break_before for token in between):
            return None     # da "i morgen tidlig, og i aften pakker vi"
        gap = [token.text for token in between if token.index not in read]
        if not words.joins.isdisjoint(gap) and words.joins | words.glue >= set(gap):
            return first if has(own, Kind.DAY) else days if has(own, Kind.PART) else None
    return None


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
    if last is not None and last.kind is Kind.DAY:
        return Kind.DAY     # "tomorrow we meet at night at 2"
    behind_clock = (last is not None and last.kind is Kind.CLOCK
                    and touches(last.match.span, part.match.span, tokens, words))
    if behind_clock and part.part.offset and any(fact.kind is Kind.DAY for fact in before):
        return Kind.DAY     # ru "завтра в 2 ночью": that night starts after its day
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
            and not _opens_months(part, tokens, words) \
            and not sentence_ends(event[-1], part[0], tokens, text):
        return TOUCH, True
    return None


def _is_length(part: Event, tokens, words: Words) -> bool:
    """Whether counted weeks from today say how long: "for the next two weeks"."""
    start, end = part[0].match.span
    phrase = tokens[max(start - 1, 0):end]
    return part[0].match.construction in ("rel_span", "rel_period") \
        and any(token.is_number for token in phrase) and not words.lengths.isdisjoint(
            token.text for token in phrase)


def _opens_months(part: Event, tokens, words: Words) -> bool:
    """Whether another month ends a range from this one: "june | to august"."""
    end = part[-1].match.span[1]
    return names_period(part, WEEK) and len(tokens) > end + 1 \
        and tokens[end].text in words.ends and tokens[end + 1].text in words.spec.months


def _is_new_time(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether a thing moves from a clock to a part of a day, which says nothing of that
    clock: "move the meeting at 10 to | this evening", de "um 10 auf heute | nachmittag"."""
    if not has(event, Kind.CLOCK) or has(part, Kind.CLOCK) or not has(part, Kind.PART) \
            or not (has(part, Kind.DAY) or event[-1].kind is Kind.DAY):
        return False
    aim = part[0] if event[-1].kind is Kind.CLOCK else event[-1]
    start, end = aim.match.span
    return any(token.text in words.goals for token in tokens[start - 1:end - 1])


def _is_some_night(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether a night with a noun, a count or "a" in front is a thing apart from the clock
    behind the comma: fr "travail de nuit, | à 10 heures", de "eine Nacht, | um 9 Uhr"."""
    night = event[-1].match
    if event[-1].kind is not Kind.PART or has(event, Kind.DAY) or not has(part, Kind.CLOCK) \
            or not tokens[part[0].match.span[0]].break_before \
            or "DAYPART" not in night.slots \
            or not is_night(words.spec, night.slots["DAYPART"].text):
        return False
    at = night.slots["DAYPART"].index
    lead, noun = ([""] * 2 + [token.text for token in tokens[:at]])[-2:][::-1]
    return lead.isdecimal() or lead in words.articles \
        or (at == night.span[0] and lead in words.of    # es "de noche" is at night
            and noun not in words.glue | words.on | {""})


def _names_the_day_before_it(weekday: Fact, day: Fact, tokens) -> bool:
    """Whether a weekday stands directly behind "today" or "tomorrow"."""
    start = weekday.match.span[0]
    return (day.match.construction == "named_day" and day.match.span[1] == start
            and weekday.match.construction == "weekday_ref" and weekday.is_weekday()
            and "REL_MARKER" not in weekday.match.slots and not tokens[start].break_before)


def _is_in_other_year(weekday: Fact, year: Fact) -> bool:
    """Whether the coming day of a weekday is not in the year behind it."""
    return (weekday.match.construction == "weekday_ref" and weekday.is_weekday()
            and year.kind is Kind.DAY and year.match.construction == "year_ref"
            and not year.resolution.value.contains(weekday.resolution.value.start))


def _touch_rule(event: Event, part: Event, tokens, words: Words,
                text: str) -> Optional[Tuple[str, bool]]:
    """The decision by the facts of both sides and the words beside them; ``None`` when only
    the clause can decide."""
    if sentence_ends(event[-1], part[0], tokens, text):
        goes_on = not event[0].is_bound and says_only_time(part, tokens, words) and (
            _same_date(event, part) or _adds_only_new_kinds(event, part))
        return (TOUCH, True) if goes_on else (SENTENCE_END, False)
    if has(event, Kind.CLOCK) and has(part, Kind.CLOCK):
        return TWO_CLOCKS, False
    if has(event, Kind.CLOCK) and _is_length(part, tokens, words):
        return UNDECIDED, False     # "every day at 7 | for the next two weeks"
    if has(event, Kind.CLOCK) and has(part, Kind.DAY) \
            and _opens_next_range(event, part, tokens, words):
        return UNDECIDED, False
    if event[-1].is_bound and event[-1].kind is Kind.DAY and _range_opens_at(
            event[-1].match.span[1], tokens, words):
        return UNDECIDED, False     # es "de lunes [a viernes | de las 9] a las 18"
    if has(event, Kind.CLOCK) and has(part, Kind.PART) and postposition_at(
            tokens, part[-1].match.span[1], words.spec):
        return UNDECIDED, False     # hu "9 órakor ma este helyett"
    if _is_new_time(event, part, tokens, words) or _is_some_night(event, part, tokens, words):
        return UNDECIDED, False
    behind = tokens[event[-1].match.span[1]:part[0].match.span[0]]
    if has(event, Kind.DAY) and any(token.text in words.spec.distal_words for token in behind[:1]):
        return UNDECIDED, False     # fr "ce jour-là | à 15h"
    # "am 12. Jun. Samstag Abend": the stop can be a sentence end
    stop = text.startswith(".", tokens[event[-1].match.span[1] - 1].char_end)
    shares = _share_time(event, part)
    if dates_a_noun(event, tokens, words) and (has(part, Kind.DAY) or names_period(event)):
        return NEW_CLAUSE, False    # "the notes from last week | on friday at 9"
    if (weeks_with(event, part) or names_period(event)) and _opens_months(
            part, tokens, words):
        return UNDECIDED, False     # fr "chaque lundi | de juin à août", "l'année dernière | …"
    if len(event) == 1 and _names_the_day_before_it(part[0], event[0], tokens):
        return TOUCH, True      # ruling 15: "today friday", said on another day, is no day
    if len(event) == 1 and _is_in_other_year(event[0], part[0]):
        return NOTHING_SHARED, False    # "monday | 2027", said in 2026
    beside = touches(event[-1].match.span, part[0].match.span, tokens, words)
    for day, period in ((event, part), (part, event)):
        if len(day) > 1 and weeks_with(day, period) and (shares or not weeks_with(day, day)) \
                and (beside or period is part):
            # "friday evening in october", and not "friday evening winter market"
            joins = beside and (not is_governed(event, part, tokens, words) if period is event
                                else phrase_end(period, tokens, words)[1])
            return (TOUCH, True) if joins else (UNDECIDED, False)
        if has(day, Kind.CLOCK) and names_period(period, YEAR):
            return UNDECIDED, False     # "at 8 the 80s party starts"
    if event[-1].kind is part[0].kind is Kind.DAY \
            and touches(event[-1].match.span, part[0].match.span, tokens, words) and (
                any(is_instant(fact.match, words.spec) for fact in (event[-1], part[0]))
                or counts_days(event[-1].match, words.spec) and part[0].is_weekday()
                and len(event) == len(part) == 1 and phrase_end(part, tokens, words)[1]):
        return TOUCH, True      # "tomorrow in an hour", "in two days on monday": no such day
    if _is_another_weekday(event, part) or _opens_range(event, part, tokens, words) \
            or any(is_instant(fact.match, words.spec) for fact in (*event, *part)) \
            and not all(fact.kind is Kind.DAY for fact in (*event, *part)):
        return NOTHING_SHARED, False
    closes = phrase_end(part, tokens, words)[1]
    if not closes and _is_this_part_apart(event, part, tokens, words):
        return NOTHING_SHARED, False
    between = {token.text
               for token in tokens[event[-1].match.span[1]:part[0].match.span[0]]}
    # "tomorrow next monday" is no one day
    marked = "REL_MARKER" in part[0].match.slots
    one_date = labels(event, part, tokens, words) and (shares or not (stop or marked)) \
        or (has(part, Kind.CLOCK) or closes) and _same_date(event, part) \
        and between <= words.glue | words.articles      # "dentist on june 12, at 9 on friday"
    if event[-1].match.construction == "relative_offset" and shares and not marked \
            and between <= (words.glue | words.on | words.articles) - words.ends \
            and (any(fact.is_written_date() for fact in part)
                 or part[0].is_weekday() and closes):
        return TOUCH, True      # "in a week, friday july 7", "in a week, on friday"
    if one_date and not opens_clause(event, part, tokens, words) \
            or touches((0, end_before(event, part, tokens, words)),
                       part[0].match.span, tokens, words) and (
                shares or _contradicts_own_part(event, part)
                # es "a las 7 mañana | esta noche salgo"
                and (closes or not has(part, Kind.DAY))):
        return TOUCH, True
    return None if shares else (NOTHING_SHARED, False)


def _is_this_part_apart(event: Event, part: Event, tokens, words: Words) -> bool:
    """sv "klockan 9 i morgon | i natt jobbar jag", "tomorrow at 9 | this evening i cook"."""
    return (has(event, Kind.CLOCK) and _says_this(part, tokens, words)
            and (event[-1].kind is Kind.DAY or any(
                fact.kind is Kind.DAY
                and not fact.resolution.value.contains(part[0].resolution.value.start)
                for fact in event)))


def _times_a_thing(event: Event, phrase: Event, unread: Sequence[str], tokens,
                   words: Words) -> bool:
    """Whether a clock with no "at" stands before the one word that the day is for: "a nine
    am | meeting on | wednesday", es "tres de la tarde | reunión | mañana"."""
    small = words.on | words.date_leads | words.glue
    thing, *behind = unread or ("",)
    return ({fact.kind for fact in event} == {Kind.CLOCK}
            and {fact.kind for fact in phrase} == {Kind.DAY} and not names_period(phrase)
            and tokens[event[0].match.span[0]].text not in words.spec.connectors.get("at", ())
            and thing and thing not in small | words.ends | words.topics and small >= set(behind))


def _through_whole_weeks(event: Event, phrase: Event, unread: Sequence[str],
                         words: Words) -> bool:
    """Whether only a whole unit of time stands between a clock and its month: pt "às dez da
    manhã | a semana toda | no mês de abril"."""
    said = set(unread) - words.glue - words.articles - words.on - words.date_leads
    units = said & words.spec.units.keys()
    return (names_period(phrase, WEEK) and not has(event, Kind.DAY)
            and bool(units) and said <= units | words.whole)


def _is_joined(phrase: Event, gap: Gap, unread: Sequence[str], words: Words) -> bool:
    """Whether a word opens the clause of the phrase: "mum arrives on sunday and we eat at
    7", "tomorrow we eat out and at 9 we watch a film"; not "tomorrow dinner with mum and
    dad at 8".  ``unread`` has the unread words in front of it."""
    marks = gap.words
    if phrase[0].kind is Kind.PART and unread and unread[-1] not in unread[:-1]:
        # da "om" is "whether", and "in" in front of a part of the day: "om vi spiser om
        # aftenen" has both
        marks = marks - ({unread[-1]} & words.subordinators)
    return not (words.clause.isdisjoint(marks)
                and words.joins.isdisjoint((gap.lead, *unread[:1])))


def _clause_rule(event: Event, phrase: Event, tokens, words: Words,
                 text: str) -> Tuple[str, bool]:
    """G5 to G7, for two phrases that share a time and do not touch."""
    decided = _touch_rule(event, phrase, tokens, words, text)
    if decided is not None:
        return decided
    gap = gap_between(event, phrase, tokens, words)
    unbroken = not (gap.breaks_at_end or gap.breaks_at_phrase or gap.breaks_between)
    if event[-1].kind is Kind.DAY and unbroken \
            and gap.words <= words.glue | words.spec.meridiems.keys():
        return TOUCH, True      # ru "со вчерашнего | вечера | в шесть вечера"
    if event[0].is_bound and event[0].kind is Kind.DAY and not gap.at_end \
            and words.glue.issuperset(t.text for t in tokens[:event[0].match.span[0]]):
        return UNDECIDED, False     # "until friday | we eat in the evening at 8"
    if _repeats_day_number(event, phrase) and words.clause.isdisjoint(gap.words):
        return FILLS_KIND, True
    frame = is_frame(event, tokens, words)
    closing, ends_text = phrase_end(phrase, tokens, words)
    # "at 9 am, tuesday from 2 offices", it "alle 14:00, domani e alle 9:00 giovedì"
    day_ends = ends_text or not (has(phrase, Kind.CLOCK) or has(phrase, Kind.PART)) \
        and tokens[closing].text in words.joins | words.opens | words.between
    # "party on saturday, 8 pm at tom's place", but not "exam tomorrow at 9, in the
    # evening we celebrate"
    clock_beside = gap.at_end and has(phrase, Kind.CLOCK)
    between = tokens[event[-1].match.span[1]:phrase[0].match.span[0]]
    read = {at for fact in event for at in fact.resolution.consumed}
    unread = [token.text for token in between if token.index not in read]
    if _is_joined(phrase, gap, unread, words) \
            or gap.breaks_at_phrase and not (day_ends or frame or clock_beside):
        return NEW_CLAUSE, False

    if has(event, Kind.CLOCK) and any(
            number.is_number and number.index not in read and word.text in words.ends
            for number, word in zip(between, between[1:])):
        return UNDECIDED, False     # es "a las 8 15 al 20 de mayo"
    if is_governed(event, phrase, tokens, words):
        return UNDECIDED, False
    if gap.lead in words.opens - words.glue:
        # de "morgen ab 9 uhr", and not "jeden tag um 9 ab montag"
        opens = _opens_at(event, phrase, gap, tokens, words) and all(
            part.part.opens_at(clock.times[0].hour) for clock in phrase
            for part in event if part.kind is Kind.PART)    # not "heute abend | ab 1 uhr"
        return (FILLS_KIND if opens else UNDECIDED), opens

    if unbroken and (_times_a_thing(event, phrase, unread, tokens, words)
                     or _through_whole_weeks(event, phrase, unread, words)):
        return FILLS_KIND, True

    # "the class in the evening is moved to friday at 9": a day with its clock is complete
    if not gap.at_end and (
            has(phrase, Kind.DAY) and has(phrase, Kind.CLOCK)
            or has(event, Kind.DAY) and has(event, Kind.CLOCK)
            and not stands_behind_a_place(event, phrase, tokens, words)):
        return UNDECIDED, False
    if has(event, Kind.CLOCK) and has(phrase, Kind.PART) and not times_the_clock(
            event, phrase, gap, tokens, words) \
            or has(phrase, Kind.CLOCK) and phrase[0].kind is Kind.PART and (
                not (frame or gap.at_end) or any(names_past(fact, words) for fact in event)):
        return UNDECIDED, False

    # "on friday, at 9 we meet"; not "at 8 we watch the morning show"
    closes = day_ends or clock_beside or tokens[closing].text in (
        words.tails | words.joins | words.ends) \
        or frame and gap.at_end
    # a clock can bring a part of the day of its own: de "Freitag Nacht, morgens um 2"
    kinds = {fact.kind for fact in phrase}
    topic = names_topic(event[-1].match.span[1], phrase[0].match.span[0], tokens, words)
    if gap.lead in words.operators \
            or not (closes or unbroken and has(phrase, Kind.CLOCK)) \
            or any(kind is not Kind.PART and has(event, kind) for kind in kinds) \
            and not _names_today_twice(event, phrase) \
            or not _in_named_time(event, phrase, topic):
        return UNDECIDED, False
    of_thing = _is_of_the_topic(event, phrase, tokens, topic, words) \
        or has(event, Kind.CLOCK) and not has(phrase, Kind.PART) \
        and tells_content(event[-1].match.span[1], phrase[0].match.span[0], tokens, words)
    joins = _in_one_clause(event, phrase, gap, frame, of_thing)
    return (FILLS_KIND if joins else UNDECIDED), joins


def _in_one_clause(event: Event, phrase: Event, gap: Gap, frame: bool,
                   of_thing: bool) -> bool:
    """Whether the punctuation between two phrases leaves them in one clause.  The time
    ``of_thing`` belongs to a thing, and not to the event."""
    one_clause = not gap.breaks_between and (
        gap.at_end or frame or not gap.breaks_at_end)
    if one_clause and not of_thing and not names_period(event + phrase):
        return True
    # "we have guests tomorrow, wake me at 7"
    return (gap.breaks_at_end and not gap.breaks_between
            and (gap.at_end or not gap.breaks_at_phrase)
            and has(phrase, Kind.CLOCK) and not names_period(event))


def is_governed(event: Event, phrase: Event, tokens, words: Words) -> bool:
    """Whether a word makes the day a bound or leaves it out: "until friday we eat in the
    evening at 8", "monday to friday we open at 9".  A word such as
    "by" can also say for which day: ru "к завтрашней встрече на семь утра"."""
    if not all(fact.kind is Kind.DAY for fact in event):
        return False
    at = event[0].match.span[0] - 1
    while at >= 0 and tokens[at].text in words.glue - words.governs - words.ends:
        at -= 1
    if postposition_at(tokens, event[-1].match.span[1], words.spec):
        return True     # hu "péntek helyett"
    # de "von freitag an", bg "след петък", nl "tot en met vrijdag": with no noun in front,
    # it governs the day
    start = end = event[0].match.span[0]
    while start and (start == end or not tokens[start].break_before):
        start -= 1
    in_part = phrase[0].kind is Kind.PART or "MERIDIEM" in phrase[0].match.slots
    if in_part and " ".join(
            token.text for token in tokens[start:end]) in words.opens | words.for_day | words.ends:
        return True
    return at >= 0 and (
        tokens[at].text in words.governs
        # nn "flyttar vi til i dag, kvart på tre" has a new time, and no end of a range
        and not (at > 0 and tokens[at].text in words.goals and not (
            tokens[at - 1].is_number or words.is_day(tokens[at - 1])
            or words.spec.units.get(tokens[at - 1].text) == "day"))
        and (phrase[0].kind is Kind.PART or tokens[at].text not in words.for_day)
        or at > 0 and tokens[at].text in words.ends and words.is_day(tokens[at - 1]))


def _opens_at(event: Event, phrase: Event, gap: Gap, tokens, words: Words) -> bool:
    """Whether "from" opens the hours of one day: hr "u petak od 20 sati".  With an end
    behind it, it is a range.  "Today from 9" can be either half of the day."""
    start, end = event[-1].match.span[1], phrase[-1].match.span[1]
    today = not has(event, Kind.PART) and any(
        len(fact.times) > 1 and not tokens[fact.match.span[0]].text.startswith("0")
        for fact in phrase) and any(
        words.spec.named_days.get(tokens[fact.match.span[0]].text) == 0 for fact in event)
    return (not today and not has(event, Kind.CLOCK) and not names_period(event)
            and {fact.kind for fact in phrase} == {Kind.CLOCK}
            and gap.words <= words.opens | words.glue
            and not any(token.break_before for token in tokens[start:end])
            and words.ends.isdisjoint(token.text for token in tokens[end:end + 1]))


def _opens_next_range(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether the day has a range of hours behind it, and the clock in front has a day or
    stands apart: "friday from 9 to 11 | tomorrow from 14:00 to 16:00", "at 9, | tuesday
    from 2 to 4"; not "from 9 to 11 tuesday | from 2 to 4 friday"."""
    at, apart = part[-1].match.span[1], any(token.break_before for token in tokens[
        event[-1].match.span[1]:part[0].match.span[0] + 1])
    return (_range_opens_at(at, tokens, words) and (apart or not tokens[at].break_before)
            and (apart or _has_day_in_front(event, tokens, words)))


def _range_opens_at(at: int, tokens, words: Words) -> bool:
    """Whether a range of hours starts at a position: "from 9 to 11"."""
    if at == len(tokens) or tokens[at].text not in words.opens | words.between:
        return False
    ends = words.joins if tokens[at].text in words.between else words.clock_ends
    while at < len(tokens) and tokens[at].text in words.opens | words.between | words.glue:
        at += 1
    if at == len(tokens) or not (tokens[at].is_number or tokens[at].text[0].isdigit()):
        return False
    of_a_clock = words.glue | words.hours | words.spec.meridiems.keys() | words.spec.dayparts.keys()
    for token in tokens[at + 1:]:
        if token.break_before or token.text in ends:
            return not token.break_before
        if not token.is_number and token.text not in of_a_clock:
            return False
    return False


def _has_day_in_front(event: Event, tokens, words: Words) -> bool:
    """Whether a day stands in front of the range that the clock ends: "friday | from 9 to
    11"."""
    for at in range(event[0].match.span[0], 0, -1):
        if tokens[at].text in words.opens and words.is_day(tokens[at - 1]):
            return True
        if tokens[at].break_before:
            return False
    return False


def _is_of_the_topic(event: Event, phrase: Event, tokens, topic: bool, words: Words) -> bool:
    """Whether the time behind "about" is that of the thing.  Behind a clock, a day is in
    every sentence: "email the team at 4 pm about the trip on friday".  A day behind "of" is
    only in a reminder: fr "rappelle-moi à 7h45 le rapport de vendredi", and not es "nos vemos
    a las 19:00 en la reunión del viernes".  A part of the day is not when something to do
    stands there: pt "lembra-me às 9 de ligar à mãe esta noite", but "remind me at 9 about
    the party tonight"."""
    start, end = event[-1].match.span[1], phrase[0].match.span[0]
    said = {token.text for token in tokens[start:end]}
    remembers = has(event, Kind.CLOCK) and has(phrase, Kind.DAY) and start < end \
        and tokens[end - 1].text in words.of and is_reminder(start, tokens, words)
    if has(event, Kind.CLOCK) and not has(phrase, Kind.PART):
        return topic or remembers or not words.about.isdisjoint(said)
    if has(event, Kind.CLOCK):
        # ro "la 9 de concertul de | vineri seara"
        return remembers or topic and words.deeds.isdisjoint(said)
    return topic and any(fact.kind is not Kind.CLOCK for fact in phrase)


def _is_another_weekday(event: Event, part: Event) -> bool:
    """Whether the weekday behind a day number is not that of its next day: pt "o dia 20,
    terça".  "Friday the 13th" waits for a friday."""
    pair = one_day_each(event, part)
    return (pair is not None and pair[0].days.day is not None
            and pair[0].days.month is None and pair[1].is_weekday()
            and len({day.resolution.value.start.weekday() for day in pair}) == 2)


def _repeats_day_number(event: Event, phrase: Event) -> bool:
    """Whether the phrase names the day of the event once more, by its number, with a
    clock: fr "à noël on se voit le 25 à 20h".  In a month the number names the day: es "en
    julio tengo dentista el 24 a las 9"."""
    pair = one_day_each(event, phrase)
    if pair is None or has(event, Kind.CLOCK) or not has(phrase, Kind.CLOCK) \
            or pair[1].days.day is None or pair[1].days.month is not None:
        return False
    day = pair[0].days
    return bool(day.spans or day.month) and not names_period(event, MONTH) \
        and _share_time(pair)


def _opens_range(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether two days are the ends of a range: fr "la réunion de demain à lundi", it "da
    venerdì alla fine del mese".  In a period the word is "at": it "quest'anno a pasqua"."""
    return (has(event, Kind.DAY) and not names_period(event) and has(part, Kind.DAY)
            and any(token.text in words.ends for token in
                    tokens[event[-1].match.span[1]:part[0].match.span[0] + 1]))


def _share_time(*sides: Sequence[Fact]) -> bool:
    """Whether one time obeys every fact.  A weekday has to fit the date of the other
    side, but not the one of its own: "friday, july 13 at 9" has a clock on july 13.
    The repeating days are counted from the day of the first fact."""
    sides = [distinct(side) for side in sides]
    event = [fact for side in sides for fact in side]
    if {fact.kind for fact in event} == {Kind.DAY, Kind.CLOCK} and len(event) == 2 \
            and any(fact.days.spans or fact.is_weekday() for fact in event if fact.days):
        return True     # each hour is on each day
    if len({fact.resolution.value.start for fact in event
            if fact.kind is Kind.DAY and fact.match.construction == "named_day"}) > 1:
        return False    # "today | tomorrow", also after midnight
    start = event[0].resolution.value.start
    own = [fact for side in sides if len(sides) > 1
           for fact in misfit_weekdays(side, side[0].resolution.value.start)]
    event = [fact for fact in event if fact not in own]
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
    """Whether the days of two sentences are one day: "dentist on june 12. at 9 on
    friday", when june 12 is a friday."""
    pair = one_day_each(event, part)
    return (pair is not None
            and not (has(event, Kind.CLOCK) and has(part, Kind.CLOCK))
            # not "we are away in july. On friday at 9"
            and all(is_single_day(day.resolution.value) for day in pair)
            and _share_time(pair))


def _names_today_twice(event: Event, phrase: Event) -> bool:
    """Whether two words name one day: pt "hoje na cidade esta noite"."""
    pair = one_day_each(event, phrase)
    return pair is not None and pair[0].days.spans == pair[1].days.spans != ()


def _adds_only_new_kinds(event: Event, part: Event) -> bool:
    """Whether a sentence gives what the one before it leaves open: "friday! 10 am?"."""
    return ({fact.kind for fact in event}.isdisjoint(fact.kind for fact in part)
            and not names_period(event) and not names_period(part)
            and _share_time(event, part))


def _says_this(part: Event, tokens, words: Words) -> bool:
    """Whether "this" leads a part of the day: sv "i natt"."""
    at = part[0].match.slots["DAYPART"].index if "DAYPART" in part[0].match.slots else 0
    return at > 0 and tokens[at - 1].text in words.spec.connectors.get("thisdeixis", ())


def _contradicts_own_part(event: Event, part: Event) -> bool:
    """A clock and the part of the day beside it that does not hold it: "15:00 in
    the morning" is one event with no time (ruling 20)."""
    if len(event) == 1 and has(part, Kind.DAY) and (
            event[0].match.slots.keys() & {"LANDMARK", "MERIDIEM"}):
        return False    # es "la alarma del mediodía | esta noche" are two times
    beside = [fact for fact in event if fact.match is event[-1].match]
    pair = [fact for fact in (*beside, *part) if fact.kind is not Kind.DAY]
    return has(pair, Kind.CLOCK) and has(pair, Kind.PART) and not _share_time(pair)
