"""The best solution of one event, by the rulings of docs/rulings.md."""
from __future__ import annotations

from datetime import datetime, timedelta
from itertools import chain, islice
from typing import Iterable, Iterator, List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.values import Fact, Kind, Solution
from chronologia.extract.model import LangSpec, Match

#: the most readings of a repeating day: "a friday of a past century" has 5,200
MOST = 100


#: a solution, and whether its time has passed
Dated = Tuple[Solution, bool]


def best(solutions: Iterator[Solution], anchor: datetime,
         spec: LangSpec) -> Optional[Solution]:
    """The solution that the rulings put first.  Of a repeating day the last occurrence
    and the next one count.  When its period has passed, the days of the period count,
    the nearest first.
    """
    event, kept = _allowed(solutions, anchor, spec)
    return min(kept, key=event.order)[0] if kept else None


def _allowed(solutions: Iterator[Solution], anchor: datetime,
             spec: LangSpec) -> Tuple[Optional[_Event], List[Dated]]:
    first = next(solutions, None)
    if first is None:
        return None, []
    # every solution of an event leaves the same days unused
    event = _Event(first.used, anchor, spec)
    return event, [dated for dated in event.nearest(chain([first], solutions))
                   if not _is_forbidden(dated[0])]


class _Event:
    """What the day words of an event say about the anchor."""

    def __init__(self, facts: Sequence[Fact], anchor: datetime, spec: LangSpec):
        days = [fact for fact in facts if fact.kind is Kind.DAY]
        self.now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        self.midnight = AstroDate(anchor.year, anchor.month, anchor.day)
        #: the shortest one names the day: "tomorrow" in "this week tomorrow"
        spans = min((fact.days.spans for fact in days if fact.days.spans), default=(),
                    key=lambda spans: spans[0].end - spans[0].start)
        #: a repeating day in a period: "friday in this month"
        self.in_period = any(not fact.days.spans for fact in days) and any(
            span.end - span.start > timedelta(days=1) for span in spans)
        #: the days that the words fix; none for a repeating day
        self.fixed = () if self.in_period else spans
        self.is_today = any(is_today(fact.match, spec) for fact in days)
        self.names_day = bool(days) and not self.is_today
        self.names_date = self.in_period or any(
            fact.days.day or fact.days.nth for fact in days)

    def nearest(self, solutions: Iterable[Solution]) -> List[Dated]:
        """The solutions up to the first one that repeats a time still ahead."""
        if self.fixed:
            return [(solution, self.has_passed(solution)) for solution in solutions]
        near, ahead = [], set()
        for solution in islice(solutions, MOST):
            passed = self.has_passed(solution)
            if not passed:
                start = solution.span.start
                if (start.hour, start.minute) in ahead:
                    break
                ahead.add((start.hour, start.minute))
            near.append((solution, passed))
        if self.in_period and any(solution.named > self.midnight for solution, _ in near):
            # "friday in this month at 9" said on a friday at 14:00 moves to the next one
            self.names_date = False
        return near

    def has_passed(self, solution: Solution) -> bool:
        """A lone clock passes at its start (rulings C and 37).  Any other span that
        holds the anchor is the current one (rulings 1 and 6)."""
        if _clock(solution) and not self.names_day:
            start = _wall(solution.span.start)
            # "12 at night" said at midnight is the end of the day that begins (ruling 40)
            return start < self.now or start == self.midnight > solution.named
        return _wall(solution.span.end) <= self.now

    def order(self, dated: Dated) -> tuple:
        """The sort key of the rulings, the best solution lowest."""
        solution, passed = dated
        clock = _clock(solution)
        start = solution.span.start
        other_half = clock is not None and start.hour != clock.times[0].hour
        return (
            # "in two months in the evening" is on a day, not in a week
            len(solution.unused),
            passed and not self._stays(solution),
            # a named day keeps the hour as said (ruling 17), and so does "today"
            # when both halves have passed (ruling 26)
            other_half and (passed or self.names_day),
            self._day_index(solution, passed),
            _wall(start))

    def _stays(self, solution: Solution) -> bool:
        """Whether a passed time gives no other day: a day that the
        words fix (ruling 16), and a date that is the day of the anchor (ruling 1:
        "june 27 at 9").  "today" moves to its other half (ruling 26)."""
        if self.is_today or _clock(solution) and any(
                _wall(span.start) > solution.named for span in self.fixed[1:]):
            return False
        return bool(self.fixed) or (
            self.names_date and solution.named == self.midnight)

    def _day_index(self, solution: Solution, passed: bool) -> int:
        """The place of the named day among the days of one day word, or how far
        a repeating day of a period is from today."""
        if self.in_period:
            return abs((solution.named - self.midnight).days)
        if len(self.fixed) < 2:
            return 0
        named = solution.named
        if (_clock(solution) and named < self.midnight
                and solution.span.start.hour != 0 and not passed):
            # "tonight at 2" is in the night that is running, and "tonight at 12"
            # is not (ruling 40)
            return -1
        return next((index for index, span in enumerate(self.fixed)
                     if _wall(span.start) <= named < _wall(span.end)), len(self.fixed))


def is_today(match: Match, spec: LangSpec) -> bool:
    """Whether the words are "today" or "this day"."""
    slots = match.slots
    if match.construction == "rel_period":
        return (spec.units.get(slots["UNIT"].text) == "day"
                and spec.rel_markers[slots["REL_MARKER"].text] == 0)
    return ("DAY_WORD" in slots
            and spec.named_days.get(slots["DAY_WORD"].text) == 0)


def _is_forbidden(solution: Solution) -> bool:
    """Whether the solution takes the other half of the day for a clock that reads
    as written (rulings 17 and 23).  A part of the day decides the half of every
    clock."""
    clock = _clock(solution)
    return (clock is not None and clock.as_written
            and solution.span.start.hour != clock.times[0].hour
            and all(fact.kind is not Kind.PART for fact in solution.used))


def _clock(solution: Solution) -> Optional[Fact]:
    return next((fact for fact in solution.used if fact.kind is Kind.CLOCK), None)


def _wall(moment: AstroDate) -> AstroDate:
    """The wall clock, which the anchor is compared with also for a zoned time."""
    return moment if moment.tzinfo is None else moment.replace(tzinfo=None)
