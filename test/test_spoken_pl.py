"""The spoken form of a Polish date, clock time and year.

text2spoken has no pl.tsv, so there is no gold file. The expected values are
worked out by hand from the forms on the elon.io page 'Telling exact time' and
en.wikipedia 'Date and time notation in Poland'. Sources are in
chronologia/locale/pl/spoken.json.

The test marked xfail gives the forms 'wpół do', 'po' that the data does not
write; each reads as the digits style.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

NEEDS_CASE = pytest.mark.xfail(
    strict=True, reason="the phrase data has no 'wpół do' (genitive) or 'po' "
                        "(locative) entries; numtag 1.4.1a1 spells both")


@pytest.mark.parametrize("tag", ["pl", "pl-PL"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (2026, "dwa tysiące dwudziesty szósty"),
    (1999, "tysiąc dziewięćset dziewięćdziesiąty dziewiąty"),
    (2000, "dwutysięczny"),
    (1914, "tysiąc dziewięćset czternasty"),
])
def test_year(year, expected):
    assert spoken_year("pl", year) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "maj"),
    (dict(weekday=6), "niedziela"),
])
def test_date_without_a_day_or_a_year(fields, expected):
    assert spoken_date("pl", **fields) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5), "pierwszego maja"),
    (dict(day=15, month=1), "piętnastego stycznia"),
    (dict(day=1, month=5, year=2026),
     "pierwszego maja dwa tysiące dwudziestego szóstego roku"),
    (dict(day=1, month=1, year=1905),
     "pierwszego stycznia tysiąc dziewięćset piątego roku"),
])
def test_date_with_a_day(fields, expected):
    assert spoken_date("pl", **fields) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (14, 30, "czternasta trzydzieści"),
    (13, 16, "trzynasta szesnaście"),
    (13, 0, "trzynasta"),
    (1, 15, "pierwsza piętnaście"),
    (9, 5, "dziewiąta pięć"),
    (0, 0, "zerowa"),
    (0, 45, "zerowa czterdzieści pięć"),
    (23, 59, "dwudziesta trzecia pięćdziesiąt dziewięć"),
])
def test_digits(hour, minute, expected):
    assert spoken_time("pl", hour, minute) == expected


@pytest.mark.parametrize("hour,minute,period,expected", [
    (8, 45, False, "za kwadrans dziewiąta"),
    (7, 45, False, "za kwadrans ósma"),
    (11, 55, False, "za pięć dwunasta"),
    (12, 45, False, "za kwadrans pierwsza"),
    (8, 45, True, "za kwadrans dziewiąta rano"),
    (23, 55, True, "za pięć dwunasta wieczorem"),
    (12, 0, False, "dwunasta"),
    (0, 0, True, "dwunasta w nocy"),
    (14, 0, True, "druga po południu"),
    (8, 15, False, "ósma piętnaście"),
    (8, 30, False, "ósma trzydzieści"),
    (8, 50, False, "ósma pięćdziesiąt"),
])
def test_phrase(hour, minute, period, expected):
    assert spoken_time("pl", hour, minute, clock="12h", style="phrase",
                       period=period) == expected


@NEEDS_CASE
@pytest.mark.parametrize("hour,minute,expected", [
    (7, 30, "wpół do ósmej"),
    (8, 15, "kwadrans po ósmej"),
    (2, 10, "dziesięć po drugiej"),
    (3, 15, "kwadrans po trzeciej"),
])
def test_phrase_with_a_case(hour, minute, expected):
    assert spoken_time("pl", hour, minute, clock="12h", style="phrase") \
        == expected


def test_case_and_units_refused():
    for call in (lambda: spoken_year("pl", 2026, ordinal=True),
                 lambda: spoken_time("pl", 9, 5, case="genitive"),
                 lambda: spoken_time("pl", 9, 5, style="units")):
        with pytest.raises(UnsupportedForm):
            call()


def test_date_that_does_not_exist():
    with pytest.raises(ValueError):
        spoken_date("pl", day=31, month=4)
