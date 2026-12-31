"""Intersect the facts of one event: set arithmetic, with no language and no text."""
from __future__ import annotations

from datetime import time, timedelta
from functools import reduce
from itertools import islice
from typing import Iterator, List, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import (NO_SINGLE_DAY,
                                                     OTHER_WEEKDAY, SAYS_NOTHING,
                                                     DaySet, Fact, Kind, PartOfDay,
                                                     Solution)

#: the hours before this one still belong to the evening before them
SMALL_HOURS_END = 6


def solve(group: Sequence[Fact], anchor) -> Iterator[Solution]:
    """Every span that obeys all facts of ``group``.

    They come in time order, but for a repeating day in a fixed span: there the
    ones near the anchor come first (:meth:`DaySet.within`).  ``anchor`` changes no
    other thing for fixed days.  A solution that has passed is a solution, and the
    caller ranks.  The solutions of a group with no fixed day run on for 11 years,
    so they come one at a time.  Facts that contradict each other have none, but a
    written date wins over its weekday.
    """
    # the order of the text, whatever the order of the group
    facts = sorted(group, key=lambda fact: (fact.match.span, fact.kind.value))
    dated = [fact for fact in facts if fact.kind is Kind.DAY]
    misfits = misfit_weekdays(dated, anchor)
    dated = [fact for fact in dated if fact not in misfits]
    clocks = [fact for fact in facts if fact.kind is Kind.CLOCK]
    silent = [fact for fact in facts if fact.kind is Kind.PART and any(
        fact.part.is_silent(clock.times[0].hour, bool(dated)) for clock in clocks)]
    timed = [fact for fact in facts if fact.kind is not Kind.DAY
             and fact not in silent]
    used = tuple(fact for fact in facts if fact not in silent + misfits)
    unused = (*((fact, SAYS_NOTHING) for fact in silent),
              *((fact, OTHER_WEEKDAY) for fact in misfits))
    if not facts:
        return
    readings = _times(timed, has_day=bool(dated))
    if timed and not readings:
        return
    if not dated and any(reading.start.day > 1 for reading in readings):
        # "half past twelve at night" said at 00:20 ends the day before (ruling 40)
        anchor = anchor - timedelta(days=1)
    timings = [(reading.start, reading.start.toordinal() - _NAMED_DAY.toordinal(),
                reading.end - reading.start, reading.basis) for reading in readings]
    for day in _named_days([fact.days for fact in dated], anchor):
        if not timed:
            # "in two days" is a date beside a clock and runs from the anchor alone
            alone = used[0].resolution.value
            keeps_span = len(used) == 1 and day.contains(alone.start)
            yield Solution(alone if keeps_span else day, _midnight(day), used, unused)
        elif not is_single_day(day):
            yield Solution(day, _midnight(day), tuple(dated),
                           tuple((fact, NO_SINGLE_DAY) for fact in timed) + unused)
        else:
            for at, shift, width, basis in timings:
                date = civil_add(day.start, days=shift) if shift else day.start
                begin = AstroDate(date.year, date.month, date.day, at.hour, at.minute,
                                  at.second, at.microsecond, at.tzinfo)
                yield Solution(DateSpan(begin, begin + width, basis), _midnight(day),
                               used, unused)


def misfit_weekdays(group: Sequence[Fact], anchor) -> List[Fact]:
    """The weekday words that a written month and day of ``group`` contradict.

    The date is the next one after ``anchor``: "friday 30 june" said in July 2017 is
    Saturday 30 June 2018.  "last friday, june 23" agrees with a date that has
    passed.  "friday the 13th" names no month, and waits for a friday.
    """
    words = [fact for fact in group if fact.is_weekday()]
    others = [fact for fact in group if fact.kind is Kind.DAY and fact not in words]
    if not words or not any(fact.is_written_date() for fact in others):
        return []
    sets = [fact.days for fact in others]
    date = _coming_day(sets, anchor)
    return [fact for fact in words if date and (
        next(_named_days([fact.days, *sets], anchor), None) is None if fact.days.spans
        else fact.days.weekday != date.weekday())]


