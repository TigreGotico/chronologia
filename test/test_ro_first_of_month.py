"""Romanian "întâi" as the first day of a month: "întâi mai" is 1 May.

"Întâi" is also "first" in the order of things, and "mai" is also "still":
"întâi mai mergem la magazin" is "first we still go to the shop".  The anchor is
1 June 2026, so the next May is May 2027.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans
from chronologia.spoken import spoken_date


def _day(year, month, day):
    return datetime(year, month, day), datetime(year, month, day + 1)


FIRST_OF_MAY = _day(2027, 5, 1)


def _span(text, hour):
    got = extract_timespan(text, "ro", datetime(2026, 6, 1, hour))
    return got and (got.span.start_datetime, got.span.end_datetime)


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text,expected", [
    ("întâi mai", FIRST_OF_MAY),
    ("Întâi Mai", FIRST_OF_MAY),
    ("întîi mai", FIRST_OF_MAY),
    ("întâi mai 2027", FIRST_OF_MAY),
    ("întâi mai, plecăm la mare", FIRST_OF_MAY),
    ("vineri, întâi mai", FIRST_OF_MAY),
    ("pe întâi mai mergem la mare", FIRST_OF_MAY),
    ("mergem la mare pe întâi mai", FIRST_OF_MAY),
    ("de întâi mai mergem la mare", FIRST_OF_MAY),
    ("ziua de întâi mai este liberă", FIRST_OF_MAY),
    ("de la întâi mai la 5 mai", (FIRST_OF_MAY[0], datetime(2027, 5, 6))),
    ("de la 28 aprilie până la întâi mai",
     (datetime(2027, 4, 28), FIRST_OF_MAY[1])),
    ("întâi iulie", _day(2026, 7, 1)),
    ("pe întâi iulie mergem la mare", _day(2026, 7, 1)),
    ("intai septembrie", _day(2026, 9, 1)),
    ("întâi decembrie 1918", _day(1918, 12, 1)),
])
def test_the_first_of_a_month(text, expected, hour):
    assert _span(text, hour) == expected


def _clock(hour):
    return datetime(2027, 5, 1, hour), datetime(2027, 5, 1, hour, 1)


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text", [
    "pe întâi mai la ora 8", "întâi mai la ora 8", "întâi mai ora 8",
    "ne vedem pe întâi mai la ora 8",
])
def test_the_first_of_may_with_a_clock(text, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert _span(text, hour) == _clock(8)
    [mention] = extract_timespans(text, "ro", anchor)
    assert (mention.span.start_datetime, mention.span.end_datetime) == _clock(8)


@pytest.mark.parametrize("text,plain", [
    ("întâi mai seara", "1 mai seara"),
    ("întâi mai la prânz", "1 mai la prânz"),
    ("întâi mai la miezul nopții", "1 mai la miezul nopții"),
    ("pe întâi mai dimineața", "pe 1 mai dimineața"),
    ("întâi mai 2027 la ora 8", "1 mai 2027 la ora 8"),
    ("pe întâi iulie la ora 8", "pe 1 iulie la ora 8"),
])
def test_the_word_reads_as_the_digit(text, plain):
    anchor = datetime(2026, 6, 1, 9)
    assert _span(text, 9) == _span(plain, 9) is not None
    spans = [[m.span for m in extract_timespans(t, "ro", anchor)]
             for t in (text, plain)]
    assert spans[0] == spans[1] != []


@pytest.mark.parametrize("text", [
    "întâi mai mergem la magazin",
    "întâi mai la stânga",
    "mai întâi mergem la magazin",
    "mai întâi mai vreau o cafea",
    "mai întâi, mai mergem",
    "mai întâi mai",
    "am spus-o întâi, mai târziu am tăcut",
    "întâi noi plecăm",
    "locul întâi mai rar",
    "Carol Întâi mai trăia",
    pytest.param("întâi mai două cafele", marks=pytest.mark.xfail(
        strict=True, reason="#2437: \"mai două\" reads as 2 May")),
])
def test_the_ordinary_first_is_no_day(text):
    assert _span(text, 9) is None
    assert extract_timespans(text, "ro", datetime(2026, 6, 1, 9)) == []


def _month(year, month):
    return datetime(year, month, 1), datetime(year + month // 12, month % 12 + 1, 1)


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text,months", [
    ("mai întâi iunie, apoi iulie", [(2026, 6), (2026, 7)]),
    ("vreau mai întâi iulie, apoi august", [(2026, 7), (2026, 8)]),
    ("arată-mi mai întâi decembrie", [(2026, 12)]),
    ("facem mai întâi iunie", [(2026, 6)]),
    ("Mai întâi ianuarie, apoi februarie", [(2027, 1), (2027, 2)]),
    ("mai întâi septembrie, după aceea octombrie", [(2026, 9), (2026, 10)]),
    ("cel mai întâi iunie", [(2026, 6)]),
    ("arată-mi mai întâi decembrie 2026", [(2026, 12)]),
    ("verificăm mai întâi martie 2027", [(2027, 3)]),
    ("mai întîi iunie", [(2026, 6)]),
    ("mai intai iunie", [(2026, 6)]),
    ("mai întâi mai, apoi iunie", [(2026, 6)]),
])
def test_first_of_all_before_a_month_is_no_day(text, months, hour):
    expected = [_month(*month) for month in months]
    assert _span(text, hour) == expected[0]
    assert [(m.span.start_datetime, m.span.end_datetime) for m in
            extract_timespans(text, "ro", datetime(2026, 6, 1, hour))] == expected


def test_first_of_all_before_a_clock_or_an_evening_is_no_day():
    assert _span("mai întâi mai la ora 8 mergem", 9) == (
        datetime(2026, 6, 1, 20), datetime(2026, 6, 1, 20, 1))
    assert _span("mai întâi mai seara", 9) == _span("mai seara", 9) is not None


@pytest.mark.parametrize("text", [
    "întâi mai mergem la magazin pe 5 mai",
    "pe 5 mai întâi mai mergem la magazin",
    "pe 5 mai întâi mergem la mare",
])
def test_the_date_beside_the_ordinary_first_stays(text):
    assert _span(text, 9) == _day(2027, 5, 5)


@pytest.mark.parametrize("month", range(1, 13))
def test_the_spoken_first_of_each_month_reads_back(month):
    text = spoken_date("ro", day=1, month=month, year=2027)
    text = text if isinstance(text, str) else text[0]
    assert "întâi" in text
    assert _span(text, 9) == _day(2027, month, 1)
