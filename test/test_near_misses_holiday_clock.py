"""Sentences next to the rules of the postposed holiday marker, the named-hour
clocks and the hour one, which those rules must not read.

Anchor Tuesday 2017-06-27 09:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 9, 4)


def _start(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return None if got is None else got.span.start.datetime()


@pytest.mark.parametrize("lang,text,expected", [
    # the next Christmas, not the last: the word after it is no date marker
    ("pt", "comprei 3 postais de Natal passados", datetime(2017, 12, 25)),
    ("pt", "a Rua do Natal, passado o largo", datetime(2017, 12, 25)),
    ("pt", "o Natal, passado um mês, esquece", datetime(2017, 12, 25)),
    ("pt", "a festa do Natal passada a ferro", datetime(2017, 12, 25)),
    ("fr", "Noël, dernier délai", datetime(2017, 12, 25)),
    ("pt", "o Natal seguinte foi em 2019", datetime(2019, 12, 25)),
    ("pt", "no Natal anterior a 2015", datetime(2015, 12, 25)),
    # the holiday stays the date
    ("pt", "a Páscoa é hoje uma festa comercial", datetime(2018, 4, 1)),
    # the article, not one o'clock
    ("pt", "de uma página às três", datetime(2017, 6, 27, 15)),
    ("pt", "da uma vez às três", datetime(2017, 6, 27, 15)),
    ("pt", "de uma a três pessoas", None),
    ("ca", "d'una pàgina a dues", datetime(2017, 6, 27, 14)),
    ("ca", "d'una vegada a les tres", datetime(2017, 6, 27, 15)),
    ("ca", "d'una a dues persones", None),
    # minutes followed by a counted noun
    ("it", "a mezzogiorno e venti persone", datetime(2017, 6, 27, 12)),
    ("it", "a mezzogiorno e 2 bambini", datetime(2017, 6, 27, 12)),
    # a change of length or a count of rooms
    ("pt", "passou de 6 para 8 horas", None),
    ("pt", "subiu das 6 para as 8 horas", None),
    ("pt", "dez para as três horas de aula", None),
    ("pt", "três quartos para as duas famílias", None),
    ("pt", "reservei três quartos para as quatro noites", None),
    ("fr", "le trajet passe de 1h à 2h", None),
    ("pt", "o voo passou de 2h a 3h", None),
    ("pt", "mesa para 4 para as 8 horas", None),
    ("pt", "quero 2 para as 8 horas", None),
    ("pt", "reservei um quarto para as três horas", None),
])
def test_near_miss(lang, text, expected):
    assert _start(text, lang) == expected


@pytest.mark.parametrize("lang,text,expected", [
    # an article before the number is an hour, and "tra ... e" is a range
    ("it", "tra mezzogiorno e le due", (12, 0)),
    ("it", "tra mezzanotte e le sei", (0, 0)),
    ("it", "a mezzanotte e alle tre", (0, 0)),
    ("it", "tra mezzogiorno e due", (12, 0)),
    # a count before "para", not minutes to the hour
    ("pt", "mudei a reunião das 11 para o meio-dia", (12, 0)),
    ("pt", "mesa para 3 para o meio-dia", (12, 0)),
    ("pt", "encomendei 10 para a meia-noite", (0, 0)),
    ("pt", "alugo um quarto para o meio-dia", (12, 0)),
    # a price
    ("fr", "formule midi 13€", (12, 0)),
])
def test_near_miss_clock(lang, text, expected):
    start = _start(text, lang)
    assert (start.hour, start.minute) == expected


@pytest.mark.parametrize("text,expected", [
    ("No Natal passado os meus pais vieram", datetime(2016, 12, 25)),
    ("no Natal passado em Lisboa choveu", datetime(2016, 12, 25)),
    ("na Páscoa passada a família reuniu-se", datetime(2017, 4, 16)),
    ("o Natal passado um mês esquece-se", datetime(2017, 12, 25)),
])
def test_the_holiday_marker_before_a_clause(text, expected):
    assert _start(text, "pt") == expected


@pytest.mark.parametrize("lang,text,expected", [
    # a word after the minutes keeps them
    ("pt", "ao meio-dia e dez no café", (27, 12, 10)),
    ("pt", "à meia-noite e vinte começa o filme", (28, 0, 20)),
    ("pt", "ao meio-dia e trinta de amanhã", (28, 12, 30)),
    ("pt", "ao meio-dia e dez pessoas vieram", (27, 12, 10)),
    ("fr", "à midi moins dix devant la gare", (27, 11, 50)),
    ("fr", "minuit moins cinq et je dors", (27, 23, 55)),
    ("fr", "à midi et dix au café", (27, 12, 10)),
    # a price or a comma separates the number from the hour
    ("fr", "menu à midi 13€", (27, 12, 0)),
    ("fr", "le menu à midi 15 €", (27, 12, 0)),
    ("fr", "à midi, 20", (27, 12, 0)),
    ("it", "a mezzogiorno e 5€", (27, 12, 0)),
])
def test_minutes_after_a_named_hour(lang, text, expected):
    start = _start(text, lang)
    assert (start.day, start.hour, start.minute) == expected


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1398")
def test_three_rooms_booked_for_four():  # reads 15:15
    start = _start("reservei três quartos para as quatro da tarde", "pt")
    assert (start.hour, start.minute) == (16, 0)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1408")
def test_a_temperature_after_midday():  # reads 11:50
    start = _start("meio-dia menos dez graus", "pt")
    assert (start.hour, start.minute) == (12, 0)


# The day before a range that opens at one o'clock (#1943): the value is the
# day, which a repair of the range must keep.
@pytest.mark.parametrize("lang,text,day", [
    ("pt", "reunião amanhã da uma às três da tarde", (6, 28)),
    ("pt", "segunda da uma às três da tarde", (7, 3)),
    ("pt", "almoço na sexta da uma às duas da tarde", (6, 30)),
    ("pt", "dia 5 de julho da uma às três da tarde", (7, 5)),
    ("it", "riunione lunedì dall'una alle tre del pomeriggio", (7, 3)),
    ("it", "riunione domani dall'una alle tre di pomeriggio con Paolo", (6, 28)),
    ("it", "il 5 luglio dall'una alle tre di pomeriggio", (7, 5)),
])
def test_the_day_before_a_range_from_one(lang, text, day):
    start = _start(text, lang)
    assert (start.month, start.day) == day


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1944")
def test_a_range_lead_leaves_no_remainder_before_later_words():
    got = extract_timespan("réunion du 10h au 12h avec Paul", "fr", ANCHOR)
    assert got.remainder == "réunion avec Paul"
