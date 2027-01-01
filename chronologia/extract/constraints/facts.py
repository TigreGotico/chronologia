"""What each match of a text allows."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.clocks import (THIS_PART, clock_facts,
                                                     counts_next_word,
                                                     four_digit_clock,
                                                     is_other_count, noon_as_part)
from chronologia.extract.constraints.days import (day_numbers, day_set, on_date,
                                                  weekday_facts)
from chronologia.extract.constraints.parts import is_night, part_facts
from chronologia.extract.constraints.values import DAY_BREAK, DaySet, Fact, Kind
from chronologia.extract.constraints.words import is_repeated, touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import Resolver

#: constructions that name a time of the day and no day
_CLOCKS = frozenset({"clock_time", "military_time", THIS_PART, "subdivision_time"})


def facts_of(resolved: Sequence[Tuple[Match, Resolution]], spec: LangSpec,
             tokens: Sequence[Token], anchor: datetime,
             text: Optional[str] = None) -> List[Fact]:
    """The facts of every match, in the order of the text.

    "Tonight" gives two facts with the same ``match``, a day and a part of the day.  "Next
    week" and "in an hour" are a day fact that holds its span as it is.  A part of the day
    is a word of the DAY; the caller takes :meth:`PartOfDay.on_the_date` where it is not.
    """
    facts: List[Fact] = []
    resolved = _holidays_of_years(resolved, spec, tokens)
    for match, resolution in sorted(resolved, key=lambda pair: pair[0].span):
        if match.construction in _CLOCKS:
            others = [other for other, _ in resolved if other is not match]
            if not counts_next_word(match, spec, tokens, others) \
                    and not (others and is_other_count(match, spec, tokens, text, others)):
                facts += clock_facts(match, resolution, spec, tokens, anchor, text, others)
        elif match.construction == "daypart_ref":
            facts += part_facts(match, resolution, spec, anchor)
        elif match.construction == "year_ref" and len(resolved) > 1 and match.span[0] \
                and tokens[match.span[0] - 1].text in spec.connectors.get("at", ()):
            facts += four_digit_clock(match, resolution, anchor)
        elif match.construction == "year_ref" and not match.span[0] and len(resolved) == 2 \
                and any(other.construction == "weekday_ref" for other, _ in resolved):
            continue    # no year of a weekday: "1500 on friday"
        elif match.construction == "rel_period" and is_repeated(match, tokens, spec) \
                and any(other.construction in _CLOCKS for other, _ in resolved):
            continue    # fr "à midi chaque jour cette semaine" is not today
        else:
            days = day_set(match, resolution, spec, anchor)
            if anchor.hour < DAY_BREAK and _is_today_of_a_night(match, resolved, spec):
                days = DaySet((*days.spans, on_date(resolution.value.start, -1)))
            fact = Fact(Kind.DAY, match, resolution, days=days)
            facts += (weekday_facts(fact, resolved, spec, tokens)
                      if match.construction == "weekday_ref" else [fact])
    facts = noon_as_part(facts, spec, tokens)
    return facts + day_numbers(facts, resolved, spec, tokens, anchor, text)


def _holidays_of_years(resolved: Sequence[Tuple[Match, Resolution]], spec: LangSpec,
                       tokens: Sequence[Token]) -> List[Tuple[Match, Resolution]]:
    """The matches, with a holiday and the year beside it as one date: pt "25 de abril de
    1974", "this year at christmas".  Words can part them where the sentence has one of each."""
    pairs = sorted(resolved, key=lambda pair: pair[0].span)
    holidays = [pair for pair in pairs if pair[0].construction == "holiday_ref"
                and pair[0].slots.keys().isdisjoint(("YEAR", "REL_MARKER"))]
    years = [pair for pair in pairs if pair[0].construction != "holiday_ref"
             and _is_whole_year(pair[1].value)]
    for holiday, res in holidays:
        for year, whole in years:
            first, second = sorted((holiday.span, year.span))
            if not (first == holiday.span and touches(first, second, tokens, words_of(spec))
                    or len(holidays) == len(years) == 1 and not any(
                        token.sentence_break_before
                        for token in tokens[first[1]:second[0] + 1])):
                continue
            dated = Resolver(spec).holiday_in_year(
                holiday, whole.value.start.year, sorted({*whole.consumed, *res.consumed}))
            if dated is not None:
                pairs = [(match, dated if match is holiday else other)
                         for match, other in pairs if match is not year]
                break
    return pairs


def _is_whole_year(span: DateSpan) -> bool:
    start = AstroDate(span.start.year, 1, 1)
    return (span.start, span.end) == (start, civil_add(start, years=1))


def _is_today_of_a_night(match: Match, resolved: Sequence[Tuple[Match, Resolution]],
                         spec: LangSpec) -> bool:
    """Whether ``match`` is the "today" of de "heute Nacht", ru "сегодня ночью": just
    after midnight it is also the night that is running, as "tonight" is (ruling 40)."""
    return (match.construction == "named_day"
            and spec.named_days[match.slots["DAY_WORD"].text] == 0
            and any(other.construction == "daypart_ref" and other.span[0] == match.span[1]
                    and is_night(spec, other.slots["DAYPART"].text)
                    for other, _ in resolved))
