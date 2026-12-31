"""Read the facts of each match as one event with one time."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import List, Optional, Sequence, Set, Tuple

from chronologia.extract.constraints.choose import rank
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.groups import part_belongs_to, split_events
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import Fact, Kind, Solution
from chronologia.extract.constraints.words import without_short_stops, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token

#: the days whose night follows their evening; "tonight" is its own day
_NIGHT_AFTER = frozenset({"named_day", "weekday_ref", "daypart_ref"})

Pairs = Sequence[Tuple[Match, Resolution]]


def compose(resolved: Pairs, spec: LangSpec, tokens: Sequence[Token],
            anchor: datetime, text: str
            ) -> Tuple[Optional[Resolution], Set[int], Optional[Match]]:
    """The main event of a text, as ``(resolution, positions of the function words that
    it takes, representative match)``: the first with a clock, or the first.

    A main event whose facts contradict each other refuses the whole text: "15:00
    in the morning" (ruling 20).
    """
    facts = facts_of(resolved, spec, tokens, anchor, text)
    tokens = without_short_stops(tokens, facts, spec, text)
    events, _ = split_events(facts, tokens, spec, text)
    main = next((event for event in events
                 if any(fact.kind is Kind.CLOCK for fact in event)), events[0])
    event = with_clock_parts(main, tokens, spec)
    ranked = rank(solve(event, anchor), event, anchor, spec)
    if not ranked:
        return None, set(), None
    solution, _ = ranked[0]
    consumed = {i for fact in solution.used for i in fact.resolution.consumed}
    representative = min(solution.used, key=lambda fact: fact.kind.value)
    return (Resolution(solution.span, tuple(sorted(consumed))),
            _joining_words(solution, tokens, spec) - consumed,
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
            and (dated or _has_day_and_clock(event)
                 and part_belongs_to(fact, event, tokens, spec) is Kind.CLOCK) else fact
            for fact in event]


def _has_day_and_clock(event: Sequence[Fact]) -> bool:
    return {Kind.DAY, Kind.CLOCK} <= {fact.kind for fact in event}


def _joining_words(solution: Solution, tokens: Sequence[Token],
                   spec: LangSpec) -> Set[int]:
    """The function words between two facts of one reading, and the article in front
    of it: "the morning of friday".  A gap with another word keeps them all."""
    spans = sorted({fact.match.span for fact in solution.used})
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
