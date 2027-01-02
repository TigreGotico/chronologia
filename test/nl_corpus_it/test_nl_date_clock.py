"""An Italian date with its day and then a whole hour: "il 5 giugno alle 9".

"alle" holds the article "le", and a number after a month and an article is a
day of the month in other sentences.  The values are worked out by hand: the
anchor is Monday 1 June 2026, so 5 June is the Friday of that week.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans
from chronologia.extract.matcher import ConstructionMatcher

ANCHOR = datetime(2026, 6, 1)


@pytest.mark.parametrize("text,month,day,hour", [
    ("il cinque giugno alle nove", 6, 5, 9),
    ("il 5 giugno alle 9", 6, 5, 9),
    ("il 5 di giugno alle 9", 6, 5, 9),
    ("il 5 giugno alle nove di mattina", 6, 5, 9),
    ("il 5 giugno alle 9 del mattino", 6, 5, 9),
    ("venerdì, 5 giugno alle 9", 6, 5, 9),
    ("il 5 giugno alle 9 di sera", 6, 5, 21),
    ("il cinque giugno alle ventuno", 6, 5, 21),
    ("il primo giugno alle due di notte", 6, 1, 2),
    ("venerdì cinque giugno alle nove di mattina", 6, 5, 9),
    ("venerdì 5 giugno, alle 9", 6, 5, 9),
    ("l'otto settembre alle sei di sera", 9, 8, 18),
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
    ("prenota per 4 il 5 giugno alle 20", 5, 20, "prenota per 4"),
    ("partita di 90 minuti il 5 giugno alle 21", 5, 21,
     "partita di 90 minuti"),
    ("due ore prima del 5 giugno alle 9", 5, 7, ""),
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
    ("dalle ore 22 del 5 giugno alle 6",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    ("dalle ore 22 di venerdì 5 giugno alle 6",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    ("dal 3 maggio al 5 giugno alle 18",
     datetime(2026, 5, 3), datetime(2026, 6, 6)),
    ("dal 3 maggio al 5 giugno alle 20 euro",
     datetime(2026, 5, 3), datetime(2026, 6, 6)),
    ("dal 5 giugno alle 9 al 7 giugno alle 18",
     datetime(2026, 6, 5), datetime(2026, 6, 8)),
    ("dalle 9 alle 11 del 5 giugno",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11, 1)),
])
def test_a_range_with_the_date_inside(text, first, last):
    found = extract_timespan(text, "it", ANCHOR)
    assert found is not None
    assert (found.span.start_datetime, found.span.end_datetime) == (first, last)


XF_2083 = pytest.mark.xfail(strict=True, reason="#2083")


@pytest.mark.parametrize("text,day", [
    pytest.param("il 5 giugno alle 20 famiglie danno i pacchi", 5, marks=XF_2083),
    ("il 5 giugno alle 20 euro", 5),
    pytest.param("domani alle 20 famiglie danno i pacchi", 2, marks=XF_2083),
])
def test_a_count_after_alle_is_no_hour(text, day):
    found = extract_timespan(text, "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, day), datetime(2026, 6, day + 1))


def _spans(found):
    return [(s.span.start_datetime, s.span.end_datetime) for s in found if s]


def _whole(day):
    return datetime(2026, 6, day), datetime(2026, 6, day + 1)


@pytest.mark.parametrize("anchor", [datetime(2026, 6, 1, 13, 4),
                                    datetime(2026, 6, 2, 15, 30)])
@pytest.mark.parametrize("text,day", [
    # a day or a length after "da" or "tra"
    ("da ieri il server è giù, il 5 giugno alle 9 riparte", 5),
    ("sono a Roma da ieri, il 5 giugno alle 9 riparto", 5),
    ("in ferie da domani e il 9 giugno alle 9 rientro", 9),
    ("in ferie dal 1 giugno, il 9 giugno alle 9 rientro", 9),
    ("ricordami tra due ore e il 5 giugno alle 9", 5),
    ("ricordami fra dieci minuti e il 5 giugno alle 9", 5),
    ("ricordami tra tre giorni e il 9 giugno alle 9", 9),
    # a day, a part of the day, a holiday
    ("domani mattina dentista e il 5 giugno alle 21 concerto", 5),
    ("domani mattina dentista, il 5 giugno alle 21 concerto", 5),
    ("il 5 giugno alle 9 dentista, domani parrucchiere", 5),
    ("il 5 giugno alle 9 dentista e stasera cinema", 5),
    ("a Natale siamo a casa, il 9 giugno alle 9 si parte", 9),
])
def test_two_appointments_stay_two(text, day, anchor):
    spans = _spans(extract_timespans(text, "it", anchor))
    assert len(spans) == 2
    assert _whole(day) in spans


@pytest.mark.parametrize("anchor", [datetime(2026, 6, 1, 13, 4),
                                    datetime(2026, 6, 2, 15, 30)])
@pytest.mark.parametrize("text,day", [
    # a range or a move between two days of one month
    ("sposta la riunione dal 3 al 5 giugno alle 10", 5),
    ("concerto rinviato dal 2 al 9 giugno alle 21", 9),
    ("la partita è spostata dal 7 al 8 giugno alle 21", 8),
    ("sposta la riunione dal 12 al 15 giugno alle 10", 15),
    # the range of hours is another event (#2148)
    ("visite dalle 10 alle 12 e concerto il 5 giugno alle 21", 5),
    ("riunione dalle 9 alle 11 e cena il 5 giugno alle 20", 5),
    ("aperti dalle 9 alle 18 e festa venerdì 5 giugno alle 21", 5),
    ("visite dall'una alle 3 e concerto il 5 giugno alle 21", 5),
    # a move from an hour, a day that comes back, and "dopo"
    ("sposta l'appuntamento dalle 9 al 5 giugno alle 10", 5),
    ("dopo il 5 giugno alle 9", 5),
    ("il 3/6 lavoro, il 5 giugno alle 9 dentista", 5),
])
def test_a_second_time_leaves_the_day_whole(text, day, anchor):
    found = extract_timespan(text, "it", anchor)
    assert _spans([found]) == [_whole(day)]
    assert _spans(extract_timespans(text, "it", anchor)) == [_whole(day)]


@pytest.mark.parametrize("anchor,monday", [
    (datetime(2026, 6, 1, 13, 4), 1), (datetime(2026, 6, 2, 15, 30), 8)])
def test_the_first_of_two_days_is_read(anchor, monday):
    found = extract_timespan("ogni lunedì e il 5 giugno alle 11", "it", anchor)
    assert _spans([found]) == [_whole(monday)]


@pytest.mark.parametrize("text", [
    "il 5 giugno alle 9", "ricordami il 5 giugno alle 9",
    "prenota per 4 il 5 giugno alle 9", "il 5 giugno alle 9 del mattino"])
def test_both_functions_read_the_hour(text):
    span = datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 9, 1)
    assert _spans([extract_timespan(text, "it", ANCHOR)]) == [span]
    assert _spans(extract_timespans(text, "it", ANCHOR)) == [span]


@pytest.mark.parametrize("text", ["entro il 5 giugno alle 12",
                                  "fino al 5 giugno alle 12"])
def test_a_deadline_ends_on_its_hour(text):
    found = extract_timespan(text, "it", ANCHOR)
    assert found.span.end_datetime == datetime(2026, 6, 5, 12, 1)


def test_a_day_that_the_month_does_not_have():
    assert extract_timespan("il 31 giugno alle 9", "it", ANCHOR) is None


def test_a_length_after_the_hour():
    found = extract_timespan("il 5 giugno alle 9 per due ore", "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 11))


def test_an_hour_with_a_month_is_its_first_one():
    found = extract_timespan("a giugno alle 9", "it", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == (
        datetime(2026, 6, 1, 9), datetime(2026, 6, 1, 9, 1))


@pytest.mark.parametrize("text,first,last", [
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


@pytest.mark.xfail(strict=True, reason="#2184")
def test_a_clock_of_the_next_sentence_is_no_second_reading():
    found = extract_timespans("il 5 giugno. Alle 9 parto", "it", ANCHOR)
    assert [(m.span.start_datetime, m.span.end_datetime) for m in found] == [
        (datetime(2026, 6, 5, 9), datetime(2026, 6, 5, 9, 1))]
