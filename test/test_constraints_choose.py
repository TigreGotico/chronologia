"""rank() on made-up facts: the order of the readings of one event.  The expected
dates come from docs/rulings.md and from calendar arithmetic."""
from dataclasses import replace
from datetime import datetime, time, timedelta

import pytest

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.constraints.choose import rank
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.values import DaySet, Fact, Kind, PartOfDay
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.model import Match, Resolution, Token

TUESDAY = datetime(2017, 6, 27, 13, 4)
FRIDAY = datetime(2017, 6, 30, 14, 0)
MON, TUE, FRI = 0, 1, 4
EN = load_lang_spec("en")


def span(start, **width):
    first = AstroDate.from_datetime(start)
    return DateSpan(first, first + timedelta(**width))


def day(*date):
    return span(datetime(*date), days=1)


def fact(kind, value, construction, slots, **fields):
    match = Match(construction, (0, 1), slots)
    return Fact(kind, match, Resolution(value, (0,)), **fields)


def on(*spans, word=None):
    """A day that the words fix; ``word`` is the day word that names it."""
    slots = {"DAY_WORD": Token(word, word, 0)} if word else {}
    return fact(Kind.DAY, spans[0], "named_day" if word else "weekday_ref", slots,
                days=DaySet(spans))


def each(**repeating):
    days = DaySet(**repeating)
    return fact(Kind.DAY, next(days.candidates(TUESDAY)), "weekday_ref", {}, days=days)


def part(start, width, hours, offset=0):
    answer = span(datetime(2017, 6, 27 + offset, start), hours=width)
    return fact(Kind.PART, answer, "daypart_ref", {},
                part=PartOfDay("part", answer, offset, hours))


def at(hour, minute=0, as_written=False):
    """A clock: the hour as said, and the other half of the day."""
    hours = (hour, (hour + 12) % 24) if 1 <= hour <= 12 else (hour,)
    value = span(datetime(2017, 6, 27, hour, minute), minutes=1)
    return fact(Kind.CLOCK, value, "clock_time", {}, as_written=as_written,
                times=tuple(time(h, minute) for h in hours))


def ranked(anchor, *group, began=timedelta(0)):
    """``[(start of the reading, factor)]``, the best first."""
    return [(f"{s.span.start.datetime():%Y-%m-%d %H:%M}", moment)
            for s, moment in rank(solve(group, anchor - began), group, anchor, EN)]


def readings(*args, **kwargs):
    return [start for start, _ in ranked(*args, **kwargs)]


TODAY = on(day(2017, 6, 27), word="today")
TOMORROW = on(day(2017, 6, 28), word="tomorrow")
YESTERDAY = on(day(2017, 6, 26), word="yesterday")
MORNING = part(6, 6, {7: (7, 0), 8: (8, 0), 10: (10, 0), 15: None})
EVENING = part(18, 3, {8: (20, 0), 9: (21, 0), 10: (22, 0)})
# ruling 40: a night word of the day, and a night word of the clock
NIGHT_OF_DAY = part(21, 9, {2: (2, 1), 9: (21, 0), 11: (23, 0), 12: (0, 1)})
NIGHT_OF_CLOCK = part(21, 9, {2: (2, 0), 3: (3, 0), 11: (23, 0), 12: (0, 1)})


# --- the rulings ------------------------------------------------------------

@pytest.mark.parametrize("anchor, group, expected", [
    (TUESDAY, (at(7), MORNING), "2017-06-28 07:00"),
    (TUESDAY, (each(month=1, day=5),), "2018-01-05 00:00"),
    # an instant equal to the anchor is the anchor
    (TUESDAY.replace(minute=0), (at(1),), "2017-06-27 13:00"),
])
def test_ruling_c_the_next_occurrence(anchor, group, expected):
    assert readings(anchor, *group)[0] == expected


@pytest.mark.parametrize("month, expected", [
    (1, "2018-01-01 00:00"), (6, "2017-06-01 00:00"), (5, "2018-05-01 00:00"),
    (7, "2017-07-01 00:00")])
def test_ruling_1_a_month_that_holds_the_anchor_is_this_month(month, expected):
    assert readings(datetime(2017, 6, 15), each(month=month))[0] == expected


def test_ruling_6_a_weekday_said_on_that_weekday_is_today():
    assert readings(FRIDAY, each(weekday=FRI))[0] == "2017-06-30 00:00"
    assert readings(TUESDAY, each(weekday=FRI))[0] == "2017-06-30 00:00"


