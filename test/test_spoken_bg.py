"""The spoken form of a Bulgarian date, clock time and year.

The expected values are written by hand from the sources that
chronologia/locale/bg/spoken.json quotes: 'Часът е осем и четвърт', 'Седем и
тринайсет', 'Осем без пет', 'Седем без двайсет', 'Първи януари'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS_24 = [
    "нула", "един", "два", "три", "четири", "пет", "шест", "седем", "осем",
    "девет", "десет", "единайсет", "дванайсет", "тринайсет", "четиринайсет",
    "петнайсет", "шестнайсет", "седемнайсет", "осемнайсет", "деветнайсет",
    "двайсет", "двайсет и един", "двайсет и два", "двайсет и три"]


@pytest.mark.parametrize("tag", ["bg", "bg-BG"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (1000, "хилядна"),
    (1984, "хиляда деветстотин осемдесет и четвърта"),
    (1993, "хиляда деветстотин деветдесет и трета"),
    (2000, "двехилядна"),
    (2005, "две хиляди и пета"),
    (2026, "две хиляди двайсет и шеста"),
])
def test_year(year, expected):
    assert spoken_year("bg", year) == expected


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "първи януари"),
    (2, 2, "втори февруари"),
    (3, 3, "трети март"),
    (21, 4, "двайсет и първи април"),
    (31, 5, "трийсет и първи май"),
    (1, 6, "първи юни"),
    (2, 7, "втори юли"),
    (3, 8, "трети август"),
    (21, 9, "двайсет и първи септември"),
    (31, 10, "трийсет и първи октомври"),
    (1, 11, "първи ноември"),
    (2, 12, "втори декември"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("bg", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "май"),
    (dict(weekday=6), "неделя"),
    (dict(day=4, month=12, year=2026, weekday=4),
     "петък четвърти декември две хиляди двайсет и шеста година"),
])
def test_date(fields, expected):
    assert spoken_date("bg", **fields) == expected


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS_24[hour]
    assert [spoken_time("bg", hour, m) for m in (0, 15, 30, 45)] == [
        word + " часа", word + " и петнайсет", word + " и трийсет",
        word + " и четиресет и пет"]


@pytest.mark.parametrize("hour,minute,expected", [
    (7, 13, "седем и тринайсет"),
    (8, 1, "осем и една"),
    (1, 0, "един часа"),
    (0, 0, "нула часа"),
    (14, 22, "четиринайсет и двайсет и две"),
])
def test_odd_minutes(hour, minute, expected):
    assert spoken_time("bg", hour, minute) == expected


@pytest.mark.parametrize("hour,quarter,half,to", [
    (1, "един и четвърт", "един и половина", "два без петнайсет"),
    (2, "два и четвърт", "два и половина", "три без петнайсет"),
    (3, "три и четвърт", "три и половина", "четири без петнайсет"),
    (4, "четири и четвърт", "четири и половина", "пет без петнайсет"),
    (5, "пет и четвърт", "пет и половина", "шест без петнайсет"),
    (6, "шест и четвърт", "шест и половина", "седем без петнайсет"),
    (7, "седем и четвърт", "седем и половина", "осем без петнайсет"),
    (8, "осем и четвърт", "осем и половина", "девет без петнайсет"),
    (9, "девет и четвърт", "девет и половина", "десет без петнайсет"),
    (10, "десет и четвърт", "десет и половина", "единайсет без петнайсет"),
    (11, "единайсет и четвърт", "единайсет и половина",
     "дванайсет без петнайсет"),
    (12, "дванайсет и четвърт", "дванайсет и половина",
     "един без петнайсет"),
])
def test_phrase_quarters(hour, quarter, half, to):
    assert [spoken_time("bg", hour, m, clock="12h", style="phrase")
            for m in (15, 30, 45)] == [quarter, half, to]


@pytest.mark.parametrize("hour,minute,expected", [
    (7, 55, "осем без пет"),
    (6, 40, "седем без двайсет"),
    (8, 23, "осем и двайсет и три"),
])
def test_phrase_minutes(hour, minute, expected):
    assert spoken_time("bg", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "полунощ"),
    (12, 0, "обед"),
    (2, 0, "два часа през нощта"),
    (7, 0, "седем часа сутринта"),
    (11, 0, "единайсет часа преди обед"),
    (14, 0, "два часа следобед"),
    (20, 0, "осем часа вечерта"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("bg", hour, minute, clock="12h",
                       period=True) == expected


def test_no_units_style():
    with pytest.raises(UnsupportedForm):
        spoken_time("bg", 8, 5, style="units")
