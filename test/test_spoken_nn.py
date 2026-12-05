"""The spoken form of a Norwegian Nynorsk date, clock time and year.

The expected values are worked out by hand. Sources are in
chronologia/locale/nn/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["nn", "nn-NO", "nn-NO-x-bergen"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ['nn-SJ', 'no'])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), 'første mai to tusen og tjueseks'),
    (dict(day=2, month=5), 'andre mai'),
    (dict(day=21, month=5), 'tjueførste mai'),
    (dict(day=31, month=12, year=1999), 'trettiførste desember nitten hundre og nittini'),
    (dict(day=9, month=9, year=2023, weekday=5), 'laurdag niande september to tusen og tjuetre'),
    (dict(day=3), 'tredje'),
    (dict(month=3), 'mars'),
    (dict(month=10, year=2024), 'oktober to tusen og tjuefire'),
    (dict(weekday=1), 'tysdag'),
])
def test_dates(fields, expected):
    assert spoken_date("nn", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, 'to tusen og tjueseks'),
    (2000, 'to tusen'),
    (1999, 'nitten hundre og nittini'),
    (1914, 'nitten hundre og fjorten'),
    (1900, 'nitten hundre'),
    (1901, 'nitten hundre og eitt'),
    (1100, 'elleve hundre'),
    (1066, 'tusen og sekstiseks'),
    (1000, 'tusen'),
    (72, 'syttito'),
    (1, 'eitt'),
])
def test_years(year, expected):
    assert spoken_year("nn-NO", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtte'),
    ((8, 5), 'åtte null fem'),
    ((14, 30), 'fjorten tretti'),
    ((14, 4), 'fjorten null fire'),
    ((1, 0), 'eitt'),
    ((8, 1), 'åtte null eitt'),
])
def test_digits(clock, expected):
    assert spoken_time("nn", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtte'),
    ((13, 0), 'eitt'),
    ((8, 15), 'kvart over åtte'),
    ((8, 30), 'halv ni'),
    ((8, 45), 'kvart på ni'),
    ((12, 30), 'halv eitt'),
    ((11, 45), 'kvart på tolv'),
    ((8, 5), 'åtte null fem'),
    ((8, 12), 'åtte tolv'),
    ((8, 50), 'åtte femti'),
])
def test_phrase(clock, expected):
    assert spoken_time("nn", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), 'halv fem på natta'),
    ((6, 0), 'seks på morgonen'),
    ((9, 15), 'kvart over ni på morgonen'),
    ((10, 0), 'ti på formiddagen'),
    ((12, 10), 'tolv ti på ettermiddagen'),
    ((17, 45), 'kvart på seks på ettermiddagen'),
    ((18, 0), 'seks på kvelden'),
    ((0, 0), 'midnatt'),
])
def test_period(clock, expected):
    assert spoken_time("nn", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("nn", 14, 30, style="units"),
    lambda: spoken_time("nn", 14, 30, 5),
    lambda: spoken_time("nn", 14, 30, style="phrase"),
    lambda: spoken_year("nn", 2024, ordinal=True),
    lambda: spoken_date("nn", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("nn", **fields)


@pytest.mark.parametrize("clock,expected", [
    ((21, 0), 'tjueein'),
    ((21, 21), 'tjueein tjueein'),
    ((8, 21), 'åtte tjueein'),
    ((8, 41), 'åtte førtiein'),
])
def test_21_is_tjueein(clock, expected):
    assert spoken_time("nn", *clock) == expected