def test_ruling_15_a_weekday_that_is_not_the_day_word_gives_no_reading():
    # "amanhã segunda-feira" said on Saturday 24 June 2017
    sunday = on(day(2017, 6, 25), word="tomorrow")
    saturday = datetime(2017, 6, 24, 13, 4)
    assert readings(saturday, sunday, each(weekday=MON)) == []
    assert readings(saturday, sunday, each(weekday=6)) == ["2017-06-25 00:00"]


def test_ruling_16_this_tuesday_stays_and_a_bare_tuesday_moves_on():
    ten = at(10)
    assert readings(TUESDAY, on(day(2017, 6, 27)), ten)[0] == "2017-06-27 10:00"
    assert readings(TUESDAY, each(weekday=TUE), ten)[0] == "2017-07-04 10:00"
    morning = TUESDAY.replace(hour=9)
    assert readings(morning, each(weekday=TUE), ten)[0] == "2017-06-27 10:00"
    # a part of the day is a span: it moves on when it has ended
    assert readings(TUESDAY, each(weekday=TUE), MORNING)[0] == "2017-07-04 06:00"
    assert readings(morning, each(weekday=TUE), MORNING)[0] == "2017-06-27 06:00"


def test_a_date_that_is_the_day_of_the_anchor_stays():
    # ruling 1: "a day equal to the anchor's day is that day"
    for date in (each(month=6, day=27), each(day=27)):
        assert readings(TUESDAY, date, at(9))[0] == "2017-06-27 09:00"
        assert readings(TUESDAY, date, MORNING)[0] == "2017-06-27 06:00"
    assert readings(TUESDAY, each(day=26), at(9))[0] == "2017-07-26 09:00"
    assert readings(TUESDAY, each(month=6, day=26), at(9))[0] == "2018-06-26 09:00"


@pytest.mark.parametrize("anchor, group, expected", [
    pytest.param("15:00", (at(8),), "2017-06-27 20:00", id="at 8, afternoon"),
    pytest.param("06:00", (at(8),), "2017-06-27 08:00", id="at 8, morning"),
    pytest.param("13:04", (at(10, 30),), "2017-06-27 22:30", id="às 10 e meia"),
    pytest.param("15:00", (at(12),), "2017-06-28 00:00", id="at 12"),
    pytest.param("13:04", (TOMORROW, at(8)), "2017-06-28 08:00", id="tomorrow at 8"),
    pytest.param("13:04", (at(10), MORNING), "2017-06-28 10:00", id="às 10 da manhã"),
    # "halb drei Uhr" keeps the twelve-hour count
    pytest.param("13:04", (at(2, 30),), "2017-06-27 14:30", id="um halb drei Uhr"),
    pytest.param("13:04", (at(9),), "2017-06-27 21:00", id="um 9"),
    pytest.param("13:04", (at(9, as_written=True),), "2017-06-28 09:00", id="um 9 Uhr"),
    pytest.param("13:04", (at(21),), "2017-06-27 21:00", id="um 21 Uhr"),
    pytest.param("13:04", (at(8, 5, as_written=True),), "2017-06-28 08:05",
                 id="les vuit hores i cinc minuts"),
    pytest.param("13:04", (at(9, as_written=True), EVENING), "2017-06-27 21:00",
                 id="um 9 Uhr abends"),
    pytest.param("13:04", (at(12, as_written=True),), "2017-06-28 12:00", id="um 12 Uhr"),
    pytest.param("13:04", (at(12, as_written=True), NIGHT_OF_CLOCK), "2017-06-28 00:00",
                 id="um zwölf Uhr nachts"),
])
def test_ruling_17_a_lone_spoken_hour(anchor, group, expected):
    said = datetime.fromisoformat(f"2017-06-27 {anchor}")
    assert readings(said, *group)[0] == expected


def test_ruling_20_a_clock_against_its_part_of_the_day_gives_no_reading():
    assert readings(TUESDAY, at(15), MORNING) == []


