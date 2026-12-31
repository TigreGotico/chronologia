"""Which facts of a text belong to one event: the only place that decides it."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import FrozenSet, List, NamedTuple, Optional, Sequence, Tuple

from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import DaySet, Fact, Kind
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

_ONE_EVENT = frozenset({TOUCH, FILLS_KIND})
#: connector keys that join two references
_SEPARATORS = frozenset({"and", "or", "to", "from", "between", "until",
                         "since", "with"})
#: connector keys whose words are no function word between a day and its clock
_NO_GLUE = _SEPARATORS | {"length_noun", "night_phrase", "recur_part_of_day"}
#: connector keys of a range or a limit: the word before a fact is its operator
_OPERATORS = ("to", "until", "since", "between")
#: written dates that a weekday beside them labels
_DATES = frozenset({
    "calendar_date", "month_day_ref", "iso_date", "numeric_date",
    "numeric_day_month", "spoken_numeric_date", "reckoned_date",
    "nongregorian_date"})
#: the longest span that names one day
_ONE_DAY = timedelta(hours=36)
#: most words between a day and its clock that the composer joins
_COMPOSER_GAP = 16


class _Words(NamedTuple):
    """The function words of a language, by what they do between two facts."""
    glue: FrozenSet[str]
    joins: FrozenSet[str]       # and, or
    clause: FrozenSet[str]      # but, that, because
    operators: FrozenSet[str]   # to, until, except
    topics: FrozenSet[str]      # about: the day behind it belongs to a thing
    tails: FrozenSet[str]       # in, with: the clause goes on behind a clock
    separators: FrozenSet[str]


def split_events(facts: Sequence[Fact], tokens: Sequence[Token], spec: LangSpec,
                 text: str) -> Tuple[List[Event], List[str]]:
    """The events in text order, and the rule that decided each boundary between
    two neighbouring matches: ``rules[n]`` stands between matches ``n`` and
    ``n + 1``.

    An event that shares no time with the one before it and names no day has the
    day fact of that one too: "tomorrow evening i eat at noon", "tomorrow morning
    or evening".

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
    words = _words(spec)
    tokens = _without_short_stops(tokens, facts, spec, text)
    rules: List[Optional[str]] = [None] * (len(events) - 1)
    for decide in (_date_rule, _touch_rule, _clause_rule):
        events, decided = _join(
            events, lambda event, part: decide(event, part, tokens, words, text))
        left = iter(decided)
        rules = [rule if rule == TOUCH else next(left) for rule in rules]
    return _with_day_before(events, rules), rules


def _with_day_before(events: List[Event], rules: Sequence[str]) -> List[Event]:
    dated, matches = events[:1], 0
    for event, following in zip(events, events[1:]):
        matches += len({id(fact.match) for fact in event})
        if rules[matches - 1] == NOTHING_SHARED and not _has(following, Kind.DAY):
            following = (*(fact for fact in dated[-1] if fact.kind is Kind.DAY), *following)
        dated.append(following)
    return dated


def part_belongs_to(part: Fact, event: Event, tokens: Sequence[Token],
                    spec: LangSpec) -> Kind:
    """Whether the word ``part`` of an event with a day and a clock belongs to
    the ``DAY`` ("at 2 friday night" is Saturday 02:00) or to the ``CLOCK``
    ("friday at 2 at night" is Friday 02:00), by ruling 40."""
    words = _words(spec)
    days = [fact for fact in event if fact.kind is Kind.DAY]
    if any(day.match is part.match for day in days):
        return Kind.DAY
    before = [fact for fact in event if fact.match.span[1] <= part.match.span[0]]
    last = max(before, key=lambda fact: fact.match.span, default=None)
    behind_clock = (last is not None and last.kind is Kind.CLOCK
                    and _touches(last, part, tokens, words))
    # "at 2 in the night of friday"; sv "i" is both "of" and "in"
    of = spec.connectors.get("of", frozenset()).difference(
        *(spec.connectors.get(key, ()) for key in ("on", "in", "at")))
    for day in days:
        first, second = sorted((day, part), key=lambda fact: fact.match.span)
        gap = tokens[first.match.span[1]:second.match.span[0]]
        if _touches(first, second, tokens, words) and (
                not behind_clock
                or first is part and any(token.text in of for token in gap)):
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


def _date_rule(event: Event, part: Event, tokens, words: _Words,
               text: str) -> Optional[Tuple[str, bool]]:
    """G3 for a weekday and the date behind it: they bind before "june 5, monday"
    does in "june 5, monday june 8"."""
    if _labels(event, part, tokens, words) and part[0].match.construction in _DATES \
            and not _sentence_ends(event[-1], part[0], tokens, text):
        return TOUCH, True
    return None


def _touch_rule(event: Event, part: Event, tokens, words: _Words,
                text: str) -> Optional[Tuple[str, bool]]:
    """G1 to G4, or ``None`` when only the clause can decide."""
    if _sentence_ends(event[-1], part[0], tokens, text):
        return SENTENCE_END, False
    if _has(event, Kind.CLOCK) and _has(part, Kind.CLOCK):
        return TWO_CLOCKS, False
    # "am 12. Jun. Samstag Abend": the stop can be a sentence end, so the date
    # is the one that it names alone, and a weekday that is not its own is no label
    stop = text.startswith(".", tokens[event[-1].match.span[1] - 1].char_end)
    shares = _shares_time((*map(_as_said_alone, event), *part) if stop else event + part)
    if _labels(event, part, tokens, words) and (shares or not stop) \
            or _touches(event[-1], part[0], tokens, words) and (
                shares or _contradicts_own_part(event, part)):
        return TOUCH, True
    return None if shares else (NOTHING_SHARED, False)


