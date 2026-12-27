"""The spoken form of an Italian date, clock time and year.

The gold rows are in test/data/spoken_it_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/it/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_it_text2spoken.tsv")
with open(_GOLD, encoding="utf-8") as fh:
    ROWS = [(r["id"], r["kind"], json.loads(r["fields"]), r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, fields, expected):
    write = spoken_date if kind == "date" else spoken_time
    args = (fields.pop("hour"), fields.pop("minute")) if kind == "time" else ()
    assert write("it-IT", *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 16


@pytest.mark.parametrize("tag", ["it", "it-IT", "it-CH", "it-SM", "it-VA",
                                 "it-IT-x-roma"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["it-SM", "it-VA"])
def test_regional_tag_reads_as_it_it(tag):
    assert spoken_date(tag, day=21, month=6, year=2024, weekday=4) \
        == "venerdì ventuno giugno duemilaventiquattro"
    assert spoken_time(tag, 14, 45, clock="12h", style="phrase") \
        == "tre meno un quarto"


@pytest.mark.parametrize("fields,expected", [
    (dict(day=12, month=3, year=2024, weekday=1),
     "martedì dodici marzo duemilaventiquattro"),
    (dict(day=21, month=6), "ventuno giugno"),
    (dict(day=2, month=11), "due novembre"),
    (dict(day=1), "primo"),
    (dict(day=31), "trentuno"),
    (dict(month=8), "agosto"),
    (dict(weekday=6), "domenica"),
    (dict(month=3, year=2024), "marzo duemilaventiquattro"),
    (dict(day=1, month=10), "primo ottobre"),
    (dict(day=29, month=2), "ventinove febbraio"),
])
def test_dates(fields, expected):
    assert spoken_date("it", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2020, "duemilaventi"), (2003, "duemilatré"), (2021, "duemilaventuno"),
    (1989, "millenovecentottantanove"), (1, "uno"), (1000, "mille")])
def test_years(year, expected):
    assert spoken_year("it", year) == expected


@pytest.mark.parametrize("clock,options,expected", [
    ((21, 0), {}, "ventuno"),
    ((0, 0), {}, "zero"),
    ((0, 30), {}, "zero e trenta"),
    ((9, 5), {}, "nove e cinque"),
    ((1, 0), {}, "una"),
    ((21, 31), {}, "ventuno e trentuno"),
    ((14, 30), dict(clock="12h"), "due e trenta"),
    ((14, 30), dict(clock="12h", period=True), "due e trenta del pomeriggio"),
    ((6, 0), dict(clock="12h", period=True), "sei di mattina"),
    ((3, 10), dict(clock="12h", period=True), "tre e dieci di notte"),
    ((21, 0), dict(clock="12h", period=True), "nove di sera"),
    ((12, 30), dict(clock="12h", period=True), "dodici e trenta del pomeriggio"),
    ((14, 30), dict(style="phrase", clock="12h"), "due e mezza"),
    ((14, 15), dict(style="phrase", clock="12h"), "due e un quarto"),
    ((14, 45), dict(style="phrase", clock="12h"), "tre meno un quarto"),
    ((1, 30), dict(style="phrase", clock="12h"), "una e mezza"),
    ((14, 0), dict(style="phrase", clock="12h"), "due"),
    ((14, 20), dict(style="phrase", clock="12h"), "due e venti"),
    ((14, 50), dict(style="phrase", clock="12h"), "due e cinquanta"),
    ((12, 15), dict(style="phrase", clock="12h", period=True),
     "mezzogiorno e un quarto"),
    ((0, 30), dict(style="phrase", clock="12h", period=True),
     "mezzanotte e mezza"),
    ((23, 45), dict(style="phrase", clock="12h", period=True),
     "mezzanotte meno un quarto"),
    ((17, 45), dict(style="phrase", clock="12h", period=True),
     "sei meno un quarto di sera"),
    ((12, 0), dict(style="phrase", clock="12h", period=True), "mezzogiorno"),
])
def test_times(clock, options, expected):
    assert spoken_time("it-IT", *clock, **options) == expected


@pytest.mark.parametrize("fields", [
    dict(day=1, month=5, year=2024), dict(day=1), dict(day=2, month=5)])
def test_day_one_after_an_elided_article_is_not_the_writer_business(fields):
    assert "uno" not in spoken_date("it", **fields).split()


@pytest.mark.parametrize("call", [
    lambda: spoken_time("it", 14, 30, style="units"),
    lambda: spoken_time("it", 14, 30, 5),
    lambda: spoken_time("it", 14, 30, style="phrase"),
    lambda: spoken_year("it", 2024, ordinal=True),
    lambda: spoken_date("it", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("it", **fields)


def test_standalone_date_comma():
    assert spoken_date("it", day=28, month=3, year=2024, weekday=3,
                       standalone=True) \
        == "giovedì, ventotto marzo duemilaventiquattro"
    assert spoken_date("it", weekday=3, standalone=True) == "giovedì"


PHRASE = dict(clock="12h", style="phrase")


# Berlitz, "How to tell time in Italian": "Sono le 2 di notte", "Sono le nove
# e zero cinque", "È l'una e diciotto minuti", "È mezzogiorno", "È mezzanotte".
@pytest.mark.parametrize("clock,fields,expected", [
    ((1, 0), {}, "l'una"),
    ((1, 30), {}, "l'una e trenta"),
    ((0, 0), {}, "le zero"),
    ((12, 45), {}, "le dodici e quarantacinque"),
    ((13, 0), {}, "le tredici"),
    ((21, 0), {}, "le ventuno"),
    ((2, 0), dict(clock="12h", period=True), "le due di notte"),
    ((13, 18), PHRASE, "l'una e diciotto"),
    ((13, 0), dict(PHRASE, period=True), "l'una del pomeriggio"),
    ((12, 45), dict(PHRASE, period=True), "l'una meno un quarto del pomeriggio"),
    ((14, 30), dict(PHRASE, period=True), "le due e mezza del pomeriggio"),
    ((11, 0), dict(PHRASE, period=True), "le undici di mattina"),
    ((0, 0), dict(PHRASE, period=True), "mezzanotte"),
    ((12, 0), dict(clock="12h", period=True), "mezzogiorno"),
    ((0, 30), PHRASE, "mezzanotte e mezza"),
    ((12, 20), PHRASE, "mezzogiorno e venti"),
])
def test_standalone_time(clock, fields, expected):
    assert spoken_time("it", *clock, standalone=True, **fields) == expected


# A phrase that names the next hour takes the period of that hour at :00.
@pytest.mark.parametrize("tag,clock,expected", [
    ("it", (5, 45), "sei meno un quarto di mattina"),
    ("it-CH", (17, 45), "sei meno un quarto di sera"),
    ("it", (11, 45), "mezzogiorno meno un quarto"),
    ("it", (12, 45), "una meno un quarto del pomeriggio"),
    ("it", (5, 30), "cinque e mezza di notte"),
])
def test_phrase_period_of_named_hour(tag, clock, expected):
    assert spoken_time(tag, *clock, clock="12h", style="phrase",
                       period=True) == expected
