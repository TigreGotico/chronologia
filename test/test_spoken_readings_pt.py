"""pt-PT dates, years and clock times, written by hand from the sources.

- Day 1 is "primeiro" and every other day a cardinal; years and hours are
  cardinals: Cunha & Cintra, Nova Gramática do Português Contemporâneo, 7.ª ed.
  (Lexikon, 2017), p. 388. "Dezasseis, dezassete e dezanove" are the forms of
  Portugal: the same book, p. 386.
- Month names in lowercase: Acordo Ortográfico de 1990, Base XIX 1.º b).
- "Vinte horas, trinta minutos e vinte e quatro segundos": Ciberdúvidas 14586.
- "Zero horas" in Portugal: FLiP, Dúvidas Linguísticas, DID 1881.
- "São três e um quarto": Priberam, "quarto", sense 3. "São três menos dez" and
  "três menos um quarto": Ciberdúvidas 38623. "Dez e meia da manhã":
  Ciberdúvidas 31139. "Meia-noite e vinte": Ciberdúvidas 30136.
- "Mil e trezentos" takes "e" before a round hundred: Gramática do Português
  (Gulbenkian), p. 932, in Ciberdúvidas 8981.
- The periods "da madrugada", "da manhã", "da tarde" and "da noite" start at 0,
  6, 12 and 19: Unicode CLDR 49, dayPeriods.xml and pt.xml.
"""
import pytest

from chronologia.spoken import spoken_date, spoken_time, spoken_year

MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro"]

DATES = [
    (1, 1, None, "primeiro de janeiro"),
    (2, 2, None, "dois de fevereiro"),
    (21, 3, None, "vinte e um de março"),
    (30, 4, None, "trinta de abril"),
    (31, 5, None, "trinta e um de maio"),
    (16, 6, None, "dezasseis de junho"),
    (17, 7, None, "dezassete de julho"),
    (19, 8, None, "dezanove de agosto"),
    (1, 9, 1900, "primeiro de setembro de mil e novecentos"),
    (2, 10, 2000, "dois de outubro de dois mil"),
    (21, 11, 2024, "vinte e um de novembro de dois mil e vinte e quatro"),
    (31, 12, 2100, "trinta e um de dezembro de dois mil e cem"),
]

YEARS = [(1900, "mil e novecentos"), (2000, "dois mil"),
         (2024, "dois mil e vinte e quatro"), (2100, "dois mil e cem")]

HOURS_24 = [
    "zero horas", "uma hora", "duas horas", "três horas", "quatro horas",
    "cinco horas", "seis horas", "sete horas", "oito horas", "nove horas",
    "dez horas", "onze horas", "doze horas", "treze horas", "catorze horas",
    "quinze horas", "dezasseis horas", "dezassete horas", "dezoito horas",
    "dezanove horas", "vinte horas", "vinte e uma horas", "vinte e duas horas",
    "vinte e três horas"]

HOURS_12_WITH_PERIOD = [
    "meia-noite", "uma hora da madrugada", "duas horas da madrugada",
    "três horas da madrugada", "quatro horas da madrugada",
    "cinco horas da madrugada", "seis horas da manhã", "sete horas da manhã",
    "oito horas da manhã", "nove horas da manhã", "dez horas da manhã",
    "onze horas da manhã", "meio-dia", "uma hora da tarde",
    "duas horas da tarde", "três horas da tarde", "quatro horas da tarde",
    "cinco horas da tarde", "seis horas da tarde", "sete horas da noite",
    "oito horas da noite", "nove horas da noite", "dez horas da noite",
    "onze horas da noite"]

MINUTES = [
    ((0, 1), {}, "zero e um"),
    ((2, 15), {}, "duas e quinze"),
    ((16, 45), {}, "dezasseis e quarenta e cinco"),
    ((22, 30), {}, "vinte e duas e trinta"),
    ((0, 1), dict(style="units"), "zero horas e um minuto"),
    ((1, 15), dict(style="units"), "uma hora e quinze minutos"),
    ((22, 45), dict(style="units"), "vinte e duas horas e quarenta e cinco minutos"),
    ((13, 1), dict(clock="12h"), "uma e um"),
    ((5, 45), dict(clock="12h", period=True), "cinco e quarenta e cinco da madrugada"),
    ((6, 15), dict(clock="12h", period=True), "seis e quinze da manhã"),
    ((12, 30), dict(clock="12h", period=True), "doze e trinta da tarde"),
    ((19, 1), dict(clock="12h", period=True), "sete e um da noite"),
    ((14, 30), dict(style="units", clock="12h", period=True),
     "duas horas e trinta minutos da tarde"),
    ((3, 15), dict(style="phrase", clock="12h"), "três e um quarto"),
    ((10, 30), dict(style="phrase", clock="12h", period=True), "dez e meia da manhã"),
    ((14, 45), dict(style="phrase", clock="12h"), "três menos um quarto"),
    ((14, 50), dict(style="phrase", clock="12h"), "três menos dez"),
    ((20, 30, 24), dict(style="units"),
     "vinte horas trinta minutos e vinte e quatro segundos"),
    ((0, 20), dict(style="phrase", clock="12h"), "meia-noite e vinte"),
    ((21, 15), dict(style="phrase", clock="12h", period=True),
     "nove e um quarto da noite"),
]


@pytest.mark.parametrize("month,expected", enumerate(MONTHS, 1))
def test_month(month, expected):
    assert spoken_date("pt-PT", month=month) == expected


@pytest.mark.parametrize("day,month,year,expected", DATES)
def test_date(day, month, year, expected):
    assert spoken_date("pt-PT", day=day, month=month, year=year) == expected


@pytest.mark.parametrize("year,expected", YEARS)
def test_year(year, expected):
    assert spoken_year("pt-PT", year) == expected


@pytest.mark.parametrize("hour,expected", enumerate(HOURS_24))
def test_whole_hour(hour, expected):
    assert spoken_time("pt-PT", hour, 0) == expected


@pytest.mark.parametrize("hour,expected", enumerate(HOURS_12_WITH_PERIOD))
def test_whole_hour_with_its_period(hour, expected):
    assert spoken_time("pt-PT", hour, 0, clock="12h", period=True) == expected


@pytest.mark.parametrize("clock,options,expected", MINUTES)
def test_minutes(clock, options, expected):
    assert spoken_time("pt-PT", *clock, **options) == expected
