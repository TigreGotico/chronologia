"""solve() on made-up facts: the worked examples and the properties of the
constraint core.  The expected dates come from the rulings and from the standard
library calendar."""
import ast
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from itertools import islice, permutations
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.constraints import values as values_module
from chronologia.extract.constraints import solve as solve_module
from chronologia.extract.constraints.values import (NO_SINGLE_DAY,
                                                     SAYS_NOTHING, DaySet, Fact,
                                                     Kind, PartOfDay)
from chronologia.extract.constraints.solve import solve
from chronologia.extract.model import Match, Resolution

TUESDAY = datetime(2017, 6, 27, 13, 4)
MONDAY, FRIDAY = 0, 4


def span(start, **width):
    first = AstroDate.from_datetime(start)
    return DateSpan(first, first + timedelta(**width))


def fact(kind, at, value, **fields):
    return Fact(kind, Match(kind.name, (at, at + 1), {}), Resolution(value, (at,)),
                **fields)


def days(at, *spans, **repeating):
    chosen = DaySet(spans, **repeating)
    return fact(Kind.DAY, at, next(chosen.candidates(TUESDAY)), days=chosen)


def on(at, *dates):
    return days(at, *(span(datetime(*d), days=1) for d in dates))


def clock(at, *hours, minute=0, **width):
    """The hour as said comes first."""
    value = span(datetime(2017, 6, 27, hours[0], minute), **(width or {"minutes": 1}))
    return fact(Kind.CLOCK, at, value, times=tuple(time(h, minute) for h in hours))


def part(at, start, width, hours, offset=0, silent=()):
    """Each hour that ``hours`` leaves out contradicts the part, but for ``silent``."""
    hours = {said: hours.get(said) for said in range(24) if said not in silent}
    answer = span(datetime(2017, 6, 27 + offset, start), hours=width)
    return fact(Kind.PART, at, answer, part=PartOfDay("part", answer, offset, hours))


# hours that rulings 36 and 40 and section 2.4 of the design name
EVENING = (18, 3, {8: (20, 0), 10: (22, 0), 20: (20, 0)})
MORNING = (6, 6, {8: (8, 0), 10: (10, 0)})
NIGHT_OF_DAY = (21, 9, {2: (2, 1), 11: (23, 0), 12: (0, 1)})
NIGHT_OF_CLOCK = (21, 9, {2: (2, 0), 11: (23, 0), 12: (0, 1)})


def read(solutions):
    return [f"{s.span.start.datetime():%Y-%m-%d %H:%M}/{s.span.end.datetime():%Y-%m-%d %H:%M}"
            for s in solutions]


def ahead(solutions, anchor=TUESDAY):
    """The solutions that a later step keeps for a text with no word of the past."""
    return (s for s in solutions if s.span.end > anchor)


# --- the worked examples ----------------------------------------------------

@pytest.mark.parametrize("group, expected", [
    pytest.param([on(0, (2017, 6, 28)), clock(1, 8, 20), part(2, *EVENING)],
                 ["2017-06-28 20:00/2017-06-28 20:01"], id="tomorrow at 8 in the evening"),
    pytest.param([days(0, weekday=FRIDAY), part(1, *EVENING), clock(2, 8, 20)],
                 ["2017-06-30 20:00/2017-06-30 20:01"], id="friday evening at 8"),
    pytest.param([days(0, weekday=MONDAY), clock(1, 10, 22), part(2, *EVENING)],
                 ["2017-07-03 22:00/2017-07-03 22:01"], id="monday at 10 in the evening"),
    pytest.param([clock(0, 8, 20)],
                 ["2017-06-27 20:00/2017-06-27 20:01",
                  "2017-06-28 08:00/2017-06-28 08:01"], id="at 8"),
    pytest.param([on(0, (2017, 6, 28)), clock(1, 8, 20)],
                 ["2017-06-28 08:00/2017-06-28 08:01"], id="tomorrow at 8"),
    pytest.param([clock(0, 2, 14), days(1, weekday=FRIDAY), part(2, *NIGHT_OF_DAY)],
                 ["2017-07-01 02:00/2017-07-01 02:01"], id="at 2 friday night"),
    pytest.param([days(0, weekday=FRIDAY), clock(1, 2, 14), part(2, *NIGHT_OF_CLOCK)],
                 ["2017-06-30 02:00/2017-06-30 02:01"], id="friday at 2 at night"),
    pytest.param([days(0, weekday=FRIDAY), days(1, day=13)],
                 ["2017-10-13 00:00/2017-10-14 00:00"], id="friday the 13th"),
    pytest.param([on(0, (2017, 6, 28)), clock(1, 9, 21)],
                 ["2017-06-28 09:00/2017-06-28 09:01"], id="dentist tomorrow at 9"),
    pytest.param([days(0, weekday=FRIDAY), part(1, *EVENING)],
                 ["2017-06-30 18:00/2017-06-30 21:00"], id="friday evening party"),
])
def test_the_worked_examples(group, expected):
    solutions = list(islice(ahead(solve(group, TUESDAY)), len(expected)))
    assert read(solutions) == expected
    assert all(s.used == tuple(group) and s.unused == () for s in solutions)


