"""solve() on made-up facts: the worked examples and the properties of the
constraint core.  The expected dates come from the rulings and from the standard
library calendar."""
import ast
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone
from itertools import islice, permutations
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.constraints import values as values_module
from chronologia.extract.constraints import solve as solve_module
from chronologia.extract.constraints.values import (NO_SINGLE_DAY,
                                                     OTHER_WEEKDAY,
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
    value = spans[0] if spans else next(chosen.candidates(TUESDAY))
    return fact(Kind.DAY, at, value, days=chosen)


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
                 ["2017-06-26 00:00/2017-06-27 00:00", "2017-07-03 00:00/2017-07-04 00:00",
                  "2017-06-19 00:00/2017-06-20 00:00"], id="the mondays of three weeks"),
    pytest.param([days(0, span(datetime(2017, 7, 3), days=7)), days(1, weekday=FRIDAY),
                  clock(2, 20)],
                 ["2017-07-07 20:00/2017-07-07 20:01"], id="next week friday at 20:00"),
])
def test_fixed_days_give_every_solution(group, expected):
    assert read(solve(group, TUESDAY)) == expected


def test_two_repeating_days_are_one_repeating_day():
    # said on Saturday 21 October 2017: friday the 13th has just been
    said = datetime(2017, 10, 21)
    apart = read(islice(solve([days(0, weekday=FRIDAY), days(1, day=13)], said), 3))
    assert apart == ["2017-10-13 00:00/2017-10-14 00:00", "2018-04-13 00:00/2018-04-14 00:00",
                     "2018-07-13 00:00/2018-07-14 00:00"]
    assert apart == read(islice(solve([days(0, weekday=FRIDAY, day=13)], said), 3))


@pytest.mark.parametrize("one, other", [
    ({"weekday": 0}, {"weekday": 1}), ({"day": 13}, {"day": 14}), ({"month": 6}, {"month": 7})])
def test_two_days_that_never_meet_are_not_looked_for(monkeypatch, one, other):
    group = [days(0, **one), days(1, **other)]
    monkeypatch.setattr(DaySet, "candidates", None)
    assert list(solve(group, TUESDAY)) == []


def test_a_repeating_day_in_a_long_span_is_never_cut():
    # friday the 13th in 2001 to 2100, the ones near the anchor first
    century = days(0, DateSpan(AstroDate(2001, 1, 1), AstroDate(2101, 1, 1)))
    found = [s.span.start for s in solve([century, days(1, weekday=FRIDAY, day=13)], TUESDAY)]
    every = [d for d in map(date.fromordinal, range(date(2001, 1, 1).toordinal(),
                                                    date(2101, 1, 1).toordinal()))
             if d.day == 13 and d.weekday() == FRIDAY]
    assert len(found) == len(every) == 172
    dates = [d.date() for d in found]
    assert dates[:3] == [date(2017, 1, 13), date(2017, 10, 13), date(2018, 4, 13)]
    ahead = [d for d in every if d > TUESDAY.date()]
    passed = [d for d in every if d <= TUESDAY.date()][::-1]
    assert dates == [passed[0], *ahead, *passed[1:]]


@pytest.mark.parametrize("said, expected", [
    (datetime(2017, 1, 5), ["05", "12", "19", "26"]),
    (datetime(2017, 7, 5), ["05", "12", "19", "26"]),
    (datetime(2017, 6, 15), ["12", "19", "26", "05"])])
def test_the_mondays_of_a_month_from_the_anchor(said, expected):
    june = days(0, span(datetime(2017, 6, 1), days=30))
    found = [f"{s.span.start.day:02}" for s in solve([june, days(1, weekday=MONDAY)], said)]
    assert found == (expected if said.month != 7 else expected[::-1])


def test_a_day_that_two_overlapping_spans_hold_comes_once():
    two = days(0, span(datetime(2017, 6, 26), days=7), span(datetime(2017, 6, 28), days=7))
    fridays = read(solve([two, days(1, weekday=FRIDAY)], TUESDAY))
    assert fridays == ["2017-06-30 00:00/2017-07-01 00:00"]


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


def test_the_night_that_runs_began_the_day_before():
    # ruling 40: "at 12:30 at night" said at 00:20
    group = [clock(0, 12, 0, minute=30), part(1, *NIGHT_OF_CLOCK)]
    said = datetime(2017, 6, 28, 0, 20)
    assert read(islice(solve(group, said), 2)) == [
        "2017-06-28 00:30/2017-06-28 00:31", "2017-06-29 00:30/2017-06-29 00:31"]
    # a named day is not moved
    dated = [on(2, (2017, 6, 28)), *group]
    assert read(solve(dated, said)) == ["2017-06-29 00:30/2017-06-29 00:31"]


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
    assert all(s.unused == ((noon, SAYS_NOTHING),) and noon not in s.used for s in said)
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