@pytest.mark.parametrize("anchor, group, expected", [
    ("13:04", (at(6, 30),), "2017-06-27 18:30"),
    ("15:00", (at(3, 30),), "2017-06-27 15:30"),
    ("15:00", (at(3, 30, as_written=True),), "2017-06-28 03:30"),
    ("13:04", (at(12, 30, as_written=True),), "2017-06-28 12:30"),
    ("13:04", (at(15, 30),), "2017-06-27 15:30"),
    ("15:00", (TODAY, at(3, 30)), "2017-06-27 15:30"),
    ("13:04", (TOMORROW, at(6, 30)), "2017-06-28 06:30"),
])
def test_ruling_23_a_digit_clock(anchor, group, expected):
    said_at = datetime.fromisoformat(f"2017-06-27 {anchor}")
    assert readings(said_at, *group)[0] == expected


def test_a_clock_that_reads_as_written_has_no_other_half():
    half_past_three = at(3, 30, as_written=True)
    assert readings(TUESDAY.replace(hour=2), half_past_three) == ["2017-06-27 03:30"]
    assert readings(TUESDAY, TOMORROW, half_past_three) == ["2017-06-28 03:30"]


@pytest.mark.parametrize("anchor, expected", [
    ("15:00", "2017-06-27 17:00"), ("03:00", "2017-06-27 05:00"),
    # both have passed: the hour as written
    ("18:00", "2017-06-27 05:00")])
def test_ruling_26_today_stays_today(anchor, expected):
    said_at = datetime.fromisoformat(f"2017-06-27 {anchor}")
    assert readings(said_at, TODAY, at(5))[0] == expected


def test_ruling_26_noon_that_has_passed_reads_as_written():
    # the other half, 00:00, is the earlier one
    assert readings(TUESDAY.replace(hour=15), TODAY, at(12))[0] == "2017-06-27 12:00"


def test_a_lone_clock_passes_at_its_start():
    # rulings C and 37: an instant before the anchor has passed
    assert readings(TUESDAY.replace(hour=8, minute=0, second=30), at(8))[0] == (
        "2017-06-27 20:00")


def test_a_clock_of_a_named_day_passes_at_its_end():
    # open: ruling C moves it on a week, and rulings 1 and 6 keep the minute that
    # holds the anchor; the reader keeps it
    said = TUESDAY.replace(second=30)
    assert readings(said, each(weekday=TUE), at(13, 4))[0] == "2017-06-27 13:04"
    assert readings(said.replace(minute=5), each(weekday=TUE), at(13, 4))[0] == (
        "2017-07-04 13:04")


@pytest.mark.parametrize("hour, expected", [
    (11, "2017-06-27 23:00"), (3, "2017-06-28 03:00"), (12, "2017-06-28 00:00")])
def test_ruling_36_a_night_word_beside_the_clock(hour, expected):
    said = at(hour, as_written=True)
    assert readings(TUESDAY, said, NIGHT_OF_CLOCK)[0] == expected


def tonight(anchor):
    """The day of "tonight"; just after midnight the night before is one too."""
    first = day(anchor.year, anchor.month, anchor.day)
    if anchor.hour >= 4:
        return on(first)
    return on(first, DateSpan(first.start - timedelta(days=1), first.start))


@pytest.mark.parametrize("anchor, said, expected", [
    ("2017-06-27 13:04", (2,), "2017-06-28 02:00"),
    ("2017-06-28 00:30", (2,), "2017-06-28 02:00"),
    ("2017-06-28 03:30", (2,), "2017-06-29 02:00"),
    ("2017-06-27 13:04", (9,), "2017-06-27 21:00"),
    ("2017-06-28 00:30", (9,), "2017-06-28 21:00"),
    # it names the coming night
    ("2017-06-28 00:20", (12, 30), "2017-06-29 00:30"),
])
def test_ruling_40_tonight(anchor, said, expected):
    said_at = datetime.fromisoformat(anchor)
    assert readings(said_at, tonight(said_at), NIGHT_OF_DAY, at(*said))[0] == expected


def test_ruling_40_a_night_of_the_day_and_a_night_of_the_clock():
    two = at(2)
    assert readings(TUESDAY, two, each(weekday=FRI), NIGHT_OF_DAY)[0] == "2017-07-01 02:00"
    assert readings(TUESDAY, each(weekday=FRI), two, NIGHT_OF_CLOCK)[0] == "2017-06-30 02:00"
    # said in the night that Friday began
    saturday = datetime(2017, 7, 1, 0, 30)
    assert readings(saturday, two, each(weekday=FRI), NIGHT_OF_DAY)[0] == "2017-07-01 02:00"


