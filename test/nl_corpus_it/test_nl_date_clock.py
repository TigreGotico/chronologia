"""An Italian date with its day and then a whole hour: "il 5 giugno alle 9".

"alle" holds the article "le", and a number after a month and an article is a
day of the month in other sentences.  The values are worked out by hand: the
anchor is Monday 1 June 2026, so 5 June is the Friday of that week.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.extract.matcher import ConstructionMatcher

ANCHOR = datetime(2026, 6, 1)


@pytest.mark.parametrize("text,month,day,hour", [
    ("il cinque giugno alle nove", 6, 5, 9),
    ("il 5 giugno alle 9", 6, 5, 9),
    ("il 5 di giugno alle 9", 6, 5, 9),
    ("il 5 giugno alle nove di mattina", 6, 5, 9),
    ("il 5 giugno alle 9 di sera", 6, 5, 21),
    ("il cinque giugno alle ventuno", 6, 5, 21),
    ("il primo giugno alle due di notte", 6, 1, 2),
    ("venerdì cinque giugno alle nove di mattina", 6, 5, 9),
    ("venerdì 5 giugno, alle 9", 6, 5, 9),
    ("l'otto settembre alle sei di sera", 9, 8, 18),
    ("la sera del 5 giugno alle 9", 6, 5, 21),
    ("il 3 novembre alle 5", 11, 3, 5),
])
def test_a_date_and_an_hour(text, month, day, hour):
    found = extract_timespan(text, "it", ANCHOR)
    assert found is not None
    assert found.span.start_datetime == datetime(2026, month, day, hour)
    assert found.remainder == ""


@pytest.mark.parametrize("text,day,hour,rest", [
    ("riunione il 5 giugno alle 9 con Anna", 5, 9, "riunione con Anna"),
    ("la riunione del 5 giugno alle 9", 5, 9, "la riunione"),
    ("appuntamento il 15 giugno alle tre", 15, 3, "appuntamento"),
    ("dall'8 giugno alle 18", 8, 18, "dall"),
    # "delle 9" names the meeting, and the new time comes last
    ("sposta la riunione delle 9 del 5 giugno alle 10", 5, 10,
     "sposta la riunione delle 9"),
    ("2 biglietti per il 5 giugno alle 21", 5, 21, "2 biglietti per"),
])
def test_the_words_around_stay(text, day, hour, rest):
    found = extract_timespan(text, "it", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, day, hour)
    assert found.remainder == rest


@pytest.mark.parametrize("text,hour,minute", [
    ("alle 9 del 5 giugno alle 11", 9, 0),
    ("sposta la riunione delle 9:30 del 5 giugno alle 10", 9, 30),
    ("sposta la riunione delle 9 e mezza del 5 giugno alle 10", 9, 30),
    ("il treno delle ore 9 il 5 giugno alle 10", 9, 0),
    ("la riunione delle ore 9 è il 5 giugno alle 10", 9, 0),
])
def test_an_hour_before_the_date_keeps_it(text, hour, minute):
    found = extract_timespan(text, "it", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, 5, hour, minute)


@pytest.mark.parametrize("text,first,last", [
    ("dalle 9 del 5 giugno alle 11",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11, 1)),
    ("dalle ore 9 del 5 giugno alle 11",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11, 1)),
    ("dalle 9 di venerdì 5 giugno alle 11",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11, 1)),
    ("dalle 22 venerdì 5 giugno alle 6",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    ("dalle 22 del 5 giugno alle 6",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    ("dalle ore 22 di venerdì 5 giugno alle 6",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    ("dal 3 maggio al 5 giugno alle 18",
     datetime(2026, 5, 3), datetime(2026, 6, 5, 18, 1)),
    ("dalle 9 alle 11 del 5 giugno",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11, 1)),
])
def test_a_range_with_the_date_inside(text, first, last):
    found = extract_timespan(text, "it", ANCHOR)
    assert found is not None
    assert (found.span.start_datetime, found.span.end_datetime) == (first, last)


@pytest.mark.xfail(strict=True, reason="#2083")
@pytest.mark.parametrize("text,day", [
    ("il 5 giugno alle 20 famiglie danno i pacchi", 5),
    ("il 5 giugno alle 20 euro", 5),
    ("domani alle 20 famiglie danno i pacchi", 2),
])
def test_a_count_after_alle_is_no_hour(text, day):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, day), datetime(2026, 6, day + 1))


@pytest.mark.xfail(strict=True, reason="#2083")
@pytest.mark.parametrize("text", [
    "dal 3 maggio al 5 giugno alle 20 euro",
    "dal 3 maggio al 5 giugno alle 4 stagioni",
    "dal 3 maggio al 5 giugno alle 24 ore di Le Mans",
])
def test_a_count_after_a_range_of_days_is_no_hour(text):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 5, 3), datetime(2026, 6, 6))


@pytest.mark.parametrize("text,first,last", [
    # the range of hours is another event (#2148)
    ("visite dalle 10 alle 12 e concerto il 5 giugno alle 21", 5, 6),
    ("riunione dalle 9 alle 11 e cena il 5 giugno alle 20", 5, 6),
    ("aperti dalle 9 alle 18 e festa venerdì 5 giugno alle 21", 5, 6),
    ("visite dalle dieci alle dodici e concerto il 5 giugno alle ventuno", 5, 6),
    ("visite dall'una alle 3 e concerto il 5 giugno alle 21", 5, 6),
    # a move from an hour, and "dopo"
    ("sposta l'appuntamento dalle 9 al 5 giugno alle 10", 5, 6),
    ("sposta la sveglia dalle 7 di domani al 5 giugno alle 9", 2, 6),
    ("dopo il 5 giugno alle 9", 5, 6),
])
def test_an_hour_elsewhere_leaves_the_day_whole(text, first, last):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, first), datetime(2026, 6, last))


def test_a_length_after_the_hour():
    found = extract_timespan("il 5 giugno alle 9 per due ore", "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11))


@pytest.mark.parametrize("text,first,last", [
    # a month with no day keeps its whole span
    ("a giugno alle 9", datetime(2026, 6, 1), datetime(2026, 7, 1)),
    ("la seconda settimana di giugno alle 9",
     datetime(2026, 6, 8), datetime(2026, 6, 15)),
    # an ordinal, a count of people and a number above 24 are no hour
    ("il 5 giugno alle prime ore", datetime(2026, 6, 5), datetime(2026, 6, 6)),
    ("il 5 giugno alla 3a edizione", datetime(2026, 6, 5), datetime(2026, 6, 6)),
    ("il 5 giugno alle 3 ragazze", datetime(2026, 6, 5), datetime(2026, 6, 6)),
    ("il 5 giugno alle 40", datetime(2026, 6, 5), datetime(2026, 6, 6)),
])
def test_no_hour(text, first, last):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (first, last)


def test_one_more_date_costs_no_more_matcher_passes(monkeypatch):
    passes = []
    candidates = ConstructionMatcher._candidates
    monkeypatch.setattr(ConstructionMatcher, "_candidates", lambda self, tokens: (
        passes.append(len(tokens)), candidates(self, tokens))[1])

    def count(clauses):
        passes.clear()
        extract_timespan(", ".join(f"riunione il {day} giugno alle 9"
                                   for day in range(1, clauses + 1)), "it", ANCHOR)
        return len(passes)

    assert count(20) == count(5)
