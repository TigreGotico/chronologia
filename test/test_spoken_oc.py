"""The spoken form of an Occitan date, clock time and year.

text2spoken has no oc.tsv, so there is no gold file. The expected values are
worked out by hand. The clock rows follow the system that the Occitan
Wikipedia article 'Lengadocian' gives (17h20 'cinc oras e vint', 10h50 'onze
oras manca dètz'). Sources are in chronologia/locale/oc/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["oc", "oc-FR", "oc-FR-x-gascon"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("oc-IT")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "un de mai de dos mila vint e sièis"),
    (dict(day=1, month=4), "un d'abril"),
    (dict(day=5, month=6, year=2023), "cinc de junh de dos mila vint e tres"),
    (dict(day=30, month=1, year=2021),
     "trenta de genièr de dos mila vint e un"),
    (dict(day=21, month=10), "vint e un d'octòbre"),
    (dict(day=2, month=1, year=2026, weekday=4),
     "divendres dos de genièr de dos mila vint e sièis"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "dissabte nòu de setembre de dos mila vint e tres"),
    (dict(day=2), "dos"),
    (dict(month=3), "març"),
    (dict(month=3, year=2024), "març de dos mila vint e quatre"),
    (dict(weekday=2), "dimècres"),
])
def test_dates(fields, expected):
    assert spoken_date("oc", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "genièr", "febrièr", "març", "abril", "mai", "junh", "julhet", "agost",
    "setembre", "octòbre", "novembre", "decembre"], 1)))
def test_months(month, expected):
    assert spoken_date("oc", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "diluns", "dimars", "dimècres", "dijòus", "divendres", "dissabte",
    "dimenge"])))
def test_weekdays(weekday, expected):
    assert spoken_date("oc", weekday=weekday) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dos mila vint e sièis"), (2000, "dos mila"),
    (1914, "mila nòu cents catòrze"), (1100, "mila cent"), (1, "un")])
def test_years(year, expected):
    assert spoken_year("oc-FR", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "catòrze oras"), ((1, 0), "una ora"), ((0, 0), "mièjanuèch"),
    ((12, 0), "miègjorn"), ((14, 5), "catòrze oras zèro cinc"),
    ((14, 30), "catòrze oras trenta"),
    ((23, 59), "vint e tres oras cinquanta nòu")])
def test_digits_24h(clock, expected):
    assert spoken_time("oc", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "doas oras"), ((9, 30), "nòu oras trenta")])
def test_digits_12h(clock, expected):
    assert spoken_time("oc", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((5, 0), "cinc oras"), ((1, 0), "una ora"), ((13, 0), "una ora"),
    ((12, 0), "miègjorn"), ((0, 0), "mièjanuèch"),
    ((5, 15), "cinc oras e un quart"), ((13, 15), "una ora e un quart"),
    ((5, 30), "cinc oras e mièja"), ((0, 30), "mièjanuèch e mièg"),
    ((12, 30), "miègjorn e mièg"),
    ((5, 45), "sièis oras manca un quart"),
    ((1, 45), "doas oras manca un quart"),
    ((11, 45), "miègjorn manca un quart"),
    ((10, 50), "onze oras manca dètz"), ((17, 20), "cinc oras e vint"),
    ((8, 1), "uèch oras e un"), ((12, 10), "miègjorn e dètz"),
    ((6, 31), "sèt oras manca vint e nòu"),
    ((9, 59), "dètz oras manca un"),
])
def test_phrase(clock, expected):
    assert spoken_time("oc", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), "quatre oras e mièja del matin"),
    ((17, 0), "cinc oras de l'après-miègjorn"),
    ((20, 15), "uèch oras e un quart del ser"),
    ((23, 0), "onze oras de la nuèch"),
    ((10, 50), "onze oras manca dètz del matin"),
    ((12, 0), "miègjorn"), ((0, 30), "mièjanuèch e mièg"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("oc", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("oc", 14, 30, style="units"),
    lambda: spoken_time("oc", 14, 30, style="phrase"),
    lambda: spoken_year("oc", 2024, ordinal=True),
    lambda: spoken_date("oc", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("oc", **fields)
