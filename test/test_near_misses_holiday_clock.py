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
    ("pt", "meio-dia menos dez graus", datetime(2017, 6, 27, 12)),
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
