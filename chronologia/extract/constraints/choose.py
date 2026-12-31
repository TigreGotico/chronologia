"""Order the solutions of one event by the rulings of docs/rulings.md, and say how
well each one fits the moment of speaking."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable, List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate
from chronologia.extract.constraints.values import Fact, Kind, Solution
from chronologia.extract.model import LangSpec, Match

#: factor of a reading that has ended, where no word names the past
ENDED = 0.1
#: factors of the two days of one day word, just after midnight: the day that the
#: rulings give, and the other one
THIS_DAY, OTHER_DAY = 0.7, 0.3
#: the least factor of the later of two readings
LEAST = 0.01


def rank(solutions: Iterable[Solution], group: Sequence[Fact], anchor: datetime,
         spec: LangSpec) -> List[Tuple[Solution, float]]:
    """The solutions, the best first, each with its "moment" factor in (0, 1].

    The rulings give the order.  The factor says only how well a reading fits the
    moment of speaking, and never rises along the list, so it cannot change the
    order.  Of a repeating day the list holds the last occurrence and the next one.
    """
    event = _Event(group, anchor, spec)
    kept = [solution for solution in event.nearest(solutions)
            if not _is_forbidden(solution)]
    kept.sort(key=event.order)
    ranked, limit = [], 1.0
    for solution in kept:
        limit = min(limit, event.moment(solution, kept))
        ranked.append((solution, limit))
    return ranked


class _Event:
    """What the day words of a group say about the anchor."""

    def __init__(self, group: Sequence[Fact], anchor: datetime, spec: LangSpec):
        days = [fact for fact in group if fact.kind is Kind.DAY]
        self.now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        self.midnight = self.now.replace(hour=0, minute=0, second=0, microsecond=0)
        #: the shortest one names the day: "tomorrow" in "this week tomorrow"
        spans = min((fact.days.spans for fact in days if fact.days.spans), default=(),
                    key=lambda spans: spans[0].end - spans[0].start)
        #: a repeating day in a period that can hold it twice: "friday this month"
        self.in_period = any(not fact.days.spans for fact in days) and any(
            span.end - span.start > timedelta(days=7) for span in spans)
        #: the days that the words fix; none for a repeating day
        self.fixed = () if self.in_period else spans
        self.is_today = any(_is_today(fact.match, spec) for fact in days)
        self.names_day = bool(days) and not self.is_today
        self.names_date = any(fact.days.day is not None for fact in days)
        #: "yesterday", "last friday", "two hours ago"
        self.names_past = bool(spans) and all(
            _wall(span.end) <= self.now for span in spans)

    def nearest(self, solutions: Iterable[Solution]) -> List[Solution]:
        """The solutions up to the first one that repeats a time still ahead."""
        if self.fixed:
            return list(solutions)
        near, ahead = [], set()
        for solution in solutions:
            if not self.has_passed(solution):
                start = solution.span.start
                if (start.hour, start.minute) in ahead:
                    break
                ahead.add((start.hour, start.minute))
            near.append(solution)
        return near

    def has_passed(self, solution: Solution) -> bool:
        """A lone clock passes at its start (rulings C and 37).  Any other span that
        holds the anchor is the current one (rulings 1 and 6)."""
        if _clock(solution) and not self.names_day:
            return _wall(solution.span.start) < self.now
        return _wall(solution.span.end) <= self.now

    def order(self, solution: Solution) -> tuple:
        """The sort key of the rulings, the best solution lowest."""
        passed = self.has_passed(solution)
        clock = _clock(solution)
        start = solution.span.start
        other_half = clock is not None and start.hour != clock.times[0].hour
        return (
            passed and not self._stays(solution),
            # a named day keeps the hour as said (ruling 17), and so does "today"
            # when both halves have passed (ruling 26)
            other_half and (passed or self.names_day),
            self._day_index(solution),
            _wall(start))

    def _stays(self, solution: Solution) -> bool:
        """Whether a passed time of the named day gives no other day: a day that the
        words fix (ruling 16), and a date that is the day of the anchor (ruling 1:
        "june 27 at 9").  "today" moves to its other half (ruling 26)."""
        if self.is_today:
            return False
        return bool(self.fixed) or (
            self.names_date and self._named_day(solution) == self.midnight)

    def _day_index(self, solution: Solution) -> int:
        """The place of the named day among the days of one day word, or how far
        a repeating day of a period is from today."""
        if self.in_period:
            return abs((self._named_day(solution) - self.midnight).days)
        if len(self.fixed) < 2:
            return 0
        named = self._named_day(solution)
        if (_clock(solution) and named < self.midnight
                and solution.span.start.hour != 0 and not self.has_passed(solution)):
            # "tonight at 2" is in the night that is running, and "tonight at 12"
            # is not (ruling 40)
            return -1
        return next((index for index, span in enumerate(self.fixed)
                     if _wall(span.start) <= named < _wall(span.end)), len(self.fixed))

    @staticmethod
    def _named_day(solution: Solution) -> AstroDate:
        """The day that the words name: "at 2 friday night" is on Saturday."""
        clock = _clock(solution)
        parts = [fact.part for fact in solution.used if fact.kind is Kind.PART]
        shift = max((part.hours[clock.times[0].hour][1] if clock else part.offset
                     for part in parts), default=0)
        start = _wall(solution.span.start)
        return start.replace(hour=0, minute=0, second=0,
                             microsecond=0) - timedelta(days=shift)

    def moment(self, solution: Solution, ranked: Sequence[Solution]) -> float:
        """How well ``solution``, one of ``ranked``, fits the moment of speaking."""
        if self.names_past:
            return 1.0
        if self.has_passed(solution):
            return ENDED
        ahead = [other for other in ranked if not self.has_passed(other)]
        if len(self.fixed) > 1:
            day = self._named_day(ahead[0])
            if all(self._named_day(other) == day for other in ahead):
                return 1.0
            return THIS_DAY if self._named_day(solution) == day else OTHER_DAY
        if self.names_day or len(ahead) < 2:
            return 1.0
        # the two halves of the day: the nearer one is the surer one
        waits = [(_wall(other.span.start) - self.now).total_seconds()
                 for other in ahead]
        other = waits[1] if solution is ahead[0] else waits[0]
        return max(other / sum(waits), LEAST)


def _is_today(match: Match, spec: LangSpec) -> bool:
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
    return moment.replace(tzinfo=None)