@pytest.mark.parametrize("one, other", [
    # "friday night at 2 in the morning": the word of the day gives the date
    (NIGHT_OF_DAY, (6, 6, {2: (2, 0)})),
    # "friday night at 2 at night"
    (NIGHT_OF_DAY, NIGHT_OF_DAY),
    # "friday evening at 2 at night": the night that follows the evening
    ((18, 3, {2: (14, 0), 12: (0, 1)}), NIGHT_OF_DAY)])
def test_two_parts_of_the_day_agree_on_the_hour(one, other):
    # ruling 40: 2 on friday night is saturday 02:00
    clock_word = part(3, *other)
    clock_word = replace(clock_word, part=clock_word.part.on_the_date())
    group = [on(0, (2017, 6, 30)), part(1, *one), clock(2, 2, 14), clock_word]
    assert read(solve(group, TUESDAY)) == ["2017-07-01 02:00/2017-07-01 02:01"]


def test_of_two_parts_of_the_day_itself_the_nearer_night_counts():
    # "at night on friday morning at 2"
    group = [part(0, *NIGHT_OF_DAY), on(1, (2017, 6, 30)), part(2, 6, 6, {2: (2, 0)}),
             clock(3, 2, 14)]
    assert read(solve(group, TUESDAY)) == ["2017-06-30 02:00/2017-06-30 02:01"]


def test_an_evening_takes_only_the_small_hours_behind_it():
    friday = on(0, (2017, 6, 30))
    evening = part(1, 18, 3, {1: (13, 0), 7: (19, 0), 12: (0, 1)})
    # "friday evening at 1 am", "friday evening at 1", "friday evening at 7 am"
    assert read(solve([friday, evening, clock(2, 1)], TUESDAY)) == [
        "2017-07-01 01:00/2017-07-01 01:01"]
    assert read(solve([friday, evening, clock(2, 1, 13)], TUESDAY)) == [
        "2017-06-30 13:00/2017-06-30 13:01"]
    assert not list(solve([friday, evening, clock(2, 7)], TUESDAY))
    # with no day: "in the evening about the flight at 5 am", "in the evening at 1 at night"
    assert not list(solve([evening, clock(2, 5)], TUESDAY))
    night = part(3, *NIGHT_OF_DAY)
    night = replace(night, part=replace(night.part, hours={**night.part.hours, 1: (1, 1)}))
    assert read(islice(ahead(solve([evening, clock(2, 1, 13), night], TUESDAY)), 1)) == [
        "2017-06-28 01:00/2017-06-28 01:01"]
    # "friday afternoon at 2 am": the twelve of an afternoon is noon
    afternoon = part(1, 12, 6, {2: (14, 0), 12: (12, 0)})
    assert not list(solve([friday, afternoon, clock(2, 2)], TUESDAY))


def test_two_parts_with_different_hours_have_no_clock_in_common():
    group = [on(0, (2017, 6, 30)), part(1, *EVENING), clock(2, 8, 20), part(3, *MORNING)]
    assert list(solve(group, TUESDAY)) == []
    # one of the words does not go with the hour
    group = [on(0, (2017, 6, 30)), part(1, *EVENING), clock(2, 15), part(3, 12, 6, {15: (15, 0)})]
    assert list(solve(group, TUESDAY)) == []


def test_a_morning_of_the_day_and_a_morning_of_the_clock_differ_at_twelve():
    # "friday morning at 12" is noon, and "friday at 12 in the morning" is midnight
    answer = span(datetime(2017, 6, 27, 6), hours=6)
    morning = PartOfDay("morning", answer, 0, {8: (8, 0), 12: (12, 0)}, (0, 0))
    friday, twelve = on(0, (2017, 6, 30)), clock(1, 12, 0)
    said = [read(solve([friday, twelve, fact(Kind.PART, 2, answer, part=form)], TUESDAY))
            for form in (morning, morning.on_the_date())]
    assert said == [["2017-06-30 12:00/2017-06-30 12:01"],
                    ["2017-06-30 00:00/2017-06-30 00:01"]]
    assert morning.on_the_date().hours[8] == (8, 0)


