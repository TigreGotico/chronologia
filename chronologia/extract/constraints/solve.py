"""Intersect the facts of one event: set arithmetic, with no language and no text."""
from __future__ import annotations

from datetime import timedelta
from functools import reduce
from typing import Iterator, List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import (NO_SINGLE_DAY,
                                                     SAYS_NOTHING, DaySet, Fact,
                                                     Kind, PartOfDay, Solution)


def solve(group: Sequence[Fact], anchor) -> Iterator[Solution]:
    """Every span that obeys all facts of ``group``, in time order.

    ``anchor`` dates the repeating days only: a solution that has passed is a
    solution, and the caller ranks.  The solutions of a group with no fixed day
    run on for 11 years, so they come one at a time.  Facts that contradict each
    other have none.
    """
    # the order of the text, whatever the order of the group
    facts = sorted(group, key=lambda fact: (fact.match.span, fact.kind.value))
    dated = [fact for fact in facts if fact.kind is Kind.DAY]
    clocks = [fact for fact in facts if fact.kind is Kind.CLOCK]
    silent = [fact for fact in facts if fact.kind is Kind.PART and any(
        clock.times[0].hour not in fact.part.hours for clock in clocks)]
    timed = [fact for fact in facts if fact.kind is not Kind.DAY
             and fact not in silent]
    used = tuple(fact for fact in facts if fact not in silent)
    unused = tuple((fact, SAYS_NOTHING) for fact in silent)
    if not facts:
        return
    readings = _times(timed)
    if timed and not readings:
        return
    if not dated and any(reading.start.day > 1 for reading in readings):
        # "half past twelve at night" said at 00:20 ends the day before (ruling 40)
        anchor = anchor - timedelta(days=1)
    for day in _named_days([fact.days for fact in dated], anchor):
        if not timed:
            # "in two days" is a date beside a clock and runs from the anchor alone
            alone = facts[0].resolution.value
            keeps_span = len(used) == 1 and day.contains(alone.start)
            yield Solution(alone if keeps_span else day, used)
        elif not _is_single_day(day):
            yield Solution(day, tuple(dated),
                           tuple((fact, NO_SINGLE_DAY) for fact in timed) + unused)
        else:
            for reading in readings:
                shift = reading.start.toordinal() - _NAMED_DAY.toordinal()
                date = civil_add(day.start, days=shift)
                begin = reading.start.replace(year=date.year, month=date.month, day=date.day)
                yield Solution(DateSpan(begin, begin + (reading.end - reading.start),
                                        reading.basis), used, unused)


#: the named day that the times of a group are counted on
_NAMED_DAY = AstroDate(2000, 1, 1)


def _times(timed: List[Fact]) -> List[DateSpan]:
    """The spans, on :data:`_NAMED_DAY`, that all clocks and parts of the day allow."""
    parts = [fact.part for fact in timed if fact.kind is Kind.PART]
    clocks = [fact for fact in timed if fact.kind is Kind.CLOCK]
    if not clocks:
        return _shared_band(parts)
    allowed = None
    for clock in clocks:
        said = clock.times[0].hour
        readings = {(at, 0) for at in clock.times}
        if parts:
            readings = {(at, offset) for at in clock.times for offset in (0, 1)
                        if all(part.hours[said] == (at.hour, offset) for part in parts)}
        allowed = readings if allowed is None else allowed & readings
    width = min(clock.resolution.value.end - clock.resolution.value.start
                for clock in clocks)
    starts = (_NAMED_DAY.replace(day=1 + offset, hour=at.hour, minute=at.minute,
                                 second=at.second, tzinfo=at.tzinfo)
              for at, offset in sorted(allowed, key=lambda reading: (
                  reading[1], reading[0].hour, reading[0].minute)))
    return [DateSpan(start, start + width) for start in starts]


def _shared_band(parts: List[PartOfDay]) -> List[DateSpan]:
    if not parts:
        return []
    bands = []
    for part in parts:
        start = part.answer.start.replace(year=2000, month=1, day=1 + part.offset)
        bands.append(DateSpan(start, start + (part.answer.end - part.answer.start),
                              part.answer.basis))
    band = reduce(lambda a, b: a and a.intersect(b), bands)
    return [band] if band else []


def _named_days(sets: List[DaySet], anchor) -> Iterator[DateSpan]:
    """The spans that all ``sets`` hold; each day when there is no set."""
    fixed = [days for days in sets if days.spans]
    repeating = [days for days in sets if not days.spans]
    if not fixed:
        yield from reduce(_both, (days.candidates(anchor)
                                  for days in repeating or [DaySet()]))
        return
    shared = list(fixed[0].spans)
    for days in fixed[1:]:
        shared = _overlaps(shared, days.spans)
    # a repeating day is looked for from the fixed span, not from the anchor:
    # "monday last week", "friday 5 may 2017"
    found = {day for span in shared for day in reduce(
        _both, (days.candidates(span.start) for days in repeating), iter([span]))}
    yield from sorted(found, key=lambda day: (day.start, day.end))


def _overlaps(some: Sequence[DateSpan], others: Sequence[DateSpan]) -> List[DateSpan]:
    overlaps = (a.intersect(b) for a in some for b in others)
    return [span for span in overlaps if span is not None]


def _both(some: Iterator[DateSpan], others: Iterator[DateSpan]) -> Iterator[DateSpan]:
    """The overlaps of two runs of spans; each run is in time order and its
    spans do not overlap."""
    a: Optional[DateSpan] = next(some, None)
    b: Optional[DateSpan] = next(others, None)
    while a is not None and b is not None:
        overlap = a.intersect(b)
        if overlap is not None:
            yield overlap
        if a.end <= b.end:
            a = next(some, None)
        else:
            b = next(others, None)


def _is_single_day(span: DateSpan) -> bool:
    start = span.start
    return (start.hour, start.minute, start.second, start.microsecond) == (0, 0, 0, 0) \
        and span.end == civil_add(start, days=1)