def test_a_repeating_day_keeps_the_passed_time_of_today():
    group = [days(0, weekday=FRIDAY), clock(1, 9, 21)]
    said = solve(group, datetime(2017, 6, 30, 14))
    nine = [s for s in islice(said, 4) if s.span.start.hour == 9]
    assert read(nine) == ["2017-06-30 09:00/2017-06-30 09:01",
                          "2017-07-07 09:00/2017-07-07 09:01"]


# --- days -------------------------------------------------------------------

@pytest.mark.parametrize("group, expected", [
    pytest.param([days(0, weekday=MONDAY), days(1, span(datetime(2017, 6, 19), days=7))],
                 ["2017-06-19 00:00/2017-06-20 00:00"], id="monday last week"),
    pytest.param([days(0, weekday=FRIDAY), on(1, (2017, 5, 5))],
                 ["2017-05-05 00:00/2017-05-06 00:00"], id="friday 5 may 2017"),
    pytest.param([days(0, weekday=FRIDAY), on(1, (2017, 7, 13))], [],
                 id="friday, july 13 when it is a thursday"),
    pytest.param([on(0, (2017, 6, 28)), on(1, (2017, 6, 30))], [], id="tomorrow, friday"),
    pytest.param([days(0, span(datetime(2017, 6, 19), days=21)), days(1, weekday=MONDAY)],
                 ["2017-06-19 00:00/2017-06-20 00:00", "2017-06-26 00:00/2017-06-27 00:00",
                  "2017-07-03 00:00/2017-07-04 00:00"], id="the mondays of three weeks"),
    pytest.param([days(0, span(datetime(2017, 7, 3), days=7)), days(1, weekday=FRIDAY),
                  clock(2, 20)],
                 ["2017-07-07 20:00/2017-07-07 20:01"], id="next week friday at 20:00"),
])
def test_fixed_days_give_every_solution(group, expected):
    assert read(solve(group, TUESDAY)) == expected


def test_a_month_alone_repeats():
    june = days(0, month=6)
    assert read(islice(solve([june], TUESDAY), 2)) == [
        "2017-06-01 00:00/2017-07-01 00:00", "2018-06-01 00:00/2018-07-01 00:00"]
    mondays = solve([june, days(1, weekday=MONDAY)], TUESDAY)
    assert read(islice(ahead(mondays), 1)) == ["2018-06-04 00:00/2018-06-05 00:00"]


def test_a_day_word_with_two_readings_gives_both_in_time_order():
    # "tomorrow at 8" said just after midnight, the reading of the rulings first
    group = [on(0, (2017, 6, 29), (2017, 6, 28)), clock(1, 8, 20), part(2, *MORNING)]
    assert read(solve(group, datetime(2017, 6, 28, 0, 30))) == [
        "2017-06-28 08:00/2017-06-28 08:01", "2017-06-29 08:00/2017-06-29 08:01"]


def test_a_period_leaves_the_clock_and_the_part_unused():
    week = days(0, span(datetime(2017, 7, 3), days=7))
    eight, evening = clock(1, 8, 20), part(2, *EVENING)
    only, = solve([week, eight, evening], TUESDAY)
    assert read([only]) == ["2017-07-03 00:00/2017-07-10 00:00"]
    assert only.used == (week,)
    assert only.unused == ((eight, NO_SINGLE_DAY), (evening, NO_SINGLE_DAY))


@pytest.mark.parametrize("repeating", [
    {}, {"weekday": 2}, {"day": 13}, {"day": 31}, {"month": 6, "day": 5},
    {"month": 2, "day": 29}, {"weekday": 4, "day": 13}, {"weekday": 0, "month": 6},
    {"weekday": 6, "month": 6, "day": 5},
])
@pytest.mark.parametrize("said", [
    datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 5), datetime(2016, 2, 29, 23, 59),
    datetime(2020, 12, 31, 9)])
def test_candidates_are_the_days_of_the_calendar(repeating, said):
    today = said.date()
    end = date(today.year + 11, 3, 1) - timedelta(days=1) \
        if (today.month, today.day) == (2, 29) else today.replace(year=today.year + 11)

    def holds(d):
        return (repeating.get("weekday") in (None, d.weekday())
                and repeating.get("month") in (None, d.month)
                and repeating.get("day") in (None, d.day))

    every = [date.fromordinal(n) for n in range(today.replace(day=1).replace(
        year=today.year - 11).toordinal(), end.toordinal() + 1)]
    passed = [d for d in every if d <= today and holds(d)][-1:]
    expected = passed + [d for d in every if d > today and holds(d)]
    got = list(DaySet(**repeating).candidates(said))
    assert [s.start.date() for s in got] == expected
    assert all(s.end - s.start == timedelta(days=1) for s in got)