def test_two_clocks_keep_the_shorter_width():
    # "at 20:00", and an ordinal hour that is one hour long
    group = [on(0, (2017, 6, 28)), clock(1, 20), clock(2, 8, 20, hours=1)]
    assert read(solve(group, TUESDAY)) == ["2017-06-28 20:00/2017-06-28 20:01"]
    assert read(solve(group[::-1], TUESDAY)) == ["2017-06-28 20:00/2017-06-28 20:01"]


def test_the_minutes_of_a_band_and_the_seconds_and_the_zone_of_a_clock_stay():
    day = on(0, (2017, 6, 28))
    band = DateSpan(AstroDate(2017, 6, 27, 6, 30), AstroDate(2017, 6, 27, 11, 45))
    forenoon = fact(Kind.PART, 1, band, part=PartOfDay("part", band, 0, {}))
    assert read(solve([day, forenoon], TUESDAY)) == ["2017-06-28 06:30/2017-06-28 11:45"]
    utc = time(8, 30, 15, tzinfo=timezone.utc)
    at = AstroDate.from_datetime(datetime.combine(date(2017, 6, 27), utc))
    zoned = fact(Kind.CLOCK, 1, DateSpan(at, at + timedelta(seconds=1)), times=(utc,))
    only, = solve([day, zoned], TUESDAY)
    assert only.span.start == AstroDate(2017, 6, 28, 8, 30, 15, tzinfo=timezone.utc)
    assert only.span.start.tzinfo is timezone.utc
    assert only.span.end - only.span.start == timedelta(seconds=1)


def test_24_hours_that_start_at_3_are_no_single_day():
    # "in two days" said at 03:00 runs from 03:00
    shifted = days(0, span(datetime(2017, 6, 29, 3), days=1))
    only, = solve([shifted, clock(1, 8, 20)], TUESDAY)
    assert [reason for _, reason in only.unused] == [NO_SINGLE_DAY]
    minutes = days(0, span(datetime(2017, 6, 29, 0, 30), days=1))
    only, = solve([minutes, clock(1, 8, 20)], TUESDAY)
    assert [reason for _, reason in only.unused] == [NO_SINGLE_DAY]


def test_no_fact_has_no_solution():
    assert list(solve([], TUESDAY)) == []


# --- properties -------------------------------------------------------------

DATES = st.dates(date(2016, 1, 1), date(2019, 12, 31))
HOURS = st.dictionaries(st.integers(0, 23), st.one_of(st.none(), st.tuples(
    st.integers(0, 23), st.integers(0, 1))), max_size=6)


@st.composite
def events(draw, fixed=False):
    """``(facts, named day, start, anchor)``: the facts are derived from the time, so
    each of them holds it, and the anchor is at most 60 days before the named day."""
    named = draw(DATES)
    midnight = datetime(named.year, named.month, named.day)
    kinds = draw(st.lists(st.sampled_from(
        ["day", "period", "weekday", "month", "date", "clock", "part", "part"]),
        min_size=1, max_size=5))
    if fixed:
        kinds.append("day")
    at, minute = draw(st.integers(0, 23)), draw(st.integers(0, 59))
    said = draw(st.sampled_from([at, at % 12 or 12])) if at else draw(st.sampled_from([0, 12]))
    clocks, parts = "clock" in kinds, kinds.count("part")
    # beside a clock the parts can count the days from the named day in two ways
    shifts = [draw(st.integers(0, 1)) for _ in range(parts)]
    of_clock = [draw(st.booleans()) for _ in shifts]
    shift = min([s for s, own in zip(shifts, of_clock) if not own] or shifts, default=0)
    if not clocks:
        shifts = [shift] * parts
    start = midnight + timedelta(days=shift, hours=at, minutes=minute)
    facts = []
    for place, kind in enumerate(kinds):
        if kind == "day":
            facts.append(days(place, span(midnight, days=1)))
        elif kind == "period":
            back = draw(st.integers(0, 20))
            facts.append(days(place, span(midnight - timedelta(days=back),
                                          days=back + draw(st.integers(2, 20)))))
        elif kind == "weekday":
            facts.append(days(place, weekday=named.weekday()))
        elif kind == "month":
            facts.append(days(place, month=named.month))
        elif kind == "date":
            facts.append(days(place, day=named.day))
        elif kind == "clock":
            both = (said, (said + 12) % 24) if 1 <= said <= 12 else (said,)
            facts.append(clock(place, *both, minute=minute))
        else:
            offset, own = shifts.pop(), of_clock.pop() and bool(clocks)
            before = draw(st.integers(0, at)) if not clocks else 0
            facts.append(part(place, at - before, draw(st.integers(before + 1, before + 9)),
                              {**draw(HOURS), said: (at, offset)}, offset))
            facts[-1] = replace(facts[-1], part=replace(facts[-1].part, of_clock=own))
    anchor = midnight - timedelta(days=draw(st.integers(0, 60)), hours=draw(
        st.integers(0, 23)), minutes=draw(st.integers(0, 59)))
    return facts, named, start, anchor


