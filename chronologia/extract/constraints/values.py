"""The value types of the constraint core: sets of days and times, no language."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import time
from enum import Enum
from itertools import chain, islice, takewhile
from typing import Iterator, Mapping, NamedTuple, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan, _days_in_month, civil_add
from chronologia.extract.model import Match, Resolution

#: how far ahead a repeating day is looked for (ruling 1).  29 February, or a century
#: with no leap day, can put a weekday later than that, and then there is none.
YEARS_AHEAD = 11

#: until this hour "tomorrow" and "tonight" can still count from the day before
DAY_BREAK = 4

#: why a time of the text is not in the reading, for ``explain()``: a time beside a period,
#: a noon word ("mittags") beside another hour than twelve, a weekday that is not the one
#: of its written date
NO_SINGLE_DAY = "the reading is a period, which has no one hour"
SAYS_NOTHING = "says nothing about the hour beside it"
OTHER_WEEKDAY = "the written date is on another weekday"
#: ... the matches that give no fact, and "in a week" beside "october 30"
IS_COUNT = "a count or a length, and no hour"
UNREAD_NOUN = "the number of another thing"
NO_YEAR = "no year of the weekday beside it"
REPEATS = "says how often, and the clock gives the time"
ENDS_RANGE = "the end of a range that starts at the clock in front"
NOT_ITS_DAY = "does not agree with the day or the clock beside it"

#: constructions that write a day with its month
_WRITTEN_DATES = frozenset({
    "calendar_date", "iso_date", "numeric_date", "numeric_day_month",
    "spoken_numeric_date", "reckoned_date"})


def _month(date) -> int:
    return date.year * 12 + date.month - 1


class Kind(Enum):
    """What a fact limits."""
    DAY = 1
    CLOCK = 2
    PART = 3


@dataclass(frozen=True, slots=True)
class DaySet:
    """Fixed ``spans``, or a repeating day.

    ``spans`` holds the readings of one day word, the one that the rulings give first.
    Without spans the set repeats: each day with this ``weekday`` (Monday is 0), ``month``,
    ``day`` and ``nth``, where ``None`` is any.  A lone ``month`` is the whole month.
    """
    spans: Tuple[DateSpan, ...] = ()
    weekday: Optional[int] = None
    month: Optional[int] = None
    day: Optional[int] = None
    #: which one of its weekday in the month: 1 is the first, -1 the last
    nth: Optional[int] = None

    def candidates(self, anchor) -> Iterator[DateSpan]:
        """The occurrences of a repeating day in time order, from the last one that
        is not after ``anchor`` to 11 years after it."""
        month, reach = _month(anchor), YEARS_AHEAD * 12
        passed, ahead = self._around(anchor, month - reach, month + reach)
        yield from islice(passed, 1)
        last = anchor.year + YEARS_AHEAD, anchor.month, anchor.day
        yield from takewhile(
            lambda day: (day.start.year, day.start.month, day.start.day) <= last, ahead)

    def within(self, span: DateSpan, anchor) -> Iterator[DateSpan]:
        """The parts of a repeating day that lie in ``span``: the last one not after
        ``anchor``, the later ones, then the earlier ones back in time."""
        passed, ahead = self._around(anchor, _month(span.start), _month(span.end))
        for day in chain(islice(passed, 1), ahead, passed):
            shared = day.intersect(span)
            if shared is not None:
                yield shared

    def _around(self, anchor, first: int,
                end: int) -> Tuple[Iterator[DateSpan], Iterator[DateSpan]]:
        """The occurrences from the month ``first`` to the month ``end``, counted from
        year 0: those up to ``anchor`` back in time, and the later ones."""
        now, today = _month(anchor), anchor.day
        return ((self._span(at, day) for at in range(min(now, end), first - 1, -1)
                 for day in reversed(self._days(at)) if (at, day) <= (now, today)),
                (self._span(at, day) for at in range(max(now, first), end + 1)
                 for day in self._days(at) if (at, day) > (now, today)))

    def _is_month(self) -> bool:
        return self.month is not None and self.weekday is None and self.day is None

    def _days(self, month: int) -> range:
        """The first day of each occurrence in ``month``."""
        year, index = divmod(month, 12)
        if self.month not in (None, index + 1):
            return range(0)
        if self._is_month():
            return range(1, 2)
        days = range(1, _days_in_month(year, index + 1) + 1)
        if self.weekday is not None:
            days = days[(self.weekday - AstroDate(year, index + 1, 1).weekday()) % 7::7]
        if self.nth is not None:
            days = days[self.nth - (self.nth > 0):][:1] if self.nth else days[:0]
        if self.day is None:
            return days
        return range(self.day, self.day + 1) if self.day in days else range(0)

    def _span(self, month: int, day: int) -> DateSpan:
        year, index = divmod(month, 12)
        start = AstroDate(year, index + 1, day)
        return DateSpan(start, civil_add(start, months=1) if self._is_month()
                        else AstroDate.fromordinal(start.toordinal() + 1))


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
    #: twelve as a word of the clock, where that differs: "friday morning at 12" is
    #: noon, and "friday at 12 in the morning" is midnight
    clock_twelve: Optional[Tuple[int, int]] = None
    #: whether the word belongs to the clock and not to the day: :meth:`on_the_date`
    of_clock: bool = False
    #: the hours that contradict the word only as a word of the clock: "17:00 at
    #: night" is no time, and "tonight at 17:00" is one
    yields_to: range = range(0)

    def opens_at(self, said: int) -> bool:
        """Whether the part has an hour ``said`` near its start or behind it."""
        hour, next_day = self.hours.get(said) or (-1, 0)
        return next_day > 0 or hour >= self.answer.start.hour - 1

    def is_silent(self, said: int, has_day: bool) -> bool:
        """Whether the word says nothing about the hour ``said``."""
        return said not in self.hours or (
            has_day and not self.of_clock and said in self.yields_to
            and self.answer.start.hour >= 12)   # de "heute Nacht" has no evening

    def on_the_date(self) -> PartOfDay:
        """The same word where it belongs to the clock ("friday at 2 at night") or to
        a calendar date: its small hours are on the named day, and twelve alone
        ends it (ruling 40)."""
        hours = {said: read and (read[0], read[1] if said == 12 else 0)
                 for said, read in self.hours.items()}
        if self.clock_twelve is not None:
            hours[12] = self.clock_twelve
        return replace(self, offset=0, hours=hours, of_clock=True)


@dataclass(frozen=True, slots=True)
class Fact:
    """One match as a constraint; ``kind`` tells which of the later fields it fills."""
    kind: Kind
    match: Match
    resolution: Resolution
    days: Optional[DaySet] = None
    #: the readings of a clock, the hour as said first: "8" is 08:00 and 20:00.  The
    #: first one is the key of :attr:`PartOfDay.hours`, so on the dial it is 1 to 12:
    #: "quarter to one" is 12:45, not 00:45
    times: Tuple[time, ...] = ()
    #: whether the clock keeps the hour as said with no part of the day beside it
    as_written: bool = False
    #: of an end of a range or of the hours of a rule
    is_bound: bool = False
    part: Optional[PartOfDay] = None

    def is_weekday(self) -> bool:
        """Whether the words name a weekday and nothing else: "friday", "next friday"."""
        # "next friday" is a fixed day
        return self.kind is Kind.DAY and (
            self.match.construction == "weekday_ref" if self.days.spans
            else self.days.weekday is not None
            and self.days == DaySet(weekday=self.days.weekday))

    def is_written_date(self) -> bool:
        """Whether the words write a day with its month: a weekday beside them only
        labels it, and the date wins."""
        return self.kind is Kind.DAY and not self._is_counted() and (
            self.days.month is not None and self.days.day is not None
            or self.match.construction in _WRITTEN_DATES)

    def _is_counted(self) -> bool:
        """Whether a length moved the date: "two days before june 10"."""
        day = self.match.slots.get("DAY")
        return self.match.construction == "calendar_date" and day is not None \
            and day.is_number and day.value != self.resolution.value.start.day


class LeftOut(NamedTuple):
    """A time in the text that is not in the reading."""
    match: Match
    reason: str


@dataclass(frozen=True)
class EventMatch(Match):
    """The match of a reading that leaves open what a word belongs to, with the ``others``:
    "the footage from last week on friday at 9" can be of next friday, or show last friday."""
    others: Tuple[Resolution, ...] = field(default=(), compare=False)


@dataclass(frozen=True, slots=True)
class Solution:
    """One span that obeys every fact in ``used``; each other fact of the group
    is in ``unused`` with a reason constant."""
    span: DateSpan
    #: midnight of the day that the words name: "at 2 friday night" is on Saturday,
    #: and names Friday
    named: AstroDate
    used: Tuple[Fact, ...]
    unused: Tuple[Tuple[Fact, str], ...] = ()
