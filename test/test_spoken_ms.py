"""The spoken form of a Malay date, clock time and year.

text2spoken has no ms.tsv, so there is no gold file. The expected values are
worked out by hand from the clock forms on the elon.io Malay page ('pukul lapan
setengah', 'pukul tiga suku', 'pukul empat kurang suku', 'pukul lapan kurang
sepuluh minit'). Sources are in chronologia/locale/ms/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["ms", "ms-MY", "ms-MY-x-test"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("ms-ZZ")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "satu Mei dua ribu dua puluh enam"),
    (dict(day=31, month=8, year=1957), "tiga puluh satu Ogos seribu sembilan ratus lima puluh tujuh"),
    (dict(day=2, month=1, year=2026, weekday=4), "Jumaat dua Januari dua ribu dua puluh enam"),
    (dict(day=3), "tiga"),
    (dict(month=3), "Mac"),
    (dict(weekday=6), "Ahad"),
])
def test_dates(fields, expected):
    assert spoken_date("ms", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "Januari", "Februari", "Mac", "April", "Mei", "Jun", "Julai", "Ogos",
    "September", "Oktober", "November", "Disember"], 1)))
def test_months(month, expected):
    assert spoken_date("ms", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad"])))
def test_weekdays(weekday, expected):
    assert spoken_date("ms", weekday=weekday) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dua ribu dua puluh enam"),
    (2000, "dua ribu"),
    (1914, "seribu sembilan ratus empat belas"),
    (1, "satu"),
])
def test_years(year, expected):
    assert spoken_year("ms", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "pukul empat belas"),
    ((14, 5), "pukul empat belas lewat lima"),
    ((0, 0), "pukul sifar"),
    ((8, 45), "pukul lapan lewat empat puluh lima"),
])
def test_digits_24h(clock, expected):
    assert spoken_time("ms", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "pukul dua"),
])
def test_digits_12h(clock, expected):
    assert spoken_time("ms", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 30), "pukul lapan setengah"),
    ((7, 20), "pukul tujuh lewat dua puluh minit"),
    ((7, 50), "pukul lapan kurang sepuluh minit"),
    ((3, 15), "pukul tiga suku"),
    ((3, 45), "pukul empat kurang suku"),
    ((4, 30), "pukul empat setengah"),
    ((11, 15), "pukul sebelas suku"),
    ((6, 50), "pukul tujuh kurang sepuluh minit"),
    ((12, 0), "pukul dua belas"),
])
def test_phrase(clock, expected):
    assert spoken_time("ms", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((23, 15), "pukul sebelas suku malam"),
    ((10, 15), "pukul sepuluh suku pagi"),
    ((16, 45), "pukul lima kurang suku petang"),
    ((14, 30), "pukul dua setengah petang"),
    ((9, 0), "pukul sembilan pagi"),
    ((20, 0), "pukul lapan malam"),
    ((17, 0), "pukul lima petang"),
    ((0, 0), "tengah malam"),
    ((12, 0), "tengah hari"),
    ((13, 0), "pukul satu tengah hari"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("ms", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("ms", 14, 30, style="units"),
    lambda: spoken_time("ms", 14, 30, style="phrase"),
    lambda: spoken_year("ms", 2024, ordinal=True),
    lambda: spoken_date("ms", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("ms", **fields)
