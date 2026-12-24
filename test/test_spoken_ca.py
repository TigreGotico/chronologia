"""The spoken form of a Catalan date, clock time and year.

The gold rows are in test/data/spoken_ca_text2spoken.tsv. The other expected
values are worked out by hand from the IEC table of clock notations. Sources
are in chronologia/locale/ca/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_ca_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["tag"], json.loads(r["fields"]), r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, tag, fields, expected):
    hour, minute = fields.pop("hour"), fields.pop("minute")
    assert spoken_time(tag, hour, minute, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 10


@pytest.mark.parametrize("tag", ["ca", "ca-ES", "ca-AD", "ca-ES-x-valencia"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["ca-IT", "ja"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "u de maig de dos mil vint-i-sis"),
    (dict(day=1, month=4, year=2026), "u d'abril de dos mil vint-i-sis"),
    (dict(day=8, month=8), "vuit d'agost"),
    (dict(day=21, month=10), "vint-i-u d'octubre"),
    (dict(day=31, month=12, year=1999),
     "trenta-u de desembre de mil nou-cents noranta-nou"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "dissabte nou de setembre de dos mil vint-i-tres"),
    (dict(day=1), "u"),
    (dict(day=11, month=6), "onze de juny"),
    (dict(day=2), "dos"),
    (dict(month=10), "octubre"),
    (dict(month=3, year=2024), "març de dos mil vint-i-quatre"),
    (dict(weekday=0), "dilluns"),
])
def test_dates(fields, expected):
    assert spoken_date("ca", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dos mil vint-i-sis"), (2000, "dos mil"),
    (1914, "mil nou-cents catorze"), (1900, "mil nou-cents"),
    (1100, "mil cent"), (1, "u"), (2001, "dos mil u"),
    (2021, "dos mil vint-i-u"), (1931, "mil nou-cents trenta-u"),
    (1991, "mil nou-cents noranta-u")])
def test_years(year, expected):
    assert spoken_year("ca-ES", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((20, 0), "vint hores"), ((1, 0), "una hora"), ((20, 5), "vint hores i cinc"),
    ((22, 45), "vint-i-dues hores i quaranta-cinc"), ((0, 0), "zero hores")])
def test_digits(clock, expected):
    assert spoken_time("ca", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((20, 0), "vint hores"), ((20, 5), "vint hores i cinc minuts"),
    ((20, 45), "vint hores i quaranta-cinc minuts"),
    ((1, 1), "una hora i un minut")])
def test_units(clock, expected):
    assert spoken_time("ca", *clock, style="units") == expected


@pytest.mark.parametrize("clock,expected", [
    ((20, 0), "vuit"), ((20, 5), "vuit i cinc"), ((20, 10), "vuit i deu"),
    ((20, 14), "vuit i catorze"), ((20, 15), "un quart de nou"),
    ((20, 20), "un quart de nou i cinc minuts"),
    ((20, 30), "dos quarts de nou"),
    ((20, 40), "dos quarts de nou i deu minuts"),
    ((20, 45), "tres quarts de nou"),
    ((20, 50), "tres quarts de nou i cinc minuts"),
    ((20, 55), "tres quarts de nou i deu minuts"),
    ((20, 16), "vuit hores i setze"), ((20, 59), "vuit hores i cinquanta-nou"),
    ((0, 15), "un quart d'una"), ((10, 15), "un quart d'onze"),
    ((11, 30), "dos quarts de dotze"), ((12, 0), "dotze"),
    ((13, 5), "una i cinc"), ((12, 45), "tres quarts d'una"),
    ((23, 45), "tres quarts de dotze"), ((1, 15), "un quart de dues"),
])
def test_phrase(clock, expected):
    assert spoken_time("ca", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((0, 14), "dotze i catorze de la nit"),
    ((0, 15), "un quart d'una de la matinada"),
    ((5, 14), "cinc i catorze de la matinada"),
    ((5, 15), "un quart de sis del matí"),
    ((11, 14), "onze i catorze del matí"),
    ((11, 15), "un quart de dotze del migdia"),
    ((14, 14), "dues i catorze del migdia"),
    ((14, 15), "un quart de tres de la tarda"),
    ((18, 14), "sis i catorze de la tarda"),
    ((18, 15), "un quart de set del vespre"),
    ((22, 14), "deu i catorze del vespre"),
    ((22, 15), "un quart d'onze de la nit"),
    ((11, 0), "onze del matí"), ((12, 0), "dotze del migdia"),
    ((0, 0), "dotze de la nit"), ((20, 30), "dos quarts de nou del vespre"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("ca", *clock, clock="12h", style="phrase",
                       period=True) == expected


#: IEC, Criteris lingüístics 5.1.2 (the page prints the words after the verb).
@pytest.mark.parametrize("clock,fields,expected", [
    # table 2, "són les vint hores i cinc minuts"
    ((20, 0), dict(style="units"), "les vint hores"),
    ((20, 5), dict(style="units"), "les vint hores i cinc minuts"),
    ((20, 45), dict(style="units"),
     "les vint hores i quaranta-cinc minuts"),
    # example 3c, "les zero hores i cinquanta-vuit minuts"
    ((0, 58), dict(style="units"), "les zero hores i cinquanta-vuit minuts"),
    # section 3, "les 5.14 h són les cinc i catorze de la matinada"
    ((5, 14), dict(clock="12h", style="phrase", period=True),
     "les cinc i catorze de la matinada"),
    # table 1
    ((11, 0), dict(clock="12h", style="phrase", period=True),
     "les onze del matí"),
    ((14, 0), dict(clock="12h", style="phrase", period=True),
     "les dues del migdia"),
    ((0, 0), dict(clock="12h", style="phrase", period=True),
     "les dotze de la nit"),
    # example 11, "Era la una del migdia"
    ((13, 0), dict(clock="12h", style="phrase", period=True),
     "la una del migdia"),
    ((13, 0), dict(clock="12h", style="phrase"), "la una"),
    # table 2: a quarter leads, "és un quart de nou del vespre"
    ((20, 15), dict(clock="12h", style="phrase", period=True),
     "un quart de nou del vespre"),
    ((20, 30), dict(clock="12h", style="phrase", period=True),
     "dos quarts de nou del vespre"),
    ((20, 40), dict(clock="12h", style="phrase"),
     "dos quarts de nou i deu minuts"),
    ((20, 45), dict(clock="12h", style="phrase", period=True),
     "tres quarts de nou del vespre"),
    ((12, 45), dict(clock="12h", style="phrase"), "tres quarts d'una"),
    # the digits style, by the rule of the same table
    ((20, 5), {}, "les vint hores i cinc"),
    ((21, 0), {}, "les vint-i-una hores"),
    ((1, 0), {}, "la una hora"),
    ((20, 16), dict(clock="12h", style="phrase"), "les vuit hores i setze"),
])
def test_standalone(clock, fields, expected):
    assert spoken_time("ca", *clock, standalone=True, **fields) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("ca", 14, 30, style="phrase"),
    lambda: spoken_year("ca", 2024, ordinal=True),
    lambda: spoken_date("ca", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("ca", **fields)