@st.composite
def groups(draw):
    """The facts of an event, and in half of the groups one of another event."""
    facts, _, _, anchor = draw(events())
    if draw(st.booleans()):
        other = draw(st.sampled_from(draw(events())[0]))
        facts.append(replace(other, match=Match("MORE", (10, 11), {})))
    return facts, anchor


def some(group, anchor):
    return list(islice(solve(group, anchor), 60))


def named_day(solution):
    """The date that the day words name: the date of the result minus the offset."""
    clocks = [f for f in solution.used if f.kind is Kind.CLOCK]
    parts = [f.part for f in solution.used if f.kind is Kind.PART]
    offset = 0
    if parts and clocks:
        said = clocks[0].times[0].hour
        parts = [p for p in parts if not p.of_clock] or parts
        # an evening or a night takes the small hours behind it
        offset = min(p.hours[said][1] if p.hours[said]
                     and p.hours[said][0] == solution.span.start.hour else 1 for p in parts)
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
@given(events())
def test_an_event_has_the_time_that_its_facts_were_derived_from(event):
    group, named, start, anchor = event
    for solution in solve(group, anchor):
        if all(f.kind is Kind.DAY for f in solution.used):
            if solution.span.start.date() <= named < solution.span.end.date():
                return
        elif solution.span.start.datetime() <= start < solution.span.end.datetime() \
                and named_day(solution) == named:
            return
    pytest.fail(f"no solution holds {start}")


@settings(deadline=None)
@given(groups())
def test_each_fact_is_used_or_unused(given_group):
    group, anchor = given_group
    for solution in some(group, anchor):
        given_facts = Counter(f.match.span for f in group)
        assert given_facts == Counter(
            f.match.span for f in (*solution.used, *(f for f, _ in solution.unused)))
        assert {reason for _, reason in solution.unused} <= {NO_SINGLE_DAY, SAYS_NOTHING}


@settings(deadline=None)
@given(groups())
def test_a_solution_obeys_each_used_fact(given_group):
    group, anchor = given_group
    for solution in some(group, anchor):
        clocks = [f for f in solution.used if f.kind is Kind.CLOCK]
        for f in solution.used:
            if f.kind is Kind.DAY:
                assert holds(f.days, named_day(solution))
            if f.kind is Kind.CLOCK:
                assert solution.span.start.time() in f.times
            if f.kind is Kind.PART and clocks:
                hour = solution.span.start.hour
                assert all((f.part.hours[c.times[0].hour] or (None,))[0] == hour
                           or hour < 6 and f.part.hours[12] == (0, 1) for c in clocks)


def test_an_evening_does_not_move_the_midnight_that_another_day_word_dates():
    first = part(1, 0, 1, {0: (0, 0)})
    group = [clock(0, 0), first, on(3, (2016, 1, 1))]
    evening = part(4, 0, 1, {12: (0, 1)}, offset=1)
    assert read(solve(group, TUESDAY)) == ["2016-01-01 00:00/2016-01-01 00:01"]
    assert read(solve([*group, evening], TUESDAY)) == ["2016-01-01 00:00/2016-01-01 00:01"]
    # a word of the clock dates nothing: "friday evening at 1 am"
    group[1] = replace(first, part=first.part.on_the_date())
    assert read(solve([*group, evening], TUESDAY)) == ["2016-01-02 00:00/2016-01-02 00:01"]


@settings(deadline=None)
@given(events(fixed=True), st.booleans(), events())
def test_one_more_fact_adds_no_day_and_no_clock(event, related, other):
    group, _, _, anchor = event
    *smaller, fixed = group
    more = smaller.pop(0) if related and smaller else other[0][0]
    smaller.append(fixed)
    kinds = Counter(f.kind for f in smaller)
    # two parts can have no band in common and still allow the same clock
    assume(kinds[Kind.PART] < 2 or kinds[Kind.CLOCK])
    before = list(solve(smaller, anchor))
    for solution in solve([*smaller, replace(more, match=Match("MORE", (11, 12), {}))],
                          anchor):
        # a part of another event can move the clock to the next date, not the named day
        day = named_day(solution)
        assert any(s.span.start.date() <= day < s.span.end.date()
                   if not any(f.kind is not Kind.DAY for f in s.used)
                   else named_day(s) == day for s in before)
        if any(f.kind is Kind.CLOCK for f in solution.used):
            assert all(solution.span.start.time() in f.times
                       for f in smaller if f.kind is Kind.CLOCK)


