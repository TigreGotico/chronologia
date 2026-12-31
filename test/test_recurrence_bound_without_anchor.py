"""``extract_recurrence`` reads an end bound without an ``anchor`` (chronologia#2020).

The anchor is optional and stands for now when it is left out.  A bound that names
its year is the same date whenever the suite runs; the others are checked against
the clock.
"""
from datetime import datetime, timedelta

import pytest
from dateutil.relativedelta import relativedelta

from chronologia import extract_recurrence


@pytest.mark.parametrize("text, rule", [
    ("every friday until march 3 2030", "FREQ=WEEKLY;UNTIL=20300303T000000;BYDAY=FR"),
    ("every day until 2030", "FREQ=DAILY;UNTIL=20300101T000000"),
    ("every monday at 9 until march 3 2030",
     "FREQ=WEEKLY;UNTIL=20300303T090000;BYDAY=MO;BYHOUR=9"),
    ("every day before march 3 2030", "FREQ=DAILY;UNTIL=20300303T000000"),
])
def test_a_dated_bound_needs_no_anchor(text, rule):
    found = extract_recurrence(text, "en")
    assert found[0].to_string() == rule
    assert found[1] == ""


@pytest.mark.parametrize("text, days", [
    ("every friday until next month", 31),
    ("every friday until tomorrow", 1),
])
def test_a_relative_bound_counts_from_now(text, days):
    before = datetime.now()
    found = extract_recurrence(text, "en")
    after = datetime.now()
    until = found[0].until.datetime()
    assert found[1] == ""
    assert until.time() == datetime.min.time()
    assert before < until <= after + timedelta(days=days)


def test_a_bare_month_bound_reads_without_an_anchor():
    # in June the bound may be the June that has begun, so only its month is fixed
    found = extract_recurrence("every friday until june", "en")
    assert found[0].to_string().startswith("FREQ=WEEKLY;UNTIL=")
    assert found[0].until.month == 6
    assert found[1] == ""


def test_a_calendar_length_counts_from_now():
    before = datetime.now()
    found = extract_recurrence("every day for 3 months", "en")
    after = datetime.now()
    # three calendar months are 89 to 92 days, so the count depends on today
    days = {(now + relativedelta(months=3) - now).days for now in (before, after)}
    assert found[0].to_string() in {f"FREQ=DAILY;COUNT={n}" for n in days}
    assert found[1] == ""
