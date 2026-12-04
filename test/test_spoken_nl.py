"""The spoken form of a Dutch date, clock time and year.

The gold rows are in test/data/spoken_nl_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/nl/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_nl_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    write = spoken_date if kind == "date" else spoken_time
    args = (fields.pop("hour"), fields.pop("minute")) if kind == "time" else ()
    assert write(tag, *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 9


@pytest.mark.parametrize("tag", ["nl", "nl-NL", "nl-BE", "nl-NL-x-limburg"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=25, month=12, year=2023, weekday=0),
     "maandag vijfentwintig december tweeduizend drieëntwintig"),
    (dict(day=9, month=11, year=1989),
     "negen november negentien negenentachtig"),
    (dict(day=1, month=5), "één mei"),
    (dict(day=22, month=2), "tweeëntwintig februari"),
    (dict(day=31), "eenendertig"),
    (dict(month=8), "augustus"),
    (dict(weekday=6), "zondag"),
    (dict(month=3, year=2024), "maart tweeduizend vierentwintig"),
    (dict(day=29, month=2), "negenentwintig februari"),
])
def test_dates(fields, expected):
    assert spoken_date("nl", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1914, "negentien veertien"), (1250, "twaalf vijftig"),
    (1694, "zestien vierennegentig"), (1940, "negentien veertig"),
    (1998, "negentien achtennegentig"), (1984, "negentien vierentachtig"),
    (1110, "elf tien"), (1999, "negentien negenennegentig"),
    (1910, "negentien tien"), (1909, "negentienhonderdnegen"),
    (1903, "negentienhonderddrie"), (1900, "negentienhonderd"),
    (1100, "elfhonderd"), (1901, "negentienhonderdeen"),
    (1050, "duizend vijftig"),
    (1099, "duizend negenennegentig"), (1000, "duizend"),
    (2000, "tweeduizend"), (2001, "tweeduizend één"),
    (2020, "tweeduizend twintig"), (2026, "tweeduizend zesentwintig"),
    (66, "zesenzestig"), (1, "één")])
def test_years(year, expected):
    assert spoken_year("nl", year) == expected


@pytest.mark.parametrize("clock,options,expected", [
    ((16, 50), {}, "zestien uur vijftig"),
    ((9, 0), {}, "negen uur"),
    ((0, 5), {}, "nul uur vijf"),
    ((1, 0), {}, "één uur"),
    ((14, 0), {}, "veertien uur"),
    ((21, 31), {}, "eenentwintig uur eenendertig"),
    ((14, 30), dict(clock="12h"), "twee uur dertig"),
    ((14, 30), dict(clock="12h", period=True), "twee uur dertig 's middags"),
    ((6, 0), dict(clock="12h", period=True), "zes uur 's ochtends"),
    ((3, 10), dict(clock="12h", period=True), "drie uur tien 's nachts"),
    ((21, 0), dict(clock="12h", period=True), "negen uur 's avonds"),
    ((0, 0), dict(clock="12h", period=True), "middernacht"),
    ((12, 0), dict(clock="12h", period=True), "twaalf uur 's middags"),
])
def test_digits(clock, options, expected):
    assert spoken_time("nl-NL", *clock, **options) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "acht uur"),
    ((8, 7), "zeven over acht"),
    ((8, 13), "dertien over acht"),
    ((8, 15), "kwart over acht"),
    ((8, 17), "dertien voor halfnegen"),
    ((8, 20), "tien voor halfnegen"),
    ((8, 30), "halfnegen"),
    ((8, 38), "acht over halfnegen"),
    ((8, 40), "tien over halfnegen"),
    ((8, 45), "kwart voor negen"),
    ((8, 49), "elf voor negen"),
    ((8, 52), "acht voor negen"),
    ((20, 52), "acht voor negen"),
    ((12, 30), "halfeen"),
    ((12, 45), "kwart voor één"),
    ((11, 50), "tien voor twaalf"),
    ((0, 20), "tien voor halfeen"),
])
def test_phrase(clock, expected):
    assert spoken_time("nl", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 45), "kwart voor drie 's middags"),
    ((0, 30), "halfeen 's nachts"),
    ((23, 45), "kwart voor twaalf 's avonds"),
    ((9, 0), "negen uur 's ochtends"),
    ((0, 0), "middernacht"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("nl", *clock, clock="12h", style="phrase",
                       period=True) == expected


def test_belgium_reads_as_the_netherlands():
    assert spoken_time("nl-BE", 8, 15, clock="12h", style="phrase") \
        == "kwart over acht"


@pytest.mark.parametrize("call", [
    lambda: spoken_time("nl", 14, 30, style="units"),
    lambda: spoken_time("nl", 14, 30, 5),
    lambda: spoken_time("nl", 14, 30, style="phrase"),
    lambda: spoken_year("nl", 2024, ordinal=True),
    lambda: spoken_date("nl", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("nl", **fields)


def test_standalone_date_comma():
    assert spoken_date("nl", day=28, month=3, year=2024, weekday=3,
                       standalone=True) \
        == "donderdag, achtentwintig maart tweeduizend vierentwintig"
