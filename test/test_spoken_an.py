"""The spoken form of an Aragonese date, clock time and year.

text2spoken has no an.tsv, so there is no gold file. The expected values are
worked out by hand. Sources are in chronologia/locale/an/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["an", "an-ES", "an-ES-x-benasque"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("an-FR")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "uno de mayo de dos mil vintiséis"),
    (dict(day=1, month=4), "uno d'abril"),
    (dict(day=21, month=12, year=800), "vintiuno d'aviento de uitcientos"),
    (dict(day=5, month=5, year=11), "cinco de mayo d'once"),
    (dict(day=30, month=1, year=2021), "trenta de chinero de dos mil vintiuno"),
    (dict(day=2, month=1, year=2026, weekday=4),
     "viernes dos de chinero de dos mil vintiséis"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "sabado nueu de setiembre de dos mil vintitrés"),
    (dict(day=8, month=10), "ueito d'octubre"),
    (dict(day=2), "dos"),
    (dict(month=2), "febrero"),
    (dict(month=3, year=2024), "marzo de dos mil vinticuatro"),
    (dict(weekday=0), "luns"),
    (dict(weekday=6), "dominche"),
])
def test_dates(fields, expected):
    assert spoken_date("an", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "chinero", "febrero", "marzo", "abril", "mayo", "chunyo", "chuliol",
    "agosto", "setiembre", "octubre", "noviembre", "aviento"], 1)))
def test_months(month, expected):
    assert spoken_date("an", month=month) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dos mil vintiséis"), (2000, "dos mil"),
    (1914, "mil noucientos catorce"), (1100, "mil cient"), (1, "uno")])
def test_years(year, expected):
    assert spoken_year("an-ES", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "catorce"), ((1, 0), "una"), ((0, 0), "zero"),
    ((14, 5), "catorce zero cinco"), ((14, 30), "catorce trenta"),
    ((23, 59), "vintitrés cincuanta y nueu")])
def test_digits_24h(clock, expected):
    assert spoken_time("an", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "dos oradas"), ((13, 0), "una orada"), ((0, 0), "doce oradas"),
    ((14, 5), "dos zero cinco"), ((9, 30), "nueu trenta")])
def test_digits_12h(clock, expected):
    assert spoken_time("an", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((3, 0), "tres oradas"), ((15, 0), "tres oradas"), ((1, 0), "una orada"),
    ((10, 15), "o cuarto d'as diez"), ((13, 15), "o cuarto d'a una"),
    ((6, 15), "o cuarto d'as seis"),
    ((8, 30), "meya ta as nueu"), ((12, 30), "meya ta a una"),
    ((4, 45), "o cuarto ta as cinco"),
    ((8, 45), "o cuarto ta as nueu"),
    ((4, 10), "diez d'as cuatro"), ((5, 40), "vinte ta as seis"),
    ((8, 5), "ueito zero cinco"), ((8, 25), "ueito vinticinco"),
    ((8, 50), "ueito cincuanta"), ((11, 59), "once cincuanta y nueu"),
])
def test_phrase(clock, expected):
    assert spoken_time("an", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 30), "meya ta as tres d'a tarde"),
    ((9, 0), "nueu oradas d'o maitín"),
    ((3, 15), "o cuarto d'as tres d'a maitinada"),
    ((22, 0), "diez oradas d'a nueit"),
    ((21, 40), "vinte ta as diez d'a nueit"),
    ((12, 0), "doce oradas d'a tarde"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("an", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("an", 14, 30, style="units"),
    lambda: spoken_time("an", 14, 30, style="phrase"),
    lambda: spoken_year("an", 2024, ordinal=True),
    lambda: spoken_date("an", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("an", **fields)


@pytest.mark.parametrize("clock,fields,expected", [
    ((1, 0), {}, "la una"),
    ((14, 30), {}, "las catorce trenta"),
    ((0, 0), {}, "las zero"),
    ((2, 0), dict(clock="12h", period=True), "las dos oradas d'a maitinada"),
    ((13, 0), dict(clock="12h", style="phrase", period=True),
     "la una orada d'a tarde"),
    ((13, 20), dict(clock="12h", style="phrase"), "la una vinte"),
    # the minutes lead these, and the phrase holds its own article
    ((13, 10), dict(clock="12h", style="phrase", period=True),
     "diez d'a una d'a tarde"),
    ((13, 15), dict(clock="12h", style="phrase"), "o cuarto d'a una"),
    ((8, 30), dict(clock="12h", style="phrase"), "meya ta as nueu"),
    ((12, 45), dict(clock="12h", style="phrase"), "o cuarto ta a una"),
])
def test_standalone_time(clock, fields, expected):
    assert spoken_time("an", *clock, standalone=True, **fields) == expected
