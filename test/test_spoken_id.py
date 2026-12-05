"""The spoken form of an Indonesian date, clock time and year.

text2spoken has no id.tsv, so there is no gold file. The expected values are
worked out by hand from the KBBI examples ('pukul sembilan lewat sepuluh menit',
'pukul tujuh kurang lima menit') and the elon.io clock page. Sources are in
chronologia/locale/id/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["id", "id-ID", "id-ID-x-test"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("id-ZZ")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "satu Mei dua ribu dua puluh enam"),
    (dict(day=14, month=9, year=2026), "empat belas September dua ribu dua puluh enam"),
    (dict(day=17, month=8, year=1945), "tujuh belas Agustus seribu sembilan ratus empat puluh lima"),
    (dict(day=2, month=1, year=2026, weekday=4), "Jumat dua Januari dua ribu dua puluh enam"),
    (dict(day=3), "tiga"),
    (dict(month=3), "Maret"),
    (dict(weekday=0), "Senin"),
])
def test_dates(fields, expected):
    assert spoken_date("id", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
    "September", "Oktober", "November", "Desember"], 1)))
def test_months(month, expected):
    assert spoken_date("id", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"])))
def test_weekdays(weekday, expected):
    assert spoken_date("id", weekday=weekday) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dua ribu dua puluh enam"),
    (2000, "dua ribu"),
    (1914, "seribu sembilan ratus empat belas"),
    (1, "satu"),
])
def test_years(year, expected):
    assert spoken_year("id", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "pukul empat belas"),
    ((7, 20), "pukul tujuh lewat dua puluh"),
    ((0, 0), "pukul nol"),
    ((14, 5), "pukul empat belas lewat lima"),
    ((23, 59), "pukul dua puluh tiga lewat lima puluh sembilan"),
])
def test_digits_24h(clock, expected):
    assert spoken_time("id", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "pukul dua"),
])
def test_digits_12h(clock, expected):
    assert spoken_time("id", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((9, 0), "pukul sembilan"),
    ((9, 15), "pukul sembilan lewat seperempat"),
    ((9, 45), "pukul sepuluh kurang seperempat"),
    ((7, 30), "pukul setengah delapan"),
    ((22, 30), "pukul setengah sebelas"),
    ((7, 20), "pukul tujuh lewat dua puluh menit"),
    ((9, 10), "pukul sembilan lewat sepuluh menit"),
    ((6, 55), "pukul tujuh kurang lima menit"),
    ((7, 55), "pukul delapan kurang lima menit"),
    ((12, 0), "pukul dua belas"),
    ((8, 1), "pukul delapan lewat satu menit"),
    ((6, 31), "pukul tujuh kurang dua puluh sembilan menit"),
])
def test_phrase(clock, expected):
    assert spoken_time("id", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((13, 30), "pukul setengah dua siang"),
    ((9, 0), "pukul sembilan pagi"),
    ((19, 0), "pukul tujuh malam"),
    ((16, 0), "pukul empat sore"),
    ((14, 0), "pukul dua siang"),
    ((0, 0), "tengah malam"),
    ((12, 0), "tengah hari"),
    ((9, 15), "pukul sembilan lewat seperempat pagi"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("id", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("id", 14, 30, style="units"),
    lambda: spoken_time("id", 14, 30, style="phrase"),
    lambda: spoken_year("id", 2024, ordinal=True),
    lambda: spoken_date("id", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("id", **fields)