def _coming_day(sets: List[DaySet], anchor) -> Optional[AstroDate]:
    """The first day of ``sets`` that is not before ``anchor``, or else the last one
    before it; ``None`` when they name no single day."""
    today = anchor.year, anchor.month, anchor.day
    near = [day.start for day in islice(_named_days(sets, anchor), 2) if is_single_day(day)]
    return next((day for day in near if (day.year, day.month, day.day) >= today),
                next(iter(near), None))


#: the named day that the times of a group are counted on
_NAMED_DAY = AstroDate(2000, 1, 1)


def _times(timed: List[Fact], has_day: bool) -> List[DateSpan]:
    """The spans, on :data:`_NAMED_DAY`, that all clocks and parts of the day allow."""
    parts = [fact.part for fact in timed if fact.kind is Kind.PART]
    clocks = [fact for fact in timed if fact.kind is Kind.CLOCK]
    if not clocks:
        return _shared_band(parts)
    allowed = reduce(set.intersection, (
        _clock_readings(clock, parts, has_day) for clock in clocks))
    width = min(clock.resolution.value.end - clock.resolution.value.start
                for clock in clocks)
    starts = (AstroDate(2000, 1, 1 + offset, at.hour, at.minute, at.second,
                        tzinfo=at.tzinfo)
              for at, offset in sorted(allowed, key=lambda reading: (
                  reading[1], reading[0].hour, reading[0].minute)))
    return [DateSpan(start, start + width) for start in starts]


def _clock_readings(clock: Fact, parts: List[PartOfDay],
                    has_day: bool) -> Set[Tuple[time, int]]:
    """``(time, days after the named day)``.

    The parts of the day must agree on the hour.  A word of the day gives the days,
    and a word of the clock only when there is none: "friday night at 2 in the
    morning" is Saturday 02:00.  An evening also takes the small hours behind it, when
    a night word or a named day stands beside them: "friday evening at 1 am" is
    Saturday 01:00, and "in the evening about the flight at 5 am" has two times.
    """
    if not parts:
        return {(at, 0) for at in clock.times}
    said, readings = clock.times[0].hour, set()
    for at in clock.times:
        agreeing = [part for part in parts if (part.hours[said] or (None,))[0] == at.hour]
        if len(agreeing) == len(parts):
            of_day = [part for part in parts if not part.of_clock] or parts
            readings.add((at, min(part.hours[said][1] for part in of_day)))
        elif (at.hour < SMALL_HOURS_END and (agreeing or has_day and len(clock.times) == 1)
              # a word whose twelve is the midnight that ends the day is an evening
              and all(part in agreeing or part.hours.get(12) == (0, 1) for part in parts)):
            readings.add((at, 1))
    return readings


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
    repeating = _merged([days for days in sets if not days.spans])
    if repeating is None:
        return
    if not fixed:
        yield from repeating.candidates(anchor)
        return
    shared = list(fixed[0].spans)
    for days in fixed[1:]:
        shared = _overlaps(shared, days.spans)
    if len(shared) == 1:
        yield from shared if len(fixed) == len(sets) else repeating.within(shared[0], anchor)
        return
    found = set()
    for span in sorted(shared, key=lambda span: (span.start, span.end)):
        for day in [span] if len(fixed) == len(sets) else repeating.within(span, anchor):
            if day not in found:
                found.add(day)
                yield day


def _merged(sets: Sequence[DaySet]) -> Optional[DaySet]:
    """The one repeating day that all ``sets`` name ("friday", "the 13th"), or
    ``None`` when two of them contradict each other."""
    fields = [set(said) - {None} for said in zip(
        *((days.weekday, days.month, days.day, days.nth) for days in sets))]
    if any(len(said) > 1 for said in fields):
        return None
    return DaySet((), *(next(iter(said), None) for said in fields))


def _overlaps(some: Sequence[DateSpan], others: Sequence[DateSpan]) -> List[DateSpan]:
    overlaps = (a.intersect(b) for a in some for b in others)
    return [span for span in overlaps if span is not None]


def _midnight(day: DateSpan) -> AstroDate:
    return AstroDate(day.start.year, day.start.month, day.start.day)


def is_single_day(span: DateSpan) -> bool:
    start = span.start
    return (start.hour, start.minute, start.second, start.microsecond) == (0, 0, 0, 0) \
        and span.end == civil_add(start, days=1)
