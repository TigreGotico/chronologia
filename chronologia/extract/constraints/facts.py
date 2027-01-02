"""What each match of a text allows."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.clocks import (THIS_PART, clock_facts,
                                                     counts_next_word,
                                                     four_digit_clock,
                                                     is_other_count, noon_as_part)
from chronologia.extract.constraints.days import (day_numbers, day_set, is_instant,
                                                  is_of_unread_noun, on_date,
                                                  weekday_facts)
from chronologia.extract.constraints.parts import is_night, is_this_behind, part_facts
from chronologia.extract.constraints.values import (DAY_BREAK, IS_COUNT, NO_YEAR, REPEATS,
                                                     UNREAD_NOUN, DaySet, Fact, Kind, LeftOut)
from chronologia.extract.constraints.words import is_repeated, touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import Resolver

#: constructions that name a time of the day and no day
_CLOCKS = frozenset({"clock_time", "military_time", THIS_PART, "subdivision_time"})


def facts_of(resolved: Sequence[Tuple[Match, Resolution]], spec: LangSpec,
             tokens: Sequence[Token], anchor: datetime,
             text: Optional[str] = None, as_written: bool = False
             ) -> Tuple[List[Fact], List[LeftOut]]:
    """The facts of every match, in the order of the text, and the matches that give none;
    for ``as_written`` see :func:`~chronologia.extract.constraints.read.read_event`.

    "Tonight" gives two facts with the same ``match``, a day and a part of the day.  "Next
    week" and "in an hour" are a day fact that holds its span as it is.  A part of the day
    is a word of the DAY; the caller takes :meth:`PartOfDay.on_the_date` where it is not.
    """
    facts: List[Fact] = []
    left_out: List[LeftOut] = []
    resolved = _holidays_of_years(resolved, spec, tokens)
    for match, resolution in sorted(resolved, key=lambda pair: pair[0].span):
        if match.construction in _CLOCKS:
            others = [other for other, _ in resolved if other is not match]
            own = _own_words(match, resolution, spec, tokens)
            if own is None:
                left_out.append(LeftOut(match, UNREAD_NOUN))
                continue
            match, resolution = own
            if counts_next_word(match, spec, tokens, others) or others and is_other_count(
                    match, spec, tokens, text, others, as_written):
                left_out.append(LeftOut(match, IS_COUNT))
            else:
                facts += clock_facts(match, resolution, spec, tokens, anchor, text, others)
                if anchor.hour >= DAY_BREAK and match.span[0] \
                        and tokens[match.span[0] - 1].text in {
                            *spec.tonight_words, *spec.clockless_dayparts}:
                    # hr "večeras | u 10 sljedeći tjedan putujem"
                    today = DaySet((on_date(AstroDate.from_datetime(anchor)),))
                    facts.append(Fact(Kind.DAY, match, resolution, days=today))
        elif match.construction == "relative_offset" and len(resolved) > 1 \
                and _is_minutes_to(match, spec, tokens):
            left_out.append(LeftOut(match, IS_COUNT))
        elif match.construction == "month_day_ref" \
                and is_of_unread_noun(match, resolved, tokens, words_of(spec)):
            left_out.append(LeftOut(match, UNREAD_NOUN))
        elif match.construction == "daypart_ref":
            facts += _part_beside(match, resolution, resolved, spec, tokens, anchor)
        elif match.construction == "year_ref" and len(resolved) > 1 and match.span[0] \
                and not any(spec.units.get(token.text) == "year"    # pl "w 2027 roku"
                            for token in tokens[match.span[1]:match.span[1] + 1]) \
                and not _ends_range_of_years(match, resolved, tokens, spec) \
                and (tokens[match.span[0] - 1].text in spec.connectors.get("at", ())
                     or _is_behind_weekday_part(match, resolved)):
            facts += four_digit_clock(match, resolution, anchor)
        elif match.construction == "year_ref" and match.span == (0, 1) and len(resolved) == 2 \
                and any(other.construction == "weekday_ref" for other, _ in resolved):
            left_out.append(LeftOut(match, NO_YEAR))    # "1500 on friday"
        elif (match.construction == "rel_period"
              or match.construction in ("weekday_ref", "holiday_ref")
              and any(spec.units.get(token.text) == "day" for token in tokens[slice(*match.span)])) \
                and is_repeated(match, tokens, spec) \
                and any(other.construction in _CLOCKS for other, _ in resolved):
            # fr "à midi chaque jour cette semaine" is not today, and "every day before
            # friday at 8" not thursday
            left_out.append(LeftOut(match, REPEATS))
        else:
            match, resolution = _with_word_of_month(match, resolution, tokens, spec)
            days = day_set(match, resolution, spec, anchor)
            if anchor.hour < DAY_BREAK and _is_today_of_a_night(match, resolved, spec):
                days = DaySet((*days.spans, on_date(resolution.value.start, -1)))
            if match.construction == "weekend_ref":
                days = _with_eve(days, resolved)
            fact = Fact(Kind.DAY, match, resolution, days=days)
            facts += (weekday_facts(fact, resolved, spec, tokens)
                      if match.construction == "weekday_ref" else [fact])
    facts = noon_as_part(facts, spec, tokens)
    facts += day_numbers(facts, resolved, spec, tokens, anchor, text)
    if as_written:
        facts = [replace(fact, as_written=True, is_bound=True) for fact in facts]
    return facts, left_out


def _is_minutes_to(match: Match, spec: LangSpec, tokens: Sequence[Token]) -> bool:
    """Whether a count of minutes belongs to the hour behind it, which no match reads: de
    "zehn minuten vor | neun"."""
    end = match.span[1]
    return (is_instant(match, spec) and end < len(tokens)
            and match.slots["MARKER"].index == end - 1
            and tokens[end].is_number and not tokens[end].break_before)


def _with_word_of_month(match: Match, resolution: Resolution, tokens: Sequence[Token],
                        spec: LangSpec) -> Tuple[Match, Resolution]:
    """The match of a month, with the words in front of it in it "nel | mese di marzo"."""
    at = match.span[0] - 2
    if at >= 0 and match.slots.keys() == {"MONTH"} and not tokens[at + 1].break_before \
            and spec.units.get(tokens[at].text) == "month" \
            and tokens[at + 1].text in spec.connectors.get("of", ()):
        at -= at > 0 and tokens[at - 1].text in spec.connectors.get("article", ())
        return replace(match, span=(at, match.span[1])), replace(resolution, consumed=(
            *range(at, match.span[0]), *resolution.consumed))
    return match, resolution


def _ends_range_of_years(year: Match, resolved: Sequence[Tuple[Match, Resolution]],
                         tokens: Sequence[Token], spec: LangSpec) -> bool:
    """Whether a year and a "from" word stand in front: es "de 2010 a | 2020"."""
    return any(other.construction == "year_ref" and other.span[1] == year.span[0] - 1
               and tokens[other.span[0] - 1].text in spec.connectors.get("from", ())
               for other, _ in resolved if other.span[0])


def _is_behind_weekday_part(year: Match, resolved: Sequence[Tuple[Match, Resolution]]) -> bool:
    """Whether a bare year stands directly behind a part of the day of a weekday: "friday
    evening | 1930", not "friday evening in 2027"."""
    start, end = year.span
    return end == start + 1 \
        and any(match.construction == "daypart_ref" and match.span[1] == start
                for match, _ in resolved) \
        and any(match.construction == "weekday_ref" for match, _ in resolved)


