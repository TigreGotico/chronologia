"""The spoken form of a Romanian date, clock time and year.

text2spoken has no ro.tsv, so there is no gold file. The expected values are
worked out by hand from the forms on dexonline.ro ('Trenul sosește la unu și un
sfert', 'Este ora zece fără cinci minute', 'ora șapte fix') and the elon.io
clock table. Sources are in chronologia/locale/ro/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["ro", "ro-RO", "ro-RO-x-test"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("ro-ZZ")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "întâi mai două mii douăzeci și șase"),
    (dict(day=5, month=6, year=2023), "cinci iunie două mii douăzeci și trei"),
    (dict(day=21, month=10), "douăzeci și unu octombrie"),
    (dict(day=2, month=1, year=2026, weekday=4), "vineri doi ianuarie două mii douăzeci și șase"),
    (dict(day=2), "doi"),
    (dict(day=1), "întâi"),
    (dict(month=3), "martie"),
    (dict(month=3, year=2024), "martie două mii douăzeci și patru"),
    (dict(weekday=2), "miercuri"),
])
def test_dates(fields, expected):
    assert spoken_date("ro", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august",
    "septembrie", "octombrie", "noiembrie", "decembrie"], 1)))
def test_months(month, expected):
    assert spoken_date("ro", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "luni", "marți", "miercuri", "joi", "vineri", "sâmbătă", "duminică"])))
def test_weekdays(weekday, expected):
    assert spoken_date("ro", weekday=weekday) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "două mii douăzeci și șase"),
    (2000, "două mii"),
    (1914, "o mie nouă sute paisprezece"),
    (1, "unu"),
])
def test_years(year, expected):
    assert spoken_year("ro", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "paisprezece fix"),
    ((1, 0), "unu fix"),
    ((0, 0), "zero fix"),
    ((14, 5), "paisprezece zero cinci"),
    ((14, 30), "paisprezece treizeci"),
    ((21, 1), "douăzeci și unu zero una"),
    ((23, 59), "douăzeci și trei cincizeci și nouă"),
])
def test_digits_24h(clock, expected):
    assert spoken_time("ro", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "două fix"),
    ((9, 30), "nouă treizeci"),
])
def test_digits_12h(clock, expected):
    assert spoken_time("ro", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((5, 0), "cinci fix"),
    ((13, 0), "unu fix"),
    ((14, 15), "două și un sfert"),
    ((14, 30), "două și jumătate"),
    ((14, 45), "trei fără un sfert"),
    ((11, 45), "douăsprezece fără un sfert"),
    ((10, 50), "unsprezece fără zece"),
    ((14, 55), "trei fără cinci"),
    ((17, 20), "cinci și douăzeci"),
    ((3, 25), "trei și douăzeci și cinci"),
    ((8, 1), "opt și una"),
    ((6, 31), "șapte fără douăzeci și nouă"),
    ((9, 59), "zece fără una"),
])
def test_phrase(clock, expected):
    assert spoken_time("ro", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), "patru și jumătate noaptea"),
    ((9, 0), "nouă dimineața"),
    ((17, 0), "cinci după-amiaza"),
    ((20, 15), "opt și un sfert seara"),
    ((23, 0), "unsprezece noaptea"),
    ((0, 0), "douăsprezece noaptea"),
    ((12, 0), "douăsprezece după-amiaza"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("ro", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("ro", 14, 30, style="units"),
    lambda: spoken_time("ro", 14, 30, style="phrase"),
    lambda: spoken_year("ro", 2024, ordinal=True),
    lambda: spoken_date("ro", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("ro", **fields)
