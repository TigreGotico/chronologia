"""The value types of the constraint core: sets of days and times, no language."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import time
from enum import Enum
from typing import Iterator, Mapping, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan, _days_in_month, civil_add
from chronologia.extract.model import Match, Resolution

#: how far ahead a repeating day is looked for: the longest wait for a day of a
#: month to come back to its weekday (ruling 1)
YEARS_AHEAD = 11

#: reason of an unused clock or part of the day: the days of the group are a
#: period, so there is no one day to put it on
NO_SINGLE_DAY = "no_single_day"

#: reason of an unused part of the day: a noon word ("mittags") beside an hour
#: that it says nothing about
SAYS_NOTHING = "says_nothing_about_the_hour"


class Kind(Enum):
    """What a fact limits."""
    DAY = 1
    CLOCK = 2
    PART = 3


@dataclass(frozen=True, slots=True)
class DaySet:
    """Fixed ``spans``, or a repeating day.

    ``spans`` holds the readings of one day word, the one that the rulings give
    first.  Without spans the set repeats: each day with this ``weekday``
    (Monday is 0), ``month`` and ``day`` of the month, where ``None`` is any.  A
    ``month`` alone is the whole month, and nothing at all is each day.
    """
    spans: Tuple[DateSpan, ...] = ()
    weekday: Optional[int] = None
    month: Optional[int] = None
    day: Optional[int] = None

    def candidates(self, anchor) -> Iterator[DateSpan]:
        """The spans in time order.  A repeating day starts with its last
        occurrence that is not after ``anchor`` and ends 11 years after it."""
        if self.spans:
            yield from sorted(self.spans, key=lambda span: span.start)
            return
        month = anchor.year * 12 + anchor.month - 1
        today = month, anchor.day
        last = month + YEARS_AHEAD * 12, anchor.day
        for back in range(month, month - YEARS_AHEAD * 12 - 1, -1):
            begun = [day for day in self._days(back) if (back, day) <= today]
            if begun:
                yield self._span(back, begun[-1], anchor.tzinfo)
                break
        for ahead in range(month, last[0] + 1):
            for day in self._days(ahead):
                if today < (ahead, day) <= last:
                    yield self._span(ahead, day, anchor.tzinfo)

    def _is_month(self) -> bool:
        return self.month is not None and self.weekday is None and self.day is None

    def _days(self, month: int) -> range:
        """The first day of each occurrence in ``month``, counted from year 0."""
        year, index = divmod(month, 12)
        if self.month not in (None, index + 1):
            return range(0)
        if self._is_month():
            return range(1, 2)
        length = _days_in_month(year, index + 1)
        first, step = 1, 1
        if self.weekday is not None:
            first += (self.weekday - AstroDate(year, index + 1, 1).weekday()) % 7
            step = 7
        days = range(first, length + 1, step)
        if self.day is None:
            return days
        return range(self.day, self.day + 1) if self.day in days else range(0)

    def _span(self, month: int, day: int, zone) -> DateSpan:
        year, index = divmod(month, 12)
        start = AstroDate(year, index + 1, day, tzinfo=zone)
        width = {"months": 1} if self._is_month() else {"days": 1}
        return DateSpan(start, civil_add(start, **width))


@dataclass(frozen=True, slots=True)
class PartOfDay:
    """A part of the day.  Alone it names the band ``answer``; beside a clock it
    allows ``hours``, which can lie outside that band."""
    word: str
    answer: DateSpan
    #: the date on which ``answer`` starts, minus the named day: 0 or 1
    offset: int
    #: said hour -> (hour 0..23, days after the named day: 0 or 1), as a word of the
    #: day; ``None`` where the hour contradicts the word, and no entry where the
    #: word says nothing about it
    hours: Mapping[int, Optional[Tuple[int, int]]]

    def on_the_date(self) -> PartOfDay:
        """The same word where it belongs to the clock ("friday at 2 at night") or to
        a calendar date: its small hours are on the named day, and twelve alone
        ends it (ruling 40)."""
        return replace(self, offset=0, hours={
            said: read and (read[0], read[1] if said == 12 else 0)
            for said, read in self.hours.items()})


@dataclass(frozen=True, slots=True)
class Fact:
    """One match as a constraint; ``kind`` tells which of the later
    fields it fills."""
    kind: Kind
    match: Match
    resolution: Resolution
    days: Optional[DaySet] = None
    #: the readings of a clock, the hour as said first: "8" is 08:00 and 20:00
    times: Tuple[time, ...] = ()
    #: whether the clock keeps the hour as said when no part of the day is beside it
    as_written: bool = False
    part: Optional[PartOfDay] = None


@dataclass(frozen=True, slots=True)
class Solution:
    """One span that obeys every fact in ``used``; each other fact of the group
    is in ``unused`` with a reason constant."""
    span: DateSpan
    used: Tuple[Fact, ...]
    unused: Tuple[Tuple[Fact, str], ...] = ()
