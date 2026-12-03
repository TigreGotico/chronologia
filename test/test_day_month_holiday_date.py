"""A day and a month is a date, also where the words name a holiday.

"25 de abril" is the Portuguese Freedom Day and "1 de maio" is Labour Day,
but with a year after them they name that day of that year, never the whole
year.  The anchor is Tuesday 2017-06-27, so a bare 25 April or 1 May next
falls in 2018.  Every expected day is the calendar date the sentence writes.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

DATES = [
    ("pt", "25 de abril de 1974", (1974, 4, 25)),
    ("pt", "1 de maio de 2031", (2031, 5, 1)),
    ("es", "1 de mayo de 1974", (1974, 5, 1)),
    ("pt", "vinte e cinco de abril de 1974", (1974, 4, 25)),
    ("pt", "primeiro de maio de 2031", (2031, 5, 1)),
    ("es", "primero de mayo de 1974", (1974, 5, 1)),
    ("pt", "1º de maio de 2020", (2020, 5, 1)),
    ("pt", "no dia 25 de abril de 1974 às 10h", (1974, 4, 25)),
    ("pt", "o 25 de Abril de 1974 foi uma quinta-feira", (1974, 4, 25)),
    ("pt", "25 de abril de 1974 e 1 de maio de 1974", (1974, 4, 25)),
    ("pt", "no 25 de abril", (2018, 4, 25)),
    ("pt", "25 de abril", (2018, 4, 25)),
    ("es", "el 12 de octubre de 1492", (1492, 10, 12)),
    ("pt", "5 de outubro de 1910", (1910, 10, 5)),
    ("fr", "le 14 juillet 1789", (1789, 7, 14)),
    ("it", "il 25 aprile 1945", (1945, 4, 25)),
    ("en", "4th of July 1776", (1776, 7, 4)),
    ("de", "am 3. Oktober 1990", (1990, 10, 3)),
]

@pytest.mark.parametrize("lang,text,ymd", DATES)
def test_day_and_month_is_that_day(lang, text, ymd):
    res = extract_timespan(text, lang=lang, anchor=ANCHOR)
    start = res.span.start
    assert (start.year, start.month, start.day) == ymd

@pytest.mark.parametrize("lang,text,remainder", [
    ("pt", "25 de abril de 1974", ""),
    ("pt", "1 de maio de 2031", ""),
    ("es", "1 de mayo de 1974", ""),
])
def test_the_year_joiner_is_not_left_over(lang, text, remainder):
    assert extract_timespan(text, lang=lang, anchor=ANCHOR).remainder == remainder

@pytest.mark.parametrize("lang,text,ymd", [
    ("pt", "14 de abril de 1974", (1974, 4, 14)),
    ("pt", "26 de abril de 1974", (1974, 4, 26)),
    ("pt", "25 de dezembro de 2018", (2018, 12, 25)),
    ("es", "2 de mayo de 1974", (1974, 5, 2)),
    ("pt", "no Natal de 2018", (2018, 12, 25)),
    ("pt", "Natal", (2017, 12, 25)),
    ("pt", "dia do trabalhador", (2018, 5, 1)),
    ("es", "Navidad", (2017, 12, 25)),
    ("fr", "Noël", (2017, 12, 25)),
])
def test_other_readings_keep_their_day(lang, text, ymd):
    start = extract_timespan(text, lang=lang, anchor=ANCHOR).span.start
    assert (start.year, start.month, start.day) == ymd

@pytest.mark.parametrize("lang,text,years", [
    ("pt", "em 1974", (1974, 1975)),
    ("es", "en 1974", (1974, 1975)),
])
def test_a_year_alone_stays_the_year(lang, text, years):
    span = extract_timespan(text, lang=lang, anchor=ANCHOR).span
    assert (span.start.year, span.end.year) == years
    assert (span.start.month, span.start.day) == (1, 1)

def test_a_range_of_two_holiday_dates_is_a_range():
    span = extract_timespan("de 25 de abril a 1 de maio", lang="pt",
                            anchor=ANCHOR).span
    assert (span.start.year, span.start.month, span.start.day) == (2018, 4, 25)
    assert (span.end.year, span.end.month, span.end.day) == (2018, 5, 2)

PLACE_NAMES = [
    ("pt", "Atravessei a ponte 25 de abril de carro."),
    ("pt", "A rua 1 de maio está cortada."),
    ("pt", "O estádio 1º de maio fica em Braga."),
    ("es", "Vivo en la avenida 1 de mayo."),
    ("pt", "A praça 25 de abril está cheia."),
    ("pt", "O largo 1 de maio tem uma fonte."),
    ("pt", "A escola 25 de abril fica perto."),
    ("pt", "O hospital 1 de maio tem urgência."),
    ("es", "La calle 1 de mayo es larga."),
    ("es", "Quedamos en la plaza 1 de mayo."),
    ("pt", "A estação 25 de abril fecha cedo."),
    ("es", "La estación 1 de mayo está cerrada."),
]

@pytest.mark.parametrize("lang,text", PLACE_NAMES)
def test_a_place_name_is_not_a_date(lang, text):
    assert extract_timespan(text, lang=lang, anchor=ANCHOR) is None

def test_a_noun_before_a_dated_holiday_with_year():
    start = extract_timespan("A revolução de 25 de abril de 1974 mudou o país.",
                             lang="pt", anchor=ANCHOR).span.start
    assert (start.year, start.month, start.day) == (1974, 4, 25)