def _with_eve(weekend: DaySet, resolved: Sequence[Tuple[Match, Resolution]]) -> DaySet:
    """The weekend, with the day in front of it when a word beside it names that day:
    "friday evening next weekend"."""
    eve = on_date(weekend.spans[0].start, -1)
    named = any(other.construction == "weekday_ref"
                and resolution.value.start.weekday() == eve.start.weekday()
                for other, resolution in resolved)
    return DaySet((eve, *weekend.spans)) if named else weekend


def _own_words(clock: Match, resolution: Resolution, spec: LangSpec,
               tokens: Sequence[Token]) -> Optional[Tuple[Match, Resolution]]:
    """The clock without a word behind a comma, it "alle 9, | la prossima settimana", and
    without the day of a month as its minutes, it "alle 9 | e l'8 giugno"."""
    start, end = clock.span
    minute, hour = clock.slots.get("MINUTE"), clock.slots.get("HOUR")
    last = max((token.index for token in clock.slots.values()), default=end - 1)
    cut = next((at for at in range(last + 1, end) if tokens[at].break_before), end)
    value, slots = resolution.value, clock.slots
    if minute is not None and hour is not None and minute.index == end - 1 \
            and hour.index < minute.index and end < len(tokens) and tokens[end].text in spec.months:
        cut, slots = hour.index + 1, {
            name: token for name, token in slots.items() if token.index <= hour.index}
        begin = value.start.replace(minute=0)
        value = replace(value, start=begin, end=begin + (value.end - value.start))
        if hour.index and tokens[hour.index - 1].text in \
                words_of(spec).date_leads - spec.connectors.get("at", frozenset()):
            return None     # it "tra il dieci e il tredici maggio"
    if cut == end:
        return clock, resolution
    return (replace(clock, span=(start, cut), slots=slots),
            replace(resolution, value=value, consumed=tuple(
                at for at in resolution.consumed if at < cut)))


