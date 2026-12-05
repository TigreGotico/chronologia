"""The spoken form of a Norwegian Bokmål date, clock time and year.

The expected values are worked out by hand. Sources are in
chronologia/locale/nb/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["nb", "nb-NO", "nb-NO-x-oslo"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ['nb-SJ', 'no'])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), 'første mai to tusen og tjueseks'),
    (dict(day=2, month=5), 'andre mai'),
    (dict(day=21, month=5), 'tjueførste mai'),
    (dict(day=31, month=12, year=1999), 'trettiførste desember nitten hundre og nittini'),
    (dict(day=9, month=9, year=2023, weekday=5), 'lørdag niende september to tusen og tjuetre'),
    (dict(day=3), 'tredje'),
    (dict(month=3), 'mars'),
    (dict(month=10, year=2024), 'oktober to tusen og tjuefire'),
    (dict(weekday=6), 'søndag'),
])
def test_dates(fields, expected):
    assert spoken_date("nb", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, 'to tusen og tjueseks'),
    (2000, 'to tusen'),
    (1999, 'nitten hundre og nittini'),
    (1914, 'nitten hundre og fjorten'),
    (1900, 'nitten hundre'),
    (1901, 'nitten hundre og ett'),
    (1100, 'elleve hundre'),
    (1066, 'tusen og sekstiseks'),
    (1000, 'tusen'),
    (72, 'syttito'),
    (1, 'ett'),
])
def test_years(year, expected):
    assert spoken_year("nb-NO", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtte'),
    ((8, 5), 'åtte null fem'),
    ((14, 30), 'fjorten tretti'),
    ((14, 4), 'fjorten null fire'),
    ((1, 0), 'ett'),
    ((13, 5), 'tretten null fem'),
])
def test_digits(clock, expected):
    assert spoken_time("nb", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtte'),
    ((13, 0), 'ett'),
    ((8, 15), 'kvart over åtte'),
    ((8, 30), 'halv ni'),
    ((8, 45), 'kvart på ni'),
    ((12, 30), 'halv ett'),
    ((11, 45), 'kvart på tolv'),
    ((8, 5), 'fem over åtte'),
    ((8, 10), 'ti over åtte'),
    ((8, 20), 'ti på halv ni'),
    ((8, 25), 'fem på halv ni'),
    ((8, 35), 'fem over halv ni'),
    ((8, 40), 'ti over halv ni'),
    ((8, 50), 'ti på ni'),
    ((8, 55), 'fem på ni'),
    ((12, 5), 'fem over tolv'),
    ((12, 55), 'fem på ett'),
    ((11, 50), 'ti på tolv'),
    ((8, 7), 'åtte null sju'),
    ((8, 12), 'åtte tolv'),
    ((8, 44), 'åtte førtifire'),
])
def test_phrase(clock, expected):
    assert spoken_time("nb", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), 'halv fem på natten'),
    ((6, 0), 'seks på morgenen'),
    ((9, 15), 'kvart over ni på morgenen'),
    ((10, 0), 'ti på formiddagen'),
    ((12, 10), 'ti over tolv på ettermiddagen'),
    ((17, 45), 'kvart på seks på ettermiddagen'),
    ((17, 50), 'ti på seks på ettermiddagen'),
    ((12, 35), 'fem over halv ett på ettermiddagen'),
    ((18, 0), 'seks på kvelden'),
    ((0, 0), 'midnatt'),
])
def test_period(clock, expected):
    assert spoken_time("nb", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("nb", 14, 30, style="units"),
    lambda: spoken_time("nb", 14, 30, 5),
    lambda: spoken_time("nb", 14, 30, style="phrase"),
    lambda: spoken_year("nb", 2024, ordinal=True),
    lambda: spoken_date("nb", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("nb", **fields)


@pytest.mark.parametrize("clock,expected", [
    ((21, 0), 'tjueen'),
    ((21, 21), 'tjueen tjueen'),
])
def test_hour_21_is_tjueen(clock, expected):
    assert spoken_time("nb", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 21), 'åtte tjueen'),
    ((8, 41), 'åtte førtien'),
])
def test_minute_21_is_tjueen(clock, expected):
    assert spoken_time("nb", *clock) == expected
