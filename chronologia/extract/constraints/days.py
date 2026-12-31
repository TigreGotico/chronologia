"""What the words of a day allow: a weekday, a date, a count of days, a day number."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from itertools import islice
from typing import List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import DAY_BREAK, DaySet, Fact, Kind
from chronologia.extract.constraints.words import touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import _week_span, scoped_ordinal_n
from chronologia.extract.vetoes import _SUBDAY_OFFSET_UNITS

#: units of a count that reaches a calendar week
_WEEK_COUNT_UNITS = frozenset({"week", "fortnight"})


def on_date(start: AstroDate, shift: int = 0) -> DateSpan:
    """The whole civil day of ``start``, moved by ``shift`` days."""
    day = civil_add(AstroDate(start.year, start.month, start.day), days=shift)
    return DateSpan(day, civil_add(day, days=1))


def day_set(match: Match, resolution: Resolution, spec: LangSpec,
             anchor: datetime) -> DaySet:
    slots, start = match.slots, resolution.value.start
    if (match.construction == "relative_offset"
            and _unit(match, spec) not in {None, *_SUBDAY_OFFSET_UNITS}):
        return DaySet(_counted_days(match, on_date(start), spec))
    if (match.construction == "named_day" and anchor.hour < DAY_BREAK
            and spec.named_days[slots["DAY_WORD"].text] == 1):
        return DaySet((resolution.value, on_date(start, -1)))
    repeating = _repeating_day(match, start)
    # a pass after the resolver can have moved the span: "the week of june 15",
    # "since march"
    if repeating and resolution.value in islice(repeating.candidates(anchor), 2):
        return repeating
    return DaySet((resolution.value,))


def _repeating_day(match: Match, start: AstroDate) -> Optional[DaySet]:
    """The days that the words of ``match`` name when no word of them says which."""
    slots = match.slots
    if slots.keys() & {"REL_MARKER", "YEAR", "ERA"}:
        return None
    if match.construction == "scoped_ordinal" and slots.keys() >= {"WEEKDAY", "MONTH"}:
        return DaySet(weekday=start.weekday(), month=start.month,
                      nth=scoped_ordinal_n(match))
    if slots.keys() & {"NTOLAST", "PENULT"}:
        return None
    if match.construction == "weekday_ref":
        return DaySet(weekday=start.weekday())
    if match.construction == "month_day_ref":
        return DaySet(day=start.day, weekday=start.weekday()
                      if "WEEKDAYFULL" in slots else None)
    if match.construction == "calendar_date":
        return DaySet(month=start.month, day=start.day if "DAY" in slots else None)
    if match.construction == "numeric_day_month":
        return DaySet(month=start.month, day=start.day)
    return None


def _unit(match: Match, spec: LangSpec) -> Optional[str]:
    slots = match.slots
    return (spec.singular_units.get(slots["USG"].text) if "USG" in slots
            else spec.units.get(slots["UNIT"].text) if "UNIT" in slots else None)


def _counted_days(match: Match, day: DateSpan, spec: LangSpec) -> Tuple[DateSpan, ...]:
    """The day that a count reaches, and the seven days in which a weekday beside it
    falls: "friday in two weeks" is in the calendar week of that day, "friday in a
    month" is the first one from that day."""
    unit = _unit(match, spec)
    if unit in _WEEK_COUNT_UNITS:
        return day, _week_span(day.start, spec.conventions.week_start)
    if unit in ("month", "year") and spec.directions[match.slots["MARKER"].text] > 0:
        return day, DateSpan(day.start, civil_add(day.start, days=7))
    return (day,)


def weekday_facts(fact: Fact, resolved: Sequence[Tuple[Match, Resolution]],
                   spec: LangSpec, tokens: Sequence[Token]) -> List[Fact]:
    """The weekday ``fact`` with the ordinal in front of it that no match reads:
    "second monday in may".  Beside a period that is no month ("first monday in
    summer") the ordinal cannot be read, and there is no weekday: another monday
    would be wrong.  "last monday" and "second monday" alone stay as they are."""
    weekday = fact.match.slots.get("WEEKDAYFULL") or fact.match.slots["WEEKDAY"]
    word = tokens[weekday.index - 1]
    is_last = word.text in spec.connectors.get("ordlast", ())
    if (weekday.index == 0 or tokens[weekday.index].break_before
            or not is_last and not word.ordinal):
        return [fact]
    span = min(word.index, fact.match.span[0]), fact.match.span[1]
    for other, period in resolved:
        if (period.value.end <= civil_add(period.value.start, days=1)
                or not touches(span, other.span, tokens, words_of(spec))):
            continue
        if period.value.end != civil_add(period.value.start, months=1):
            return []
        consumed = tuple(sorted({word.index, *fact.resolution.consumed}))
        return [replace(fact, match=replace(fact.match, span=span),
                        resolution=replace(fact.resolution, consumed=consumed),
                        days=DaySet(weekday=spec.weekdays[weekday.text],
                                    nth=-1 if is_last else int(word.value)))]
    return [fact]


def day_numbers(facts: Sequence[Fact], resolved: Sequence[Tuple[Match, Resolution]],
                 spec: LangSpec, tokens: Sequence[Token],
                 anchor: datetime) -> List[Fact]:
    """The day of the month that no match reads, where only function words part it from a
    clock or a month: "the 24th at 23:00", de "am 24. um 23 Uhr", "january the third".

    An unread word beside the number can be the thing that it counts ("5. Stock", "he
    finished 5th"), so none stands behind it, and only an article or a word that leads
    a date in front.  A number that is no ordinal needs the word that leads a date:
    ro "pe 24 la ora 23".
    """
    beside = [fact.match.span for fact in facts if fact.kind is Kind.CLOCK
              or fact.kind is Kind.DAY and fact.days == DaySet(month=fact.days.month)]
    # with the ordinal of "second monday", which its fact holds and its match does not
    matches = [match for match, _ in resolved] + [fact.match for fact in facts]
    read = {at for match in matches for at in range(*match.span)}
    numbers = [at for at, token in enumerate(tokens) if token.is_number
               and at not in read and token.value in range(1, 32)] if beside else []
    if not numbers:
        return []
    words = words_of(spec)
    found = []
    for at in numbers:
        number, end = tokens[at], at + 1
        if number.trailing_hyphen and end < len(tokens) and not tokens[end].is_number:
            end += 1    # ru "24-го"
        lead = tokens[at - 1].text if at else ""
        if not (number.ordinal or number.day_ordinal or number.trailing_hyphen
                or lead in words.date_leads):
            continue
        if at and at - 1 not in read and not number.break_before \
                and lead not in words.ordinal_leads:
            continue
        if end < len(tokens) and end not in read and not tokens[end].break_before \
                and tokens[end].text not in words.glue:
            continue
        if not any(touches((at, end), span, tokens, words) for span in beside):
            continue
        start = at
        while start and start - 1 not in read and not tokens[start].break_before \
                and tokens[start - 1].text in words.ordinal_leads:
            start -= 1
        days = DaySet(day=int(number.value))
        coming = next((day for day in days.candidates(anchor)
                       if day.end > AstroDate.from_datetime(anchor.replace(tzinfo=None))))
        found.append(Fact(Kind.DAY, Match("month_day_ref", (start, end), {"DAY": number}),
                          Resolution(coming, tuple(token.index for token in tokens[start:end])),
                          days=days))
    return found
