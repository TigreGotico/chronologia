"""The spoken form of a Czech date, clock time and year.

text2spoken has no cs.tsv, so there is no gold file. The expected values are
worked out by hand from the CZECH ONLINE page 'Telling the time' ('Je čtvrt na
osm', 'Je půl osmé', 'dvacet patnáct') and the elon.io page. Sources are in
chronologia/locale/cs/spoken.json.

numtag.spell has no case for Czech. The tests marked xfail give the forms that
need the genitive or the accusative; each fails with UnsupportedForm until
numtag spells that case.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

NEEDS_CASE = pytest.mark.xfail(
    strict=True, raises=UnsupportedForm,
    reason="numtag#618: numtag.spell has no case for cs (genitive "
           "ordinal, accusative of jedna)")


def test_writes_is_false_until_numtag_has_the_genitive():
    assert not writes("cs")


@pytest.mark.parametrize("year,expected", [
    (2026, "dva tisíce dvacet šest"),
    (1999, "tisíc devět set devadesát devět"),
    (2000, "dva tisíce"),
    (1914, "tisíc devět set čtrnáct"),
])
def test_year(year, expected):
    assert spoken_year("cs", year) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "květen"),
    (dict(month=9, year=2026), "září dva tisíce dvacet šest"),
    (dict(weekday=6), "neděle"),
    (dict(year=2026), "dva tisíce dvacet šest"),
])
def test_date_without_a_day(fields, expected):
    assert spoken_date("cs", **fields) == expected


@pytest.mark.parametrize("fields", [
    dict(day=1, month=5), dict(day=1, month=5, year=2026)])
def test_date_needs_the_genitive(fields):
    with pytest.raises(UnsupportedForm):
        spoken_date("cs", **fields)


@NEEDS_CASE
@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5), "prvního května"),
    (dict(day=25, month=12), "dvacátého pátého prosince"),
    (dict(day=5, month=5, year=2026, weekday=1),
     "úterý pátého května dva tisíce dvacet šest"),
])
def test_date_with_a_day(fields, expected):
    assert spoken_date("cs", **fields) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (20, 15, "dvacet patnáct"),
    (14, 30, "čtrnáct třicet"),
    (2, 30, "dvě třicet"),
    (5, 0, "pět"),
    (13, 0, "třináct"),
    (8, 5, "osm nula pět"),
    (0, 10, "nula deset"),
    (18, 42, "osmnáct čtyřicet dva"),
])
def test_digits(hour, minute, expected):
    assert spoken_time("cs", hour, minute) == expected


@pytest.mark.parametrize("hour,minute,period,expected", [
    (7, 15, False, "čtvrt na osm"),
    (7, 30, False, "půl osmé"),
    (7, 45, False, "tři čtvrtě na osm"),
    (8, 30, False, "půl deváté"),
    (9, 30, False, "půl desáté"),
    (1, 30, False, "půl druhé"),
    (2, 30, False, "půl třetí"),
    (2, 15, False, "čtvrt na tři"),
    (2, 45, False, "tři čtvrtě na tři"),
    (8, 15, False, "čtvrt na devět"),
    (5, 0, False, "pět"),
    (2, 0, False, "dvě"),
    (7, 15, True, "čtvrt na osm ráno"),
    (10, 30, True, "půl jedenácté dopoledne"),
    (15, 45, True, "tři čtvrtě na čtyři odpoledne"),
    (20, 30, True, "půl deváté večer"),
    (23, 30, True, "půl dvanácté v noci"),
    (5, 0, True, "pět ráno"),
    (8, 20, False, "osm dvacet"),
    (8, 5, False, "osm nula pět"),
])
def test_phrase(hour, minute, period, expected):
    assert spoken_time("cs", hour, minute, clock="12h", style="phrase",
                       period=period) == expected


@pytest.mark.parametrize("hour,minute,period,expected", [
    (0, 0, True, "půlnoc"),
    (12, 0, True, "poledne"),
])
def test_midnight_and_noon(hour, minute, period, expected):
    assert spoken_time("cs", hour, minute, clock="12h",
                       period=period) == expected


@NEEDS_CASE
@pytest.mark.parametrize("hour,minute,expected", [
    (12, 15, "čtvrt na jednu"),
    (12, 30, "půl jedné"),
    (12, 45, "tři čtvrtě na jednu"),
])
def test_next_hour_one(hour, minute, expected):
    assert spoken_time("cs", hour, minute, clock="12h", style="phrase") \
        == expected


def test_case_and_units_refused():
    for call in (lambda: spoken_year("cs", 2026, case="genitive"),
                 lambda: spoken_time("cs", 9, 5, case="accusative"),
                 lambda: spoken_time("cs", 9, 5, style="units")):
        with pytest.raises(UnsupportedForm):
            call()


def test_date_that_does_not_exist():
    with pytest.raises(ValueError):
        spoken_date("cs", day=31, month=4)
