"""The spoken form of a German date, clock time and year.

The gold rows are in test/data/spoken_de_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/de/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_de_text2spoken.tsv")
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
    assert len(ROWS) == 20


@pytest.mark.parametrize("tag", ["de", "de-DE", "de-AT", "de-CH", "de-LI",
                                 "de-LU", "de-AT-x-vienna"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["de-BE", "de-IT"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("tag,parent,thirty", [
    ("de-LI", "de-CH", "dreissig"), ("de-LU", "de-DE", "dreißig")])
def test_regional_tag_reads_as_parent(tag, parent, thirty):
    assert spoken_date(tag, day=5, month=3, year=1999, weekday=4) \
        == spoken_date(parent, day=5, month=3, year=1999, weekday=4) \
        == "Freitag fünfte März neunzehnhundertneunundneunzig"
    assert spoken_time(tag, 14, 30) == spoken_time(parent, 14, 30) \
        == f"vierzehn Uhr {thirty}"
    assert spoken_time(tag, 14, 45, clock="12h", style="phrase") \
        == "Viertel vor drei"


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "erste Mai zweitausendsechsundzwanzig"),
    (dict(day=1, month=5, year=2026, case="dative"),
     "ersten Mai zweitausendsechsundzwanzig"),
    (dict(day=1, month=5, declension="strong"), "erster Mai"),
    (dict(day=12, month=3, declension="strong"), "zwölfter März"),
    (dict(day=12, month=3, case="dative", declension="strong"),
     "zwölftem März"),
    (dict(day=12, month=3, case="accusative", declension="strong"),
     "zwölften März"),
    (dict(day=12, month=3, declension="weak"), "zwölfte März"),
    (dict(day=17, month=10, case="nominative"), "siebzehnte Oktober"),
    (dict(day=17, month=10, case="genitive"), "siebzehnten Oktober"),
    (dict(day=3, month=10, case="accusative"), "dritten Oktober"),
    (dict(day=12, month=3, year=2024, weekday=1, case="accusative"),
     "Dienstag zwölften März zweitausendvierundzwanzig"),
    (dict(day=20, month=6), "zwanzigste Juni"),
    (dict(day=21, month=6, case="dative"), "einundzwanzigsten Juni"),
    (dict(day=30, month=11, case="dative"), "dreißigsten November"),
    (dict(day=31, month=12, case="dative"), "einunddreißigsten Dezember"),
    (dict(day=7), "siebte"),
    (dict(day=8, case="dative"), "achten"),
    (dict(month=3), "März"),
    (dict(weekday=6), "Sonntag"),
    (dict(month=8, year=1914), "August neunzehnhundertvierzehn"),
])
def test_dates(fields, expected):
    assert spoken_date("de", **fields) == expected


def test_austria_has_jaenner():
    assert spoken_date("de-AT", day=1, month=1, case="dative") \
        == "ersten Jänner"
    assert spoken_date("de-AT", month=2) == "Februar"
    assert spoken_date("de-DE", month=1) == "Januar"
    assert spoken_date("de-CH", month=1) == "Januar"


@pytest.mark.parametrize("year,expected", [
    (1914, "neunzehnhundertvierzehn"), (1100, "elfhundert"),
    (1250, "zwölfhundertfünfzig"), (1900, "neunzehnhundert"),
    (1901, "neunzehnhunderteins"), (1999, "neunzehnhundertneunundneunzig"),
    (1099, "tausendneunundneunzig"), (2000, "zweitausend"),
    (2001, "zweitausendeins"), (2026, "zweitausendsechsundzwanzig"),
    (866, "achthundertsechsundsechzig"), (66, "sechsundsechzig"),
    (1, "eins")])
def test_years(year, expected):
    assert spoken_year("de", year) == expected


# The year form has no "ein" before "hundert" or "tausend".
@pytest.mark.parametrize("tag", ["de", "de-AT", "de-CH"])
@pytest.mark.parametrize("year,expected", [
    (100, "hundert"), (101, "hunderteins"), (150, "hundertfünfzig"),
    (199, "hundertneunundneunzig"), (1000, "tausend"),
    (1001, "tausendeins"), (1050, "tausendfünfzig"),
    (1099, "tausendneunundneunzig"), (1100, "elfhundert"),
    (1984, "neunzehnhundertvierundachtzig"), (2000, "zweitausend"),
    (2026, "zweitausendsechsundzwanzig")])
def test_year_form(tag, year, expected):
    assert spoken_year(tag, year) == expected


def test_year_form_in_date():
    assert spoken_date("de", day=4, month=3, year=1050) \
        == "vierte März tausendfünfzig"


def test_year_form_is_a_numtag_form():
    from numtag import capabilities
    from chronologia.spoken import _rules_for
    locale = os.path.join(os.path.dirname(__file__), "..", "chronologia",
                          "locale")
    for lang in os.listdir(locale):
        rules = _rules_for(lang)
        if rules and "year_form" in rules:
            for tag in rules["tags"]:
                assert rules["year_form"] in capabilities(tag)["forms"], tag


@pytest.mark.parametrize("clock,options,expected", [
    ((14, 30), {}, "vierzehn Uhr dreißig"),
    ((9, 0), {}, "neun Uhr"),
    ((0, 0), {}, "null Uhr"),
    ((0, 27), {}, "null Uhr siebenundzwanzig"),
    ((1, 0), {}, "ein Uhr"),
    ((1, 1), {}, "ein Uhr eins"),
    ((22, 1), {}, "zweiundzwanzig Uhr eins"),
    ((21, 5), {}, "einundzwanzig Uhr fünf"),
    ((11, 7), {}, "elf Uhr sieben"),
    ((14, 30), dict(clock="12h"), "zwei Uhr dreißig"),
    ((14, 30), dict(clock="12h", period=True), "zwei Uhr dreißig nachmittags"),
    ((2, 0), dict(clock="12h", period=True), "zwei Uhr nachts"),
    ((6, 0), dict(clock="12h", period=True), "sechs Uhr morgens"),
    ((11, 0), dict(clock="12h", period=True), "elf Uhr vormittags"),
    ((12, 0), dict(clock="12h", period=True), "zwölf Uhr mittags"),
    ((13, 0), dict(clock="12h", period=True), "ein Uhr nachmittags"),
    ((20, 0), dict(clock="12h", period=True), "acht Uhr abends"),
    ((0, 0), dict(clock="12h", period=True), "Mitternacht"),
    ((0, 5), dict(clock="12h", period=True), "zwölf Uhr fünf nachts"),
])
def test_digits(clock, options, expected):
    assert spoken_time("de-DE", *clock, **options) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "acht Uhr"),
    ((13, 0), "ein Uhr"),
    ((8, 1), "acht Uhr eins"),
    ((8, 4), "acht Uhr vier"),
    ((8, 5), "fünf nach acht"),
    ((8, 10), "zehn nach acht"),
    ((8, 15), "Viertel nach acht"),
    ((8, 20), "zehn vor halb neun"),
    ((8, 19), "acht Uhr neunzehn"),
    ((8, 25), "fünf vor halb neun"),
    ((8, 29), "acht Uhr neunundzwanzig"),
    ((8, 30), "halb neun"),
    ((8, 31), "acht Uhr einunddreißig"),
    ((8, 36), "acht Uhr sechsunddreißig"),
    ((8, 35), "fünf nach halb neun"),
    ((8, 40), "zwanzig vor neun"),
    ((8, 45), "Viertel vor neun"),
    ((8, 50), "zehn vor neun"),
    ((8, 55), "fünf vor neun"),
    ((8, 59), "acht Uhr neunundfünfzig"),
    ((13, 1), "ein Uhr eins"),
    ((12, 0), "zwölf Uhr"),
    ((12, 30), "halb eins"),
    ((0, 30), "halb eins"),
    ((12, 15), "Viertel nach zwölf"),
    ((11, 45), "Viertel vor zwölf"),
    ((11, 50), "zehn vor zwölf"),
    ((13, 15), "Viertel nach eins"),
    ((0, 45), "Viertel vor eins"),
    ((15, 25), "fünf vor halb vier"),
    ((6, 50), "zehn vor sieben"),
])
def test_phrase(clock, expected):
    assert spoken_time("de", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((19, 30), "halb acht abends"),
    ((14, 45), "Viertel vor drei nachmittags"),
    ((8, 0), "acht Uhr morgens"),
    ((0, 0), "Mitternacht"),
    ((12, 30), "halb eins mittags"),
    ((15, 40), "zwanzig vor vier nachmittags"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("de", *clock, clock="12h", style="phrase",
                       period=True) == expected


def test_regions_read_the_same_times():
    for tag in ("de-DE", "de-AT", "de-CH"):
        assert spoken_time(tag, 8, 45, clock="12h", style="phrase") \
            == "Viertel vor neun"
        assert spoken_time(tag, 16, 0) == "sechzehn Uhr"


@pytest.mark.parametrize("call", [
    lambda: spoken_time("de", 14, 30, style="units"),
    lambda: spoken_time("de", 14, 30, 5),
    lambda: spoken_time("de", 14, 30, style="phrase"),
    lambda: spoken_time("de", 14, 30, case="dative"),
    lambda: spoken_year("de", 2024, ordinal=True),
    lambda: spoken_year("de", 2024, case="dative"),
    lambda: spoken_date("de", day=1, month=5, case="locative"),
    lambda: spoken_date("de", day=1, month=5, declension="mixed"),
    lambda: spoken_date("fr", day=1, month=5, declension="strong"),
    lambda: spoken_date("fr", day=1, month=5, case="dative"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("de", **fields)


def test_standalone_date():
    assert spoken_date("de-DE", day=4, month=3, year=2026, weekday=2,
                       standalone=True) \
        == "Mittwoch, vierter März zweitausendsechsundzwanzig"
    assert spoken_date("de-AT", day=4, month=3, standalone=True) \
        == "vierter März"


def test_standalone_explicit_form_wins():
    assert spoken_date("de", day=4, month=3, weekday=2, standalone=True,
                       declension="weak") == "Mittwoch, vierte März"
    assert spoken_date("de", day=4, month=3, standalone=True,
                       case="dative") == "vierten März"


def test_default_date_is_weak():
    assert spoken_date("de-DE", day=4, month=3, year=2026, weekday=2) \
        == "Mittwoch vierte März zweitausendsechsundzwanzig"