@pytest.mark.parametrize("anchor, expected", [
    ("2017-06-28 00:20", "2017-06-28 00:30"), ("2017-06-28 00:30", "2017-06-28 00:30"),
    ("2017-06-28 00:31", "2017-06-29 00:30"), ("2017-06-27 13:04", "2017-06-28 00:30")])
def test_ruling_40_half_past_twelve_at_night_is_in_the_night_that_runs(anchor, expected):
    # that night began the day before, so the solutions start there
    said_at = datetime.fromisoformat(anchor)
    assert readings(said_at, at(12, 30, as_written=True), NIGHT_OF_CLOCK,
                    began=timedelta(days=1))[0] == expected


# --- the worked examples ----------------------------------------------------

@pytest.mark.parametrize("group, expected", [
    ((TOMORROW, at(8), EVENING), ["2017-06-28 20:00"]),
    ((each(weekday=FRI), EVENING, at(8)), ["2017-06-30 20:00"]),
    ((each(weekday=MON), at(10), EVENING), ["2017-07-03 22:00"]),
    ((at(8),), ["2017-06-27 20:00", "2017-06-28 08:00"]),
    ((TOMORROW, at(8)), ["2017-06-28 08:00", "2017-06-28 20:00"]),
    ((each(weekday=FRI), each(day=13)), ["2017-10-13 00:00"]),
])
def test_the_worked_examples(group, expected):
    assert readings(TUESDAY, *group)[:len(expected)] == expected


def test_a_weekday_in_a_period_is_the_next_one():
    # ruling C: "friday this month", with the fridays 2, 9, 16, 23 and 30 June
    june = on(span(datetime(2017, 6, 1), days=30))
    friday = each(weekday=FRI)
    assert readings(TUESDAY, june, friday)[0] == "2017-06-30 00:00"
    assert readings(datetime(2017, 6, 14, 9), june, friday)[0] == "2017-06-16 00:00"
    # "friday last week at 9": the day that the period leaves, and the hour as said
    week = on(span(datetime(2017, 6, 19), days=7))
    assert ranked(TUESDAY, week, friday, at(9))[0] == ("2017-06-23 09:00", 1.0)
    # "friday this week at 9" said on that friday: ruling 16
    week = on(span(datetime(2017, 6, 26), days=7))
    assert readings(FRIDAY, week, friday, at(9))[0] == "2017-06-30 09:00"


def test_open_a_weekday_that_has_passed_in_its_period():
    # open, no ruling says it: "monday in this month", with the mondays 5, 12, 19
    # and 26 June behind the anchor
    june = on(span(datetime(2017, 6, 1), days=30))
    monday = each(weekday=MON)
    assert readings(TUESDAY, june, monday) == [
        "2017-06-26 00:00", "2017-06-19 00:00", "2017-06-12 00:00", "2017-06-05 00:00"]
    assert readings(TUESDAY, june, monday, at(9))[0] == "2017-06-26 09:00"
    # the friday ahead, then the ones behind, the nearest first
    assert readings(TUESDAY, june, each(weekday=FRI))[:2] == [
        "2017-06-30 00:00", "2017-06-23 00:00"]


def test_a_period_with_an_unused_clock_is_the_reading():
    week = on(span(datetime(2017, 7, 3), days=7))
    assert ranked(TUESDAY, week, at(8)) == [("2017-07-03 00:00", 1.0)]


# --- the moment of speaking -------------------------------------------------

def moment(anchor, start, *group):
    return dict(ranked(anchor, *group))[start]


def test_a_reading_that_has_ended_is_much_weaker():
    friday_at_9 = each(weekday=FRI), at(9)
    after = ranked(FRIDAY, *friday_at_9)
    assert after[0][0] == "2017-07-07 09:00" and after[-1][0] == "2017-06-30 09:00"
    assert after[-1][1] < after[0][1] / 2
    before = ranked(FRIDAY.replace(hour=8), *friday_at_9)
    assert before[0][0] == "2017-06-30 09:00"
    assert before[0][1] > after[-1][1]


def test_a_word_of_the_past_takes_no_penalty():
    nine = at(9)
    for anchor in (TUESDAY, TUESDAY.replace(hour=22)):
        said = ranked(anchor, YESTERDAY, nine)
        assert said[0] == ("2017-06-26 09:00", 1.0)
    # "this tuesday at 9" names no past day
    assert moment(TUESDAY, "2017-06-27 09:00", on(day(2017, 6, 27)), nine) < 1.0