# --- clocks and parts of the day --------------------------------------------

def test_the_twelve_of_a_night_ends_the_named_day():
    # ruling 36: "um zwölf Uhr nachts" is 00:00
    group = [on(0, (2017, 6, 30)), part(1, *NIGHT_OF_DAY), clock(2, 12, 0)]
    assert read(solve(group, TUESDAY)) == ["2017-07-01 00:00/2017-07-01 00:01"]


def test_a_clock_that_the_part_does_not_allow_has_no_solution():
    # ruling 20: "15:00 da manhã"
    assert list(solve([clock(0, 15), part(1, *MORNING)], TUESDAY)) == []
    week = days(2, span(datetime(2017, 7, 3), days=7))
    assert list(solve([clock(0, 15), part(1, *MORNING), week], TUESDAY)) == []


def test_a_night_that_follows_the_day_starts_on_the_next_date():
    # ru "в пятницу ночью": the night after the friday
    group = [days(0, weekday=FRIDAY), part(1, 0, 6, {2: (2, 1)}, offset=1)]
    assert read(islice(ahead(solve(group, TUESDAY)), 1)) == [
        "2017-07-01 00:00/2017-07-01 06:00"]


def test_minutes_and_the_width_of_a_clock_stay():
    day = on(0, (2017, 6, 28))
    assert read(solve([day, clock(1, 8, 20, minute=30), part(2, *EVENING)], TUESDAY)) == [
        "2017-06-28 20:30/2017-06-28 20:31"]
    assert read(solve([day, clock(1, 20, hours=1)], TUESDAY)) == [
        "2017-06-28 20:00/2017-06-28 21:00"]


def test_a_noon_word_beside_another_hour_is_unused():
    # de "ein Uhr mittags": "mittags" sets no half of the day for one
    one, noon = clock(1, 1, 13), part(2, 12, 2, {12: (12, 0)}, silent=range(1, 12))
    said = list(solve([on(0, (2017, 6, 28)), one, noon], TUESDAY))
    assert read(said) == ["2017-06-28 01:00/2017-06-28 01:01",
                          "2017-06-28 13:00/2017-06-28 13:01"]
    assert all(s.unused == ((noon, SAYS_NOTHING),) for s in said)
    twelve = solve([on(0, (2017, 6, 28)), clock(1, 12, 0), noon], TUESDAY)
    assert read(twelve) == ["2017-06-28 12:00/2017-06-28 12:01"]


def test_a_night_that_belongs_to_the_clock_keeps_the_named_day():
    # ruling 40: "at 2 friday night", "friday at 2 at night" and "... at 12 at night"
    friday = on(0, (2017, 6, 30))
    night = part(2, *NIGHT_OF_DAY)
    own = fact(Kind.PART, 2, night.resolution.value, part=night.part.on_the_date())
    assert read(solve([friday, clock(1, 2, 14), night], TUESDAY)) == [
        "2017-07-01 02:00/2017-07-01 02:01"]
    assert read(solve([friday, clock(1, 2, 14), own], TUESDAY)) == [
        "2017-06-30 02:00/2017-06-30 02:01"]
    assert read(solve([friday, clock(1, 12, 0), own], TUESDAY)) == [
        "2017-07-01 00:00/2017-07-01 00:01"]


def test_no_fact_has_no_solution():
    assert list(solve([], TUESDAY)) == []


# --- properties -------------------------------------------------------------

DAY_FACTS = st.one_of(
    st.dates(date(2016, 1, 1), date(2019, 12, 31)).map(
        lambda d: (span(datetime(d.year, d.month, d.day), days=1),)),
    st.tuples(st.dates(date(2017, 1, 1), date(2018, 12, 31)), st.integers(2, 40)).map(
        lambda p: (span(datetime(p[0].year, p[0].month, p[0].day), days=p[1]),)))
REPEATING = st.one_of(
    st.fixed_dictionaries({"weekday": st.integers(0, 6)}),
    st.fixed_dictionaries({"day": st.integers(1, 31)}),
    st.fixed_dictionaries({"month": st.integers(1, 12)}))
HOURS = st.dictionaries(st.integers(0, 23),
                        st.tuples(st.integers(0, 23), st.integers(0, 1)), min_size=6)
CLOCKS = st.one_of(st.integers(0, 23).map(lambda h: (h,)),
                   st.integers(1, 12).map(lambda h: (h, (h + 12) % 24)))
ANCHORS = st.datetimes(datetime(2016, 1, 1), datetime(2019, 12, 31))


