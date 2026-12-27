"""Polish "o godzinie" before a clock says "at", as the bare "o" does.

Real sentences: Tatoeba (CC BY 2.0 FR), number in the comment.  Each expected
time is computed by hand from the anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text,start,left", [
    ("jutro o godzinie ósmej wieczorem", datetime(2017, 6, 28, 20), ""),
    ("jutro o godzinie 9", datetime(2017, 6, 28, 9), ""),
    ("o godzinie 9 jutro", datetime(2017, 6, 28, 9), ""),
    ("o godzinie 15", datetime(2017, 6, 27, 15), ""),
    ("w piątek o godzinie 9 rano", datetime(2017, 6, 30, 9), ""),
    ("jutro o godzinie dwudziestej", datetime(2017, 6, 28, 20), ""),
    ("15 maja o godzinie 10", datetime(2018, 5, 15, 10), ""),
    ("o godzinie 12 w południe", datetime(2017, 6, 28, 12), ""),
    ("o 12 w południe", datetime(2017, 6, 28, 12), ""),
    ("Pociąg odjeżdża o godzinie dwunastej w południe.",
     datetime(2017, 6, 28, 12), "Pociąg odjeżdża"),
    ("Spotkajmy się jutro o godzinie 12 w południe.",
     datetime(2017, 6, 28, 12), "Spotkajmy się"),
    ("jutro o 12 w południe", datetime(2017, 6, 28, 12), ""),
    ("o godzinie 12 w południe w piątek", datetime(2017, 6, 30, 12), ""),
    ("w piątek o dwunastej w południe", datetime(2017, 6, 30, 12), ""),
    ("Zadzwoń w piątek w południe.", datetime(2017, 6, 30, 12), "Zadzwoń"),
    ("w południe", datetime(2017, 6, 28, 12), ""),
    ("Uroczystość odbędzie się o godzinie 9 dnia 15 maja.",
     datetime(2018, 5, 15, 9), "Uroczystość odbędzie się"),
    ("o 9 dnia 15 maja", datetime(2018, 5, 15, 9), ""),
    ("dnia 15 maja o godzinie 10", datetime(2018, 5, 15, 10), ""),
    ("jutro o pierwszej w południe", datetime(2017, 6, 28, 13), ""),
    ("o godzinie 11 w południe", datetime(2017, 6, 28, 11), ""),
    ("o wpół do pierwszej w południe", datetime(2017, 6, 28, 12, 30), ""),
    ("jutro o godzinie trzeciej po południu", datetime(2017, 6, 28, 15), ""),
    ("jutro po południu o godzinie 4", datetime(2017, 6, 28, 16), ""),
    ("Przesuńmy spotkanie na trzecią po południu.",
     datetime(2017, 6, 27, 15), "Przesuńmy spotkanie na"),
    ("dnia 15.05.2018 o godzinie 10", datetime(2018, 5, 15, 10), ""),
    ("dnia piętnastego maja o godzinie 10", datetime(2018, 5, 15, 10), ""),
    ("o godzinie 10 dnia pierwszego czerwca", datetime(2018, 6, 1, 10), ""),
    # "dnia" with no date behind it is a noun
    ("Przypomnij każdego dnia o dziewiątej rano", datetime(2017, 6, 28, 9),
     "Przypomnij każdego dnia"),
    pytest.param("o godzinie 10 następnego dnia", datetime(2017, 6, 28, 10),
                 "", marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError, reason=(
                         "https://github.com/TigreGotico/chronologia/issues/2206"))),
    pytest.param("jutro w południe o godzinie 12", datetime(2017, 6, 28, 12), "",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
                     "https://github.com/TigreGotico/chronologia/issues/2195"))),
    # 11135195
    ("Czy ty kończysz zwykle pracę o godzinie 17:30?",
     datetime(2017, 6, 27, 17, 30), "Czy ty kończysz zwykle pracę"),
    # 11135212
    ("Czy zawsze chodzimy spać o godzinie 23:00?",
     datetime(2017, 6, 27, 23), "Czy zawsze chodzimy spać"),
    # 663855
    ("Jestem umówiony z mamą na dworcu o godzinie 16.",
     datetime(2017, 6, 27, 16), "Jestem umówiony z mamą na dworcu"),
])
def test_o_godzinie_opens_a_clock(text, start, left):
    found = extract_timespan(text, "pl", ANCHOR)
    assert found.span.start_datetime == start
    assert found.span.end_datetime == start + timedelta(minutes=1)
    assert found.remainder == left


@pytest.mark.parametrize("text,start,end", [
    # it runs at the anchor
    ("od 12 w południe do 3 po południu", datetime(2017, 6, 27, 12),
     datetime(2017, 6, 27, 15, 1)),
    ("w piątek od 12 w południe do 5 po południu", datetime(2017, 6, 30, 12),
     datetime(2017, 6, 30, 17, 1)),
    ("między 12 w południe a 3 po południu", datetime(2017, 6, 27, 12),
     datetime(2017, 6, 27, 15, 1)),
    ("Sklep jest otwarty od 9 rano do 3 po południu.",
     datetime(2017, 6, 28, 9), datetime(2017, 6, 28, 15, 1)),
    ("jutro od 9 rano do 12 w południe", datetime(2017, 6, 28, 9),
     datetime(2017, 6, 28, 12, 1)),
])
def test_a_range_with_noon_or_the_afternoon(text, start, end):
    found = extract_timespan(text, "pl", ANCHOR).span
    assert (found.start_datetime, found.end_datetime) == (start, end)


@pytest.mark.parametrize("text,left", [
    ("Spotkamy się o godzinie 10 w przyszłym tygodniu.",
     "Spotkamy się o godzinie 10"),
    pytest.param("Spotkamy się o godzinie 10 w przyszłym tygodniu w biurze",
                 "Spotkamy się o godzinie 10 w biurze",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
                     "https://github.com/TigreGotico/chronologia/issues/2206"))),
])
def test_a_clock_beside_next_week_is_left_over(text, left):
    found = extract_timespan(text, "pl", ANCHOR)
    assert found.span.start_datetime == datetime(2017, 7, 3)
    assert found.span.end_datetime == datetime(2017, 7, 10)
    assert found.remainder == left


@pytest.mark.parametrize("text", [
    "rozmawialiśmy o godzinie snu", "o godzinie policyjnej",
    # Tatoeba 1348458
    "Wypożyczymy samochód na godzinę."])
def test_the_hour_noun_alone_is_no_clock(text):
    assert extract_timespan(text, "pl", ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2212")
@pytest.mark.parametrize("text,start,end", [
    ("od południa do 3 po południu", datetime(2017, 6, 27, 12), datetime(2017, 6, 27, 15, 1)),
    ("od dwunastej do trzeciej po południu",
     datetime(2017, 6, 27, 12), datetime(2017, 6, 27, 15, 1)),
    ("między pierwszą a trzecią po południu",
     datetime(2017, 6, 27, 13), datetime(2017, 6, 27, 15, 1)),
])
def test_a_range_in_the_afternoon_with_words(text, start, end):
    found = extract_timespan(text, "pl", ANCHOR).span
    assert (found.start_datetime, found.end_datetime) == (start, end)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2212")
@pytest.mark.parametrize("text,start", [
    ("po piątej po południu w piątek", datetime(2017, 6, 30, 17)),
    ("o 18 po południu", datetime(2017, 6, 27, 18)),
])
def test_a_clock_in_the_afternoon_that_reads_nothing(text, start):
    found = extract_timespan(text, "pl", ANCHOR)
    assert found is not None and found.span.start_datetime == start


def test_the_south_is_no_noon():
    found = extract_timespan("wiatr z południa jutro", "pl", ANCHOR)
    assert found.span.start_datetime == datetime(2017, 6, 28)
    assert found.remainder == "wiatr z południa"
