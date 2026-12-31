"""Intersect the facts of one event: set arithmetic, with no language and no text."""
from __future__ import annotations

from datetime import time, timedelta
from functools import reduce
from itertools import islice
from typing import Iterator, List, Optional, Sequence, Set, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import (NO_SINGLE_DAY,
                                                     OTHER_WEEKDAY, SAYS_NOTHING,
                                                     DaySet, Fact, Kind,
                                                     PartOfDay, Solution)

#: constructions that write a date in full, with its year
_WRITTEN_DATES = frozenset({"calendar_date", "iso_date", "numeric_date"})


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
    misfits = _misfit_weekdays(dated, anchor)
    dated = [fact for fact in dated if fact not in misfits]
    clocks = [fact for fact in facts if fact.kind is Kind.CLOCK]
    silent = [fact for fact in facts if fact.kind is Kind.PART and any(
        clock.times[0].hour not in fact.part.hours for clock in clocks)]
    timed = [fact for fact in facts if fact.kind is not Kind.DAY
             and fact not in silent]
    used = tuple(fact for fact in facts if fact not in silent + misfits)
    unused = (*((fact, SAYS_NOTHING) for fact in silent),
              *((fact, OTHER_WEEKDAY) for fact in misfits))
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
            alone = used[0].resolution.value
            keeps_span = len(used) == 1 and day.contains(alone.start)
            yield Solution(alone if keeps_span else day, used, unused)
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


def _misfit_weekdays(dated: Sequence[Fact], anchor) -> List[Fact]:
    """The weekdays beside a written date that is another weekday when it comes next:
    "friday 30 june" said in July 2017 is Saturday 30 June 2018.  "friday the 13th"
    names no month, and waits for a friday."""
    today, written = (anchor.year, anchor.month, anchor.day), set()
    for fact in dated:
        coming = fact.days.spans if fact.match.construction in _WRITTEN_DATES else ()
        if fact.days.month and fact.days.day:
            coming = (day for day in fact.days.candidates(anchor)
                      if (day.start.year, day.start.month, day.start.day) >= today)
        written.update(day.start.weekday() for day in islice(filter(_is_single_day, coming), 1))
    return [fact for fact in dated if written and fact.days.day is None
            and fact.days.weekday not in written | {None}]


#: the named day that the times of a group are counted on
_NAMED_DAY = AstroDate(2000, 1, 1)


def _times(timed: List[Fact]) -> List[DateSpan]:
    """The spans, on :data:`_NAMED_DAY`, that all clocks and parts of the day allow."""
    parts = [fact.part for fact in timed if fact.kind is Kind.PART]
    clocks = [fact for fact in timed if fact.kind is Kind.CLOCK]
    if not clocks:
        return _shared_band(parts)
    allowed = reduce(set.intersection, (_clock_readings(clock, parts) for clock in clocks))
    width = min(clock.resolution.value.end - clock.resolution.value.start
                for clock in clocks)
    starts = (_NAMED_DAY.replace(day=1 + offset, hour=at.hour, minute=at.minute,
                                 second=at.second, tzinfo=at.tzinfo)
              for at, offset in sorted(allowed, key=lambda reading: (
                  reading[1], reading[0].hour, reading[0].minute)))
    return [DateSpan(start, start + width) for start in starts]


def _clock_readings(clock: Fact, parts: List[PartOfDay]) -> Set[Tuple[time, int]]:
    """``(time, days after the named day)``.  The parts of the day must agree on the
    hour.  The days are those of the word that belongs to the day: "friday night at
    2 in the morning" is Saturday 02:00."""
    if not parts:
        return {(at, 0) for at in clock.times}
    said = [part.hours[clock.times[0].hour] for part in parts]
    if None in said:
        return set()
    offset = max(days for _, days in said)
    return {(at, offset) for at in clock.times if all(at.hour == hour for hour, _ in said)}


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
        *((days.weekday, days.month, days.day) for days in sets))]
    if any(len(said) > 1 for said in fields):
        return None
    return DaySet((), *(next(iter(said), None) for said in fields))


def _overlaps(some: Sequence[DateSpan], others: Sequence[DateSpan]) -> List[DateSpan]:
    overlaps = (a.intersect(b) for a in some for b in others)
    return [span for span in overlaps if span is not None]


def _is_single_day(span: DateSpan) -> bool:
    start = span.start
    return (start.hour, start.minute, start.second, start.microsecond) == (0, 0, 0, 0) \
        and span.end == civil_add(start, days=1)
