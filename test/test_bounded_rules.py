"""A short rule or number from outside ends after a bounded amount of work."""
from datetime import datetime, timedelta
from itertools import islice

import pytest

from chronologia import occurrences, parse_rrule, recurrence
from chronologia.cosmology import lookback_gyr, lookback_time
from chronologia.recurrence import RuleNeverOccursError
from chronologia.spoken import spoken_duration
from chronologia.written import written_duration

START = datetime(2017, 6, 27)
#: the days of the 400 years after which the Gregorian calendar repeats
CYCLE = 146_097


@pytest.mark.parametrize("rule", [
    "FREQ=YEARLY;BYSETPOS=300;BYDAY=MO;COUNT=1",
    "FREQ=YEARLY;BYMONTH=1;BYYEARDAY=366;COUNT=1",
    "FREQ=YEARLY;BYDAY=53MO;BYMONTH=2;COUNT=1",
    "FREQ=YEARLY;INTERVAL=400;BYMONTHDAY=29;BYMONTH=2;BYDAY=MO;COUNT=1",
    "FREQ=MONTHLY;BYDAY=6MO;COUNT=1",
    "FREQ=WEEKLY;BYSETPOS=8;BYDAY=MO;COUNT=1",
    "FREQ=DAILY;INTERVAL=7;BYDAY=MO;COUNT=1",
])
def test_a_rule_with_no_day_tests_one_cycle_of_the_calendar(rule, monkeypatch):
    tested = []
    matches = recurrence._matches
    monkeypatch.setattr(recurrence, "_matches", lambda *a: tested.append(1) or matches(*a))
    with pytest.raises(RuleNeverOccursError, match="never occurs"):
        next(occurrences(parse_rrule(rule), START))
    assert len(tested) <= CYCLE + 366


@pytest.mark.parametrize("ordinal", ["60MO", "-54FR", "999999999MO"])
def test_a_weekday_ordinal_outside_the_grammar_is_refused(ordinal):
    with pytest.raises(ValueError, match="1..53"):
        parse_rrule(f"FREQ=YEARLY;BYDAY={ordinal};COUNT=1")


# Each date is worked out from the calendar with datetime, not with the engine.
def test_no_rare_rule_is_lost():
    def first(rule, start=START):
        return next(occurrences(parse_rrule(rule), start)).start.datetime()

    days = [START + timedelta(days=n) for n in range(CYCLE)]
    leap_monday = next(d for d in days if (d.month, d.day, d.weekday()) == (2, 29, 0))
    assert first("FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=29;BYDAY=MO;COUNT=1") == leap_monday
    assert first("FREQ=YEARLY;BYWEEKNO=53;BYDAY=TH;COUNT=1") == next(
        d for d in days if d.isocalendar()[1:] == (53, 4))
    assert first("FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=13;BYDAY=FR;COUNT=1") == next(
        d for d in days if (d.month, d.day, d.weekday()) == (2, 13, 4))
    assert first("FREQ=YEARLY;BYDAY=53MO;COUNT=1") == next(
        d for d in days if d.weekday() == 0 and d.timetuple().tm_yday > 364)
    assert first("FREQ=YEARLY;BYYEARDAY=366;BYDAY=SU;COUNT=1") == next(
        d for d in days if d.weekday() == 6 and d.timetuple().tm_yday == 366)


def test_a_day_at_the_far_end_of_the_cycle_is_found():
    start = datetime(2017, 6, 27)
    day = start
    while (day.month, day.day) != (2, 29):
        day += timedelta(days=101)
    rule = parse_rrule("FREQ=DAILY;INTERVAL=101;BYMONTH=2;BYMONTHDAY=29;COUNT=1")
    assert next(occurrences(rule, start)).start.datetime() == day
    # every 97 years from 2004: 2101, 2198, 2295, 2392 is the first leap year
    rule = parse_rrule("FREQ=YEARLY;INTERVAL=97;BYMONTH=2;BYMONTHDAY=29;COUNT=2")
    assert [s.start.year for s in islice(occurrences(rule, datetime(2004, 1, 1)), 2)] == [2004, 2392]


@pytest.mark.parametrize("z", ["1E101", "1E308", "1E309"])
def test_a_redshift_over_the_limit_is_a_value_error(z):
    with pytest.raises(ValueError, match="redshift z must be"):
        lookback_time(z)


def test_a_redshift_at_the_limit_gives_the_age_of_the_model():
    assert lookback_gyr(1e100) == pytest.approx(13.8, abs=0.05)


@pytest.mark.parametrize("write", [spoken_duration, written_duration])
@pytest.mark.parametrize("seconds", [10 ** 400, -10 ** 400, float("inf"), float("nan")],
                         ids=["huge", "minus huge", "inf", "nan"])
def test_a_length_that_fits_no_float_is_a_value_error(write, seconds):
    with pytest.raises(ValueError, match="not a length of time"):
        write("en", seconds)