def _part_beside(match: Match, resolution: Resolution,
                 resolved: Sequence[Tuple[Match, Resolution]], spec: LangSpec,
                 tokens: Sequence[Token], anchor: datetime) -> List[Fact]:
    """The part of the day, with the day that a word beside it names."""
    word, (start, end) = match.slots["DAYPART"].text, match.span
    if word in spec.named_days and any(
            "MERIDIEM" in other.slots and other.span[1] == start for other, _ in resolved):
        # es "a las tres de la tarde de mañana" is tomorrow
        day = on_date(AstroDate.from_datetime(anchor), spec.named_days[word])
        return [Fact(Kind.DAY, match, resolution, days=DaySet((day,)))]
    # da "i formiddag" is today, "om formiddagen" and "i nat" are the next one
    apart = {at for other, _ in resolved if other is not match for at in range(*other.span)}
    of_today = not is_night(spec, word) and (
        is_this_behind(tokens, end, spec) or start > 0 and start - 1 not in apart
        and tokens[start - 1].text in spec.connectors.get("thisdeixis", ()))
    facts = part_facts(match, resolution, spec, anchor, of_today)
    if len(facts) == 1 and is_night(spec, word) and any(
            spec.rel_markers.get(token.text, 0) < 0 for token in tokens[end:end + 1]):
        # ro "noaptea trecută", fr "la nuit dernière", whose band starts after midnight
        day = on_date(AstroDate.from_datetime(anchor), -1)
        late = int(facts[0].part.answer.start.hour < DAY_BREAK)
        facts = [replace(facts[0], part=replace(facts[0].part, offset=late)),
                 Fact(Kind.DAY, match, resolution, days=DaySet((day,)))]
    return facts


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
            one_date = touches(first, second, tokens, words_of(spec))
            if not (first == holiday.span and one_date
                    or len(holidays) == len(years) == 1 and not any(
                        token.sentence_break_before
                        for token in tokens[first[1]:second[0] + 1])):
                continue
            dated = Resolver(spec).holiday_in_year(
                holiday, whole.value.start.year, sorted({
                    *whole.consumed, *res.consumed,
                    *(range(first[1], second[0]) if one_date else ())}))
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