@st.composite
def groups(draw, repeat=True):
    made = [lambda at: days(at, *draw(DAY_FACTS)),
            lambda at: clock(at, *draw(CLOCKS)),
            lambda at: part(at, draw(st.integers(0, 23)), draw(st.integers(1, 9)),
                            draw(HOURS), draw(st.integers(0, 1)),
                            silent=draw(st.sets(st.integers(0, 23), max_size=6)))]
    if repeat:
        made.append(lambda at: days(at, **draw(REPEATING)))
    return [draw(st.sampled_from(made))(at) for at in range(draw(st.integers(1, 4)))]


def some(group, anchor):
    return list(islice(solve(group, anchor), 60))


def named_day(solution):
    """The date that the day words name: the date of the result minus the offset."""
    clocks = [f for f in solution.used if f.kind is Kind.CLOCK]
    parts = [f.part for f in solution.used if f.kind is Kind.PART]
    offset = 0
    if parts and clocks:
        offset = parts[0].hours[clocks[0].times[0].hour][1]
    elif parts:
        # the band that starts last starts the shared one
        offset = max((p.offset, p.answer.start.hour) for p in parts)[0]
    return solution.span.start.date() - timedelta(days=offset)


def holds(day_set, day):
    """Whether ``day_set`` holds ``day``, read without ``candidates``."""
    if day_set.spans:
        return any(s.start.date() <= day < s.end.date() for s in day_set.spans)
    return (day_set.weekday in (None, day.weekday()) and day_set.month in (None, day.month)
            and day_set.day in (None, day.day))


@settings(deadline=None)
@given(groups(), ANCHORS)
def test_each_fact_is_used_or_unused(group, anchor):
    for solution in some(group, anchor):
        given_facts = Counter(f.match.span for f in group)
        assert given_facts == Counter(
            f.match.span for f in (*solution.used, *(f for f, _ in solution.unused)))
        assert {reason for _, reason in solution.unused} <= {NO_SINGLE_DAY, SAYS_NOTHING}


@settings(deadline=None)
@given(groups(), ANCHORS)
def test_a_solution_obeys_each_used_fact(group, anchor):
    for solution in some(group, anchor):
        clocks = [f for f in solution.used if f.kind is Kind.CLOCK]
        for f in solution.used:
            if f.kind is Kind.DAY:
                assert holds(f.days, named_day(solution))
            if f.kind is Kind.CLOCK:
                assert solution.span.start.time() in f.times
            if f.kind is Kind.PART and clocks:
                assert all(f.part.hours[c.times[0].hour][0] == solution.span.start.hour
                           for c in clocks)


@settings(deadline=None)
@given(groups(), DAY_FACTS, groups(), ANCHORS)
def test_one_more_fact_adds_no_day_and_no_clock(group, fixed, more, anchor):
    smaller = [days(10, *fixed), *group]
    kinds = Counter(f.kind for f in smaller)
    # two parts can have no band in common and still allow the same clock
    assume(kinds[Kind.PART] < 2 or kinds[Kind.CLOCK])
    before = list(solve(smaller, anchor))
    for solution in solve([*smaller, replace(more[0], match=Match("MORE", (11, 12), {}))],
                          anchor):
        day = named_day(solution)
        assert any(s.span.start.date() <= day < s.span.end.date()
                   if not any(f.kind is not Kind.DAY for f in s.used)
                   else named_day(s) == day for s in before)
        if any(f.kind is Kind.CLOCK for f in solution.used):
            assert all(solution.span.start.time() in f.times
                       for f in smaller if f.kind is Kind.CLOCK)


@settings(deadline=None, max_examples=50)
@given(groups(), ANCHORS)
def test_the_order_of_the_facts_does_not_matter(group, anchor):
    expected = some(group, anchor)
    assert all(some(order, anchor) == expected for order in permutations(group))


@settings(deadline=None)
@given(groups(), ANCHORS)
def test_solutions_are_in_time_order_and_the_same_each_time(group, anchor):
    solutions = some(group, anchor)
    assert solutions == some(group, anchor)
    starts = [s.span.start for s in solutions]
    assert starts == sorted(set(starts))


@settings(deadline=None)
@given(groups(repeat=False), DAY_FACTS, st.integers(0, 6), ANCHORS, ANCHORS)
def test_the_anchor_does_not_change_the_solutions_of_fixed_dates(
        group, fixed, weekday, anchor, other):
    dated = [*group, days(10, *fixed), days(11, weekday=weekday)]
    assert list(solve(dated, anchor)) == list(solve(dated, other))


def test_the_core_knows_no_language():
    for module in (solve_module, values_module):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        imported = {a.name for n in ast.walk(tree)
                    if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        assert not (names | imported) & {"LangSpec", "Token", "getattr", "hasattr"}
        assert not any("locale" in name or "loader" in name for name in imported)
