"""The spoken form of a French date, clock time and year.

The gold rows are in test/data/spoken_fr_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/fr/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_fr_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    write = {"date": spoken_date, "year": spoken_year}.get(kind, spoken_time)
    if kind == "time":
        args = (fields.pop("hour"), fields.pop("minute"))
    elif kind == "year":
        args = (fields.pop("year"),)
    else:
        args = ()
    assert write(tag, *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 48


@pytest.mark.parametrize("tag", ["fr", "fr-FR", "fr-BE", "fr-CH", "fr-CA",
                                 "fr-LU", "fr-FR-x-paris"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["fr-TN", "fr-DZ"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


def test_fr_lu_reads_as_fr_fr():
    assert spoken_year("fr-LU", 1970) == "mille neuf cent soixante-dix"
    assert spoken_date("fr-LU", day=1, month=5) == "premier mai"
    assert spoken_time("fr-LU", 14, 30, clock="12h", style="phrase") \
        == "deux heures et demie"


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "premier mai deux mille vingt-six"),
    (dict(day=2, month=5), "deux mai"),
    (dict(day=21, month=3, year=1980),
     "vingt et un mars mille neuf cent quatre-vingt"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "samedi neuf septembre deux mille vingt-trois"),
    (dict(day=1), "premier"),
    (dict(day=31), "trente et un"),
    (dict(month=8), "août"),
    (dict(month=2, year=2024), "février deux mille vingt-quatre"),
    (dict(weekday=0), "lundi"),
    (dict(day=29, month=2), "vingt-neuf février"),
])
def test_dates(fields, expected):
    assert spoken_date("fr", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "deux mille vingt-six"), (2000, "deux mille"),
    (1999, "mille neuf cent quatre-vingt-dix-neuf"),
    (1980, "mille neuf cent quatre-vingt"),
    (1900, "mille neuf cent"), (1200, "mille deux cent"),
    (200, "deux cent"), (80, "quatre-vingt"), (2080, "deux mille quatre-vingt"),
    (1801, "mille huit cent un"), (1066, "mille soixante-six"), (1, "un")])
def test_years(year, expected):
    assert spoken_year("fr-FR", year) == expected


def test_regions():
    assert spoken_year("fr-BE", 1999) == "mille neuf cent nonante-neuf"
    assert spoken_year("fr-CH", 1974) == "mille neuf cent septante-quatre"
    assert spoken_year("fr-CH", 1980) == "mille neuf cent huitante"
    assert spoken_year("fr-BE", 1980) == "mille neuf cent quatre-vingt"
    assert spoken_year("fr-CA", 1999) == "mille neuf cent quatre-vingt-dix-neuf"
    assert spoken_date("fr-CH", day=1, month=1, year=2071) \
        == "premier janvier deux mille septante et un"


@pytest.mark.parametrize("clock,options,expected", [
    ((14, 30), {}, "quatorze heures trente"),
    ((21, 0), {}, "vingt et une heures"),
    ((1, 0), {}, "une heure"),
    ((1, 1), {}, "une heure une"),
    ((13, 1), {}, "treize heures une"),
    ((7, 5), {}, "sept heures cinq"),
    ((21, 31), {}, "vingt et une heures trente et une"),
    ((12, 0), {}, "midi"),
    ((12, 5), {}, "midi cinq"),
    ((0, 0), {}, "minuit"),
    ((0, 4), {}, "minuit quatre"),
    ((14, 30), dict(clock="12h"), "deux heures trente"),
    ((14, 30), dict(clock="12h", period=True),
     "deux heures trente de l'après-midi"),
    ((9, 0), dict(clock="12h", period=True), "neuf heures du matin"),
    ((3, 10), dict(clock="12h", period=True), "trois heures dix du matin"),
    ((20, 0), dict(clock="12h", period=True), "huit heures du soir"),
    ((1, 0), dict(clock="12h", period=True), "une heure du matin"),
    ((12, 0), dict(clock="12h", period=True), "midi"),
    ((12, 30), dict(clock="12h", period=True), "midi trente"),
    ((0, 15), dict(clock="12h", period=True), "minuit quinze"),
])
def test_digits(clock, options, expected):
    assert spoken_time("fr-FR", *clock, **options) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "huit heures"),
    ((13, 0), "une heure"),
    ((8, 5), "huit heures cinq"),
    ((8, 15), "huit heures et quart"),
    ((8, 25), "huit heures vingt-cinq"),
    ((8, 30), "huit heures et demie"),
    ((8, 31), "huit heures trente et une"),
    ((8, 36), "huit heures trente-six"),
    ((8, 46), "huit heures quarante-six"),
    ((8, 35), "neuf heures moins vingt-cinq"),
    ((8, 40), "neuf heures moins vingt"),
    ((8, 45), "neuf heures moins le quart"),
    ((8, 50), "neuf heures moins dix"),
    ((8, 59), "huit heures cinquante-neuf"),
    ((8, 55), "neuf heures moins cinq"),
    ((8, 7), "huit heures sept"),
    ((8, 1), "huit heures une"),
    ((12, 0), "midi"),
    ((0, 0), "minuit"),
    ((12, 15), "midi et quart"),
    ((12, 30), "midi et demi"),
    ((0, 30), "minuit et demi"),
    ((0, 15), "minuit et quart"),
    ((11, 45), "midi moins le quart"),
    ((23, 50), "minuit moins dix"),
    ((0, 20), "minuit vingt"),
    ((12, 31), "midi trente et une"),
    ((12, 7), "midi sept"),
    ((13, 30), "une heure et demie"),
    ((12, 45), "une heure moins le quart"),
    ((0, 59), "minuit cinquante-neuf"),
])
def test_phrase(clock, expected):
    assert spoken_time("fr", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 45), "trois heures moins le quart de l'après-midi"),
    ((8, 30), "huit heures et demie du matin"),
    ((20, 0), "huit heures du soir"),
    ((12, 30), "midi et demi"),
    ((0, 0), "minuit"),
    ((23, 15), "onze heures et quart du soir"),
    ((23, 50), "minuit moins dix"),
    ((11, 45), "midi moins le quart"),
    ((0, 35), "une heure moins vingt-cinq du matin"),
    ((12, 35), "une heure moins vingt-cinq de l'après-midi"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("fr", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("fr", 14, 30, style="units"),
    lambda: spoken_time("fr", 14, 30, 5),
    lambda: spoken_time("fr", 14, 30, style="phrase"),
    lambda: spoken_year("fr", 2024, ordinal=True),
    lambda: spoken_date("fr", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("fr", **fields)


def test_standalone_date_has_no_comma():
    assert spoken_date("fr", day=7, month=3, year=2024, weekday=3,
                       standalone=True) \
        == "jeudi sept mars deux mille vingt-quatre"