def _clause_rule(event: Event, phrase: Event, tokens, words: _Words,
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
    # "on friday, at 9 we meet"; not "monday he said at 3 he left"
    closes = ends_text or tokens[closing].text in words.tails or frame and opening == end
    new_kinds = {fact.kind for fact in event}.isdisjoint(fact.kind for fact in phrase)
    about_a_thing = not _has(phrase, Kind.CLOCK) and not words.topics.isdisjoint(gap)
    if one_clause and closes and new_kinds and not about_a_thing \
            and lead not in words.operators and not _names_period(event + phrase):
        return FILLS_KIND, True
    # "we have guests tomorrow, wake me at 7"
    return UNDECIDED, (
        breaks == [end] and closes and new_kinds and _has(phrase, Kind.CLOCK)
        and len(gap) <= _COMPOSER_GAP and words.separators.isdisjoint(gap)
        and not _names_period(event))


def _words(spec: LangSpec) -> _Words:
    def of(*keys):
        return frozenset().union(*(spec.connectors.get(key, ()) for key in keys))

    glue = of(*(key for key in spec.connectors if key not in _NO_GLUE))
    return _Words(
        glue=glue,
        joins=of("and", "or") - glue,
        clause=spec.contrast_words | spec.subordinators,
        operators=(of(*_OPERATORS) | spec.exclusion_triggers) - glue,
        topics=spec.request_topics,
        tails=spec.clock_tails | spec.place_leads | of("on", "in", "at") - of(
            "article", "clause_opener"),
        separators=of(*_SEPARATORS) - glue)


def _has(event: Event, kind: Kind) -> bool:
    return any(fact.kind is kind for fact in event)


def _shares_time(event: Event) -> bool:
    """Whether one time obeys every fact.  The day from which the repeating days
    are counted does not matter, so it is that of the first fact."""
    repeating = [(fact.days.weekday, fact.days.month, fact.days.day)
                 for fact in event if fact.kind is Kind.DAY and not fact.days.spans]
    # a friday is no monday: solve() would look for one in each week of 11 years
    if any(len(set(said) - {None}) > 1 for said in zip(*repeating)):
        return False
    return next(solve(event, event[0].resolution.value.start), None) is not None


def _as_said_alone(fact: Fact) -> Fact:
    if fact.kind is not Kind.DAY:
        return fact
    return replace(fact, days=DaySet((fact.resolution.value,)))


def _without_short_stops(tokens: Sequence[Token], facts: Sequence[Fact], spec: LangSpec,
                         text: str) -> List[Token]:
    """The tokens, with no break at the stop of an abbreviation: "tomorrow ca. 9
    pm", "12 jun. at 9"."""
    ends = {fact.match.span[1] for fact in facts}
    kept = list(tokens[:1])
    for at, (before, token) in enumerate(zip(tokens, tokens[1:]), 1):
        if token.sentence_break_before \
                and text[before.char_end:token.char_start].strip() == "." \
                and (before.text + "." in spec.connectors.get("abbreviation", ())
                     or at in ends and _is_short_name(before.text, spec)):
            token = replace(token, break_before=False, sentence_break_before=False)
        kept.append(token)
    return kept


def _is_short_name(word: str, spec: LangSpec) -> bool:
    """Whether ``word`` is a short form in the table of the weekdays or the months."""
    if word in spec.weekdays:
        return word not in spec.weekday_full
    return word in spec.months and len(word) < 5 and any(
        name != word and name.startswith(word) and month == spec.months[word]
        for name, month in spec.months.items())


def _sentence_ends(last: Fact, first: Fact, tokens, text: str) -> bool:
    end = last.match.span[1]
    ends = [at for at in range(end, first.match.span[0] + 1)
            if tokens[at].sentence_break_before]
    # de "am Freitag dem 13. um 9": the stop is of the ordinal, and its token holds it
    if ends[:1] == [end] and last.kind is Kind.DAY and tokens[end - 1].ordinal \
            and not text[tokens[end - 1].char_end:tokens[end].char_start].strip():
        ends = ends[1:]
    return bool(ends)


def _touches(last: Fact, first: Fact, tokens, words: _Words) -> bool:
    """Only function words stand between the two facts, and no punctuation."""
    end, start = last.match.span[1], first.match.span[0]
    return (all(token.text in words.glue for token in tokens[end:start])
            and not any(token.break_before for token in tokens[end:start + 1]))


def _labels(event: Event, part: Event, tokens, words: _Words) -> bool:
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


def _contradicts_own_part(event: Event, part: Event) -> bool:
    """A clock and the part of the day beside it that does not hold it: "15:00 in
    the morning" is one event with no time (ruling 20)."""
    beside = [fact for fact in event if fact.match is event[-1].match]
    pair = [fact for fact in (*beside, *part) if fact.kind is not Kind.DAY]
    return _has(pair, Kind.CLOCK) and _has(pair, Kind.PART) and not _shares_time(pair)


def _is_frame(event: Event, tokens, words: _Words) -> bool:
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
