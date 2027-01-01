"""Greek "το βράδυ" beside a clock: 1 to 3 are small hours, 6 to 11 are in the
evening and twelve is midnight; 4 and 5 are open (rulings 36 and 40)."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans

NOON = datetime(2017, 6, 27, 13, 4)
URL = "https://github.com/TigreGotico/chronologia/issues/"


def at(day, hour, minute=0):
    return datetime(2017, 6, day, hour, minute)


@pytest.mark.parametrize("text,start,remainder", [
    ("στις 2 το βράδυ ακούστηκαν δύο εκρήξεις", at(28, 2),
     "ακούστηκαν δύο εκρήξεις"),
    ("στις 3 το βράδυ", at(28, 3), ""),
    ("στις τρεις το βράδυ", at(28, 3), ""),
    ("στις 2:30 το βράδυ", at(28, 2, 30), ""),
    ("στις δύο και μισή το βράδυ", at(28, 2, 30), ""),
    ("ξύπνησέ με αύριο στις 2 το βράδυ", at(28, 2), "ξύπνησέ με"),
    ("την Παρασκευή στις 2 το βράδυ", at(30, 2), ""),
    ("στις 4 το βράδυ", at(27, 16), ""),
    ("στις πέντε το βράδυ", at(27, 17), ""),
    ("στις 4:30 το βράδυ", at(27, 16, 30), ""),
    ("την Παρασκευή στις 5 το βράδυ", at(30, 17), ""),
    ("στις 7 το βράδυ", at(27, 19), ""),
    ("στις 8 το βράδυ", at(27, 20), ""),
    ("στις 9 το βράδυ", at(27, 21), ""),
    ("αύριο στις 10 το βράδυ", at(28, 22), ""),
    ("αύριο το βράδυ στις 9", at(28, 21), ""),
    ("στις 12 το βράδυ", at(28, 0), ""),
    ("στις 21 το βράδυ", at(27, 21), ""),
    ("στις 2 το απόγευμα", at(27, 14), ""),
    ("στις 2 τη νύχτα", at(28, 2), ""),
    ("σε δύο ώρες το βράδυ", at(27, 15, 4), "το βράδυ"),
    pytest.param("καλό βράδυ, στις 9", at(27, 21), "καλό βράδυ", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2373")),
    pytest.param("καλό βράδυ στις 9", at(27, 21), "καλό βράδυ", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2373")),
    ("στις 2, το βράδυ θα βρέξει", at(27, 14), "θα βρέξει"),
    ("στις 9, το βράδυ θα βρέξει", at(27, 21), "θα βρέξει"),
    ("στις 9, το βράδυ", at(27, 21), ""),
    ("στις 6 το βράδυ", at(27, 18), ""),
    ("αύριο στις 7:30 το βράδυ", at(28, 19, 30), ""),
    ("το Σάββατο το βράδυ στις 10", datetime(2017, 7, 1, 22), ""),
    pytest.param("το βράδυ στις 3", at(28, 3), "", marks=pytest.mark.xfail(
        raises=AssertionError, strict=True, reason=URL + "2108")),
    pytest.param("αύριο το βράδυ στις 2", at(29, 2), "",
                 marks=pytest.mark.xfail(
                     raises=AssertionError, strict=True, reason=URL + "2108")),
])
def test_clock_beside_vrady(text, start, remainder):
    found = extract_timespan(text, "el", NOON)
    assert found.span.start.datetime() == start
    assert found.remainder == remainder


@pytest.mark.parametrize("text,start,end", [
    ("από τις 9 μέχρι τις 11 το βράδυ", at(27, 21), at(27, 23, 1)),
    ("από τις δέκα μέχρι τις δύο το βράδυ", at(27, 22), at(28, 2, 1)),
    ("από τις 9 μέχρι τις 5", at(28, 9), at(28, 17, 1)),
    ("το βράδυ", at(27, 17), at(27, 20)),
    ("αύριο το βράδυ", at(28, 17), at(28, 20)),
])
def test_spans_with_vrady(text, start, end):
    span = extract_timespan(text, "el", NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


def test_a_day_and_a_month_are_no_clock():
    assert extract_timespan("στις 5/6 το βράδυ", "el", NOON) is None


def test_the_next_clause_keeps_its_day():
    found = extract_timespans("στις 11 το βράδυ, αύριο φεύγουμε", "el", NOON)
    assert [m.span.start.datetime() for m in found] == [at(27, 23), at(28, 0)]


def test_a_rule_beside_vrady():
    rule, _ = extract_recurrence("κάθε μέρα στις 2 το βράδυ", "el", NOON)
    assert rule.to_string() == "FREQ=DAILY;BYHOUR=2"


def test_the_span_is_one_minute():
    span = extract_timespan("στις 3 το βράδυ", "el", NOON).span
    assert (span.end.datetime() - span.start.datetime()
            == timedelta(minutes=1))
