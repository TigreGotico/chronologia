"""The spoken form of a Galician date, clock time and year.

text2spoken gl.tsv has no date, time or year row, so there is no gold file.
The expected values are worked out by hand. Sources are in
chronologia/locale/gl/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["gl", "gl-ES", "gl-ES-x-ourense"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("gl-PT")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "un de maio de dous mil vinte e seis"),
    (dict(day=1, month=2, year=2001), "un de febreiro de dous mil un"),
    (dict(day=15, month=1), "quince de xaneiro"),
    (dict(day=21, month=6), "vinte e un de xuño"),
    (dict(day=2, month=1, year=2026, weekday=4),
     "venres dous de xaneiro de dous mil vinte e seis"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "sábado nove de setembro de dous mil vinte e tres"),
    (dict(day=31, month=12), "trinta e un de decembro"),
    (dict(day=2), "dous"),
    (dict(month=7), "xullo"),
    (dict(month=3, year=2024), "marzo de dous mil vinte e catro"),
    (dict(weekday=2), "mércores"),
])
def test_dates(fields, expected):
    assert spoken_date("gl", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dous mil vinte e seis"), (2000, "dous mil"),
    (1914, "mil novecentos catorce"), (1984, "mil novecentos oitenta e catro"),
    (1100, "mil cen"), (1, "un")])
def test_years(year, expected):
    assert spoken_year("gl-ES", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((18, 0), "dezaoito horas"), ((1, 0), "unha"), ((21, 0), "vinte e unha horas"),
    ((8, 5), "oito cero cinco"), ((14, 30), "catorce trinta"),
    ((23, 59), "vinte e tres cincuenta e nove")])
def test_digits(clock, expected):
    assert spoken_time("gl", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((10, 0), "dez en punto"), ((22, 0), "dez en punto"),
    ((1, 0), "unha en punto"), ((8, 0), "oito en punto"),
    ((10, 15), "dez e cuarto"), ((13, 15), "unha e cuarto"),
    ((8, 5), "oito cero cinco"), ((8, 30), "oito e media"),
    ((13, 30), "unha e media"), ((14, 30), "dúas e media"),
    ((8, 45), "oito corenta e cinco"), ((8, 25), "oito vinte e cinco"),
    ((0, 0), "doce en punto"), ((0, 30), "doce e media"),
])
def test_phrase(clock, expected):
    assert spoken_time("gl", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((10, 0), "dez da mañá"), ((22, 0), "dez da noite"),
    ((3, 15), "tres e cuarto da madrugada"),
    ((16, 15), "catro e cuarto da tarde"),
    ((9, 7), "nove cero sete da mañá"),
    ((8, 30), "oito e media da mañá"), ((14, 30), "dúas e media da tarde"),
    ((1, 30), "unha e media da madrugada"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("gl", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("clock,fields,expected", [
    # RAG "hora": "Son as catro", "Son as cinco da tarde"
    ((4, 0), dict(clock="12h"), "as catro"),
    ((17, 0), dict(clock="12h", period=True), "as cinco da tarde"),
    # Universidade de Vigo: "Son as dez e cuarto"
    ((10, 15), dict(clock="12h", style="phrase"), "as dez e cuarto"),
    # IES Salvador de Madariaga: "As sete e media da tarde", "as dezanove horas"
    ((19, 30), dict(clock="12h", style="phrase", period=True),
     "as sete e media da tarde"),
    ((19, 0), {}, "as dezanove horas"),
    # IES Salvador de Madariaga: "a unha, dúas, tres, catro da tarde"
    ((13, 0), dict(clock="12h", period=True), "a unha da tarde"),
    ((14, 0), dict(clock="12h", period=True), "as dúas da tarde"),
    ((1, 0), dict(clock="12h", style="phrase", period=True),
     "a unha da madrugada"),
    # RAG "punto": "Chegou ás sete en punto", ás = a + as
    ((7, 0), dict(clock="12h", style="phrase"), "as sete en punto"),
    # the rule of the article on the other readings
    ((1, 0), {}, "a unha"), ((1, 5), {}, "a unha cero cinco"),
    ((13, 0), {}, "as trece horas"), ((21, 0), {}, "as vinte e unha horas"),
    ((0, 0), {}, "as cero horas"),
    ((13, 30), dict(clock="12h", style="phrase"), "a unha e media"),
    ((12, 45), dict(clock="12h", style="phrase"), "as doce corenta e cinco"),
])
def test_standalone(clock, fields, expected):
    assert spoken_time("gl", *clock, standalone=True, **fields) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("gl", 14, 30, style="units"),
    lambda: spoken_time("gl", 14, 30, style="phrase"),
    lambda: spoken_year("gl", 2024, ordinal=True),
    lambda: spoken_date("gl", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("gl", **fields)