@settings(deadline=None, max_examples=50)
@given(groups())
def test_the_order_of_the_facts_does_not_matter(given_group):
    group, anchor = given_group
    expected = some(group, anchor)
    assert all(some(order, anchor) == expected for order in islice(permutations(group), 24))


@settings(deadline=None)
@given(groups())
def test_the_solutions_differ_and_are_the_same_each_time(given_group):
    group, anchor = given_group
    solutions = some(group, anchor)
    assert solutions == some(group, anchor)
    starts = [s.span.start for s in solutions]
    assert len(set(starts)) == len(starts)
    if not any(f.days.spans for f in group if f.kind is Kind.DAY):
        assert starts == sorted(starts)


@settings(deadline=None)
@given(events(fixed=True), st.integers(-4000, 4000))
def test_the_anchor_does_not_change_the_solutions_of_fixed_dates(event, shift):
    group, _, _, anchor = event
    said, later = (Counter((s.span.start, s.span.end) for s in solve(group, at))
                   for at in (anchor, anchor + timedelta(days=shift)))
    assert said and said == later


def test_the_core_knows_no_language():
    for module in (solve_module, values_module):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        imported = {a.name for n in ast.walk(tree)
                    if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        assert not (names | imported) & {"LangSpec", "Token", "getattr", "hasattr"}
        assert not any("locale" in name or "loader" in name for name in imported)


def test_a_weekday_that_its_written_date_does_not_fit_is_unused():
    friday, june_30 = days(0, weekday=FRIDAY), days(1, month=6, day=30)
    fits = next(ahead(solve([friday, june_30], TUESDAY)))
    assert (read([fits]), fits.used, fits.unused) == (
        ["2017-06-30 00:00/2017-07-01 00:00"], (friday, june_30), ())
    july = datetime(2017, 7, 10, 13, 4)
    saturday = next(ahead(solve([friday, june_30], july), july))
    assert (read([saturday]), saturday.used, saturday.unused) == (
        ["2018-06-30 00:00/2018-07-01 00:00"], (june_30,), ((friday, OTHER_WEEKDAY),))
    # the day of the anchor is the next one until it ends
    today = list(ahead(solve([friday, june_30], datetime(2017, 6, 30, 14)),
                       datetime(2017, 6, 30, 14)))[0]
    assert (read([today]), today.unused) == (["2017-06-30 00:00/2017-07-01 00:00"], ())
    # "the 13th" is no weekday that can give way
    assert not list(solve([days(0, weekday=MONDAY, day=13), june_30], TUESDAY))
    # "tomorrow, friday" said on a tuesday names no day (ruling 15)
    assert not list(solve([on(0, (2017, 6, 28)), friday], TUESDAY))


@pytest.mark.parametrize("nth, expected", [
    # mondays of 2017: 5 12 19 26 June, 3 10 17 24 31 July, 7 14 21 28 August
    (1, ["2017-06-05", "2017-07-03", "2017-08-07"]), (-1, ["2017-06-26", "2017-07-31"]),
    (-2, ["2017-06-19", "2017-07-24"]), (5, ["2017-05-29", "2017-07-31"])])
def test_the_nth_weekday_is_one_day_in_each_month_that_has_it(nth, expected):
    got = islice(DaySet(weekday=MONDAY, nth=nth).candidates(TUESDAY), len(expected))
    assert [str(day.start.datetime().date()) for day in got] == expected


def test_two_ordinals_of_one_weekday_contradict_each_other():
    first, last = days(0, weekday=MONDAY, nth=1), days(1, weekday=MONDAY, nth=-1)
    assert not list(solve([first, last], TUESDAY))
    year = days(2, span(datetime(2017, 1, 1), days=365))
    may = days(3, month=5)
    assert read(solve([last, may, year], TUESDAY)) == ["2017-05-29 00:00/2017-05-30 00:00"]


@pytest.mark.parametrize("construction, expected", [
    # "next friday, july 7": the date wins.  "tomorrow, july 7" names no day
    ("weekday_ref", ["2017-07-07 00:00/2017-07-08 00:00"]), ("named_day", [])])
def test_a_written_date_wins_over_a_fixed_weekday_only(construction, expected):
    word = on(0, (2017, 6, 30))
    word = replace(word, match=replace(word.match, construction=construction))
    july_7 = days(1, month=7, day=7)
    assert read(islice(ahead(solve([word, july_7], TUESDAY)), 1)) == expected
