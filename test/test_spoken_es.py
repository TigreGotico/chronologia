"""The spoken form of a Spanish date, clock time and year.

The gold rows are in test/data/spoken_es_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/es/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_es_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]

PHRASE = dict(clock="12h", style="phrase")


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    write = spoken_date if kind == "date" else spoken_time
    args = (fields.pop("hour"), fields.pop("minute")) if kind == "time" else ()
    assert write(tag, *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 23


@pytest.mark.parametrize("tag", ["es", "es-ES", "es-CO", "es-MX", "es-AR",
                                 "es-US", "es-CO-x-bogota"])
def test_writes(tag):
    assert writes(tag)


def test_a_region_without_data_reads_es():
    assert writes("es-PH")
    assert spoken_date("es-PH", day=1, month=5) == "uno de mayo"


def test_es_us_reads_as_es_mx():
    assert spoken_date("es-US", day=1, month=5) == "primero de mayo"
    assert spoken_time("es-US", 14, 40, clock="12h", style="phrase") \
        == "veinte para las tres"
    assert spoken_time("es-US", 14, 45, clock="12h", style="phrase") \
        == "un cuarto para las tres"


@pytest.mark.parametrize("tag,fields,expected", [
    ("es", dict(day=3, month=5, year=2020), "tres de mayo de dos mil veinte"),
    ("es", dict(day=12, month=3, year=2024, weekday=1),
     "martes doce de marzo de dos mil veinticuatro"),
    ("es", dict(day=21, month=6), "veintiuno de junio"),
    ("es", dict(day=31, month=12), "treinta y uno de diciembre"),
    ("es", dict(day=1), "uno"),
    ("es", dict(month=5), "mayo"),
    ("es", dict(weekday=5), "sábado"),
    ("es", dict(month=3, year=2024), "marzo de dos mil veinticuatro"),
    ("es", dict(day=29, month=2), "veintinueve de febrero"),
    ("es-ES", dict(day=1, month=10), "uno de octubre"),
    ("es-CO", dict(day=1, month=10), "primero de octubre"),
    ("es-AR", dict(day=1), "primero"),
    ("es-MX", dict(day=2, month=10), "dos de octubre"),
])
def test_dates(tag, fields, expected):
    assert spoken_date(tag, **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1989, "mil novecientos ochenta y nueve"), (2020, "dos mil veinte"),
    (2003, "dos mil tres"), (1, "uno"), (2021, "dos mil veintiuno")])
def test_years(year, expected):
    assert spoken_year("es", year) == expected


@pytest.mark.parametrize("clock,options,expected", [
    ((14, 30), {}, "catorce treinta"),
    ((14, 5), {}, "catorce cero cinco"),
    ((14, 0), {}, "catorce horas"),
    ((21, 0), {}, "veintiuna horas"),
    ((0, 0), {}, "cero horas"),
    ((1, 0), {}, "una"),
    ((1, 30), {}, "una treinta"),
    ((21, 31), {}, "veintiuna treinta y uno"),
    ((14, 30), dict(clock="12h"), "dos treinta"),
    ((14, 0), dict(clock="12h"), "dos"),
    ((13, 20), dict(clock="12h"), "una veinte"),
    ((14, 30), dict(clock="12h", period=True), "dos treinta de la tarde"),
    ((6, 0), dict(clock="12h", period=True), "seis de la mañana"),
    ((23, 0), dict(clock="12h", period=True), "once de la noche"),
    ((0, 30), dict(clock="12h", period=True), "doce treinta de la madrugada"),
    ((0, 0), dict(clock="12h", period=True), "doce de la noche"),
    ((12, 0), dict(clock="12h", period=True), "doce del mediodía"),
])
def test_digits(clock, options, expected):
    assert spoken_time("es-ES", *clock, **options) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "dos en punto"),
    ((14, 10), "dos y diez"),
    ((14, 15), "dos y cuarto"),
    ((14, 25), "dos y veinticinco"),
    ((14, 30), "dos y media"),
    ((14, 35), "tres menos veinticinco"),
    ((14, 38), "dos y treinta y ocho"),
    ((14, 40), "tres menos veinte"),
    ((14, 45), "tres menos cuarto"),
    ((14, 50), "tres menos diez"),
    ((14, 55), "tres menos cinco"),
    ((14, 56), "dos y cincuenta y seis"),
    ((1, 30), "una y media"),
    ((13, 30), "una y media"),
    ((12, 45), "una menos cuarto"),
    ((11, 45), "doce menos cuarto"),
    ((12, 0), "doce en punto"),
    ((0, 0), "doce en punto"),
])
def test_phrase(clock, expected):
    assert spoken_time("es", *clock, **PHRASE) == expected


@pytest.mark.parametrize("clock,expected", [
    ((16, 30), "cuatro y media de la tarde"),
    ((14, 0), "dos de la tarde"),
    ((23, 45), "doce menos cuarto de la noche"),
    ((5, 45), "seis menos cuarto de la mañana"),
    ((0, 0), "doce de la noche"),
    ((0, 30), "doce y media de la madrugada"),
    ((12, 0), "doce del mediodía"),
    ((12, 30), "doce y media del mediodía"),
    ((19, 45), "ocho menos cuarto de la noche"),
    ((20, 0), "ocho de la noche"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("es", *clock, period=True, **PHRASE) == expected


# DPD 'hora' 2.1: "No es correcta la expresión doce de la tarde, usada en
# lugar de doce de la mañana, del día o del mediodía"; "a la una de la tarde".
# The period is the one of the hour that the phrase names.
ALL_ES = ["es", "es-ES", "es-MX", "es-AR", "es-CO", "es-US"]
SPAIN = ["es", "es-ES", "es-AR"]
PARA = ["es-MX", "es-CO", "es-US"]


@pytest.mark.parametrize("tag", ALL_ES)
@pytest.mark.parametrize("clock,expected", [
    ((12, 0), "doce del mediodía"),
    ((12, 15), "doce y cuarto del mediodía"),
    ((12, 30), "doce y media del mediodía"),
    ((12, 59), "doce y cincuenta y nueve del mediodía"),
    ((13, 0), "una de la tarde"),
])
def test_hour_twelve_is_mediodia(tag, clock, expected):
    assert spoken_time(tag, *clock, period=True, **PHRASE) == expected


@pytest.mark.parametrize("tag", SPAIN)
@pytest.mark.parametrize("clock,expected", [
    ((12, 45), "una menos cuarto de la tarde"),
    ((12, 35), "una menos veinticinco de la tarde"),
    ((23, 45), "doce menos cuarto de la noche"),
    ((0, 45), "una menos cuarto de la madrugada"),
    ((5, 45), "seis menos cuarto de la mañana"),
    ((19, 45), "ocho menos cuarto de la noche"),
    ((11, 45), "doce menos cuarto del mediodía"),
])
def test_period_of_the_named_hour(tag, clock, expected):
    assert spoken_time(tag, *clock, period=True, **PHRASE) == expected


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("es", **fields)


@pytest.mark.parametrize("tag,hour,minute,expected", [
    ("es", 7, 5, "las siete y cinco"),
    ("es", 13, 0, "la una en punto"),
    ("es", 0, 45, "la una menos cuarto"),
    ("es-CO", 7, 5, "las siete y cinco"),
    ("es-CO", 18, 40, "veinte para las siete"),
    ("es-MX", 0, 45, "un cuarto para la una"),
])
def test_standalone_phrase(tag, hour, minute, expected):
    assert spoken_time(tag, hour, minute, standalone=True,
                       **PHRASE) == expected


def test_standalone_digits_and_period():
    assert spoken_time("es", 13, 2, standalone=True) == "las trece cero dos"
    assert spoken_time("es", 21, 0, standalone=True) == "las veintiuna horas"
    assert spoken_time("es", 1, 0, standalone=True) == "la una"
    assert spoken_time("es", 12, 0, clock="12h", period=True,
                       standalone=True) == "las doce del mediodía"


def test_standalone_date_comma():
    assert spoken_date("es", day=28, month=3, year=2024, weekday=3,
                       standalone=True) \
        == "jueves, veintiocho de marzo de dos mil veinticuatro"


def test_default_has_no_article():
    assert spoken_time("es", 7, 5, **PHRASE) == "siete y cinco"


@pytest.mark.parametrize("tag", PARA)
@pytest.mark.parametrize("clock,expected", [
    ((12, 45), "un cuarto para la una de la tarde"),
    ((23, 45), "un cuarto para las doce de la noche"),
    ((5, 45), "un cuarto para las seis de la mañana"),
    ((11, 45), "un cuarto para las doce del mediodía"),
])
def test_period_of_the_named_hour_para(tag, clock, expected):
    assert spoken_time(tag, *clock, period=True, **PHRASE) == expected


@pytest.mark.parametrize("tag", ALL_ES)
@pytest.mark.parametrize("style", ["digits", "phrase"])
def test_no_doce_de_la_tarde(tag, style):
    for minute in range(60):
        spoken = spoken_time(tag, 12, minute, clock="12h", style=style,
                             period=True)
        assert "de la tarde" not in spoken or "doce" not in spoken, spoken
        if "una" in spoken.split():
            assert spoken.endswith("de la tarde"), spoken
        else:
            assert spoken.endswith("del mediodía"), spoken


_AMERICAN = ["es-419", "es-CL", "es-UY", "es-VE", "es-EC", "es-BO", "es-PY",
             "es-CR"]


@pytest.mark.parametrize("tag", _AMERICAN)
def test_american_tags_read_day_one_as_primero(tag):
    assert writes(tag)
    assert spoken_date(tag, day=1, month=5) == "primero de mayo"
    assert spoken_date(tag, day=1, month=5, year=2024) \
        == "primero de mayo de dos mil veinticuatro"
    assert spoken_date(tag, day=1, month=5, year=2024, weekday=2) \
        == "miércoles primero de mayo de dos mil veinticuatro"
    assert spoken_date(tag, day=1, month=5, weekday=2, standalone=True) \
        == "miércoles, primero de mayo"


@pytest.mark.parametrize("tag", ["es-CL", "es-419"])
def test_american_tags_keep_the_es_clock(tag):
    for h, m in [(14, 40), (12, 45), (1, 15), (23, 5)]:
        for kw in [dict(), dict(clock="12h"), dict(clock="12h", style="phrase"),
                   dict(clock="12h", style="phrase", period=True)]:
            assert spoken_time(tag, h, m, **kw) == spoken_time("es", h, m, **kw)
    assert spoken_time("es-CL", 14, 45, clock="12h", style="phrase") \
        == "tres menos cuarto"


def test_a_language_with_no_data_has_no_writer():
    assert not writes("xx-YY")
    with pytest.raises(UnsupportedForm):
        spoken_date("xx-YY", day=1, month=5)


@pytest.mark.parametrize("tag, base", [("pt-AO", "pt"), ("de-BE", "de")])
def test_an_unlisted_region_of_another_language_reads_the_language(tag, base):
    assert spoken_date(tag, day=1, month=5, year=2024) \
        == spoken_date(base, day=1, month=5, year=2024)
    assert spoken_time(tag, 14, 40) == spoken_time(base, 14, 40)
    assert spoken_year(tag, 1984) == spoken_year(base, 1984)


@pytest.mark.parametrize("tag", ["es-005", "es-013", "es-029", "es-BZ",
                                 "es-BR"])
def test_american_regions_read_as_es_419(tag):
    assert spoken_date(tag, day=1, month=5, year=2024) \
        == "primero de mayo de dos mil veinticuatro"


@pytest.mark.parametrize("tag", ["es-019", "es-003", "es-021"])
def test_regions_with_the_us_and_canada_read_as_es(tag):
    assert spoken_date(tag, day=1, month=5) == "uno de mayo"