def test_the_gap_between_two_readings_decides_how_sure_the_first_is():
    eight = at(8)
    close = ranked(TUESDAY.replace(hour=7, minute=58), eight)
    wide = ranked(TUESDAY.replace(hour=13, minute=0), eight)
    assert [start for start, _ in close] == ["2017-06-27 08:00", "2017-06-27 20:00"]
    assert [start for start, _ in wide] == [
        "2017-06-27 20:00", "2017-06-28 08:00", "2017-06-27 08:00"]
    assert close[0][1] > wide[0][1] > wide[1][1] > close[1][1]


def test_today_leaves_two_readings_while_both_are_ahead():
    first, second = ranked(TUESDAY.replace(hour=3), TODAY, at(5))
    assert (first[0], second[0]) == ("2017-06-27 05:00", "2017-06-27 17:00")
    assert 1 > first[1] > second[1]


def test_tomorrow_is_less_sure_when_the_date_has_just_changed():
    eight = at(8)
    night = datetime(2017, 6, 28, 0, 30)
    just = on(day(2017, 6, 29), day(2017, 6, 28), word="tomorrow")
    late = ranked(night, just, eight)
    assert [start for start, _ in late[:2]] == ["2017-06-29 08:00", "2017-06-28 08:00"]
    assert late[0][1] > late[1][1]
    assert late[0][1] < moment(TUESDAY, "2017-06-28 08:00", TOMORROW, eight)


def test_tonight_is_less_sure_when_the_date_has_just_changed():
    night, two = datetime(2017, 6, 28, 0, 30), at(2)
    late = ranked(night, tonight(night), NIGHT_OF_DAY, two)
    assert [start for start, _ in late] == ["2017-06-28 02:00", "2017-06-29 02:00"]
    assert late[0][1] > late[1][1]
    assert late[0][1] < ranked(TUESDAY, tonight(TUESDAY), NIGHT_OF_DAY, two)[0][1]


# --- properties -------------------------------------------------------------

GROUPS = [(at(8),), (each(weekday=FRI), at(9)),
          (TODAY, at(5)), (TOMORROW, at(8)),
          (on(day(2017, 6, 27)), at(9)), (YESTERDAY, at(9)),
          (each(month=6),), (each(weekday=TUE), MORNING), (at(3, 30, as_written=True),)]
ANCHORS = [datetime(2017, 6, 27, h, m) + timedelta(days=d) for d in range(5)
           for h, m in ((0, 0), (0, 30), (8, 0), (9, 0), (14, 0), (20, 0), (22, 0))]


@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("anchor", ANCHORS, ids=str)
def test_the_factor_keeps_the_order_and_its_limits(anchor, group):
    result = ranked(anchor, *group)
    factors = [factor for _, factor in result]
    assert result and all(0 < factor <= 1 for factor in factors)
    assert factors == sorted(factors, reverse=True)
    assert result == ranked(anchor, *group)


def test_the_anchor_moves_no_reading_of_a_fixed_day():
    fixed = on(day(2017, 6, 28)), at(9)
    assert {frozenset(readings(anchor, *fixed)) for anchor in ANCHORS} == {
        frozenset({"2017-06-28 09:00", "2017-06-28 21:00"})}


def test_a_solution_generator_is_not_run_to_its_end():
    group = [at(8)]
    solutions = solve(group, TUESDAY)
    rank(solutions, group, TUESDAY, EN)
    assert next(solutions).span.start.year == 2017


def test_a_time_ago_is_not_punished():
    # "two hours ago" names the past, also on the day of the anchor
    two_hours_ago = on(span(datetime(2017, 6, 27, 11, 4), minutes=1))
    assert ranked(TUESDAY, two_hours_ago) == [("2017-06-27 11:04", 1.0)]


def test_the_morning_after_a_night_is_not_the_named_day():
    # "the night of june 30, at 2 in the morning" said on 1 July: that night has
    # passed, and 1 July is not the day that is named
    night, morning = part(21, 9, {2: (2, 1)}), part(6, 6, {2: (2, 0)})
    morning = replace(morning, part=morning.part.on_the_date())
    assert readings(datetime(2017, 7, 1, 10), each(month=6, day=30), night, morning,
                    at(2)) == ["2018-07-01 02:00", "2017-07-01 02:00"]
