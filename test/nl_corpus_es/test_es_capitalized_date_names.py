"""A capitalised weekday or month right after a proper-noun cue is a name:
"don Domingo", "mi primo Julio".  Without the cue it keeps the date sense,
whatever its capital.

Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

from ._corpus import ANCHOR, ad, start


@pytest.mark.parametrize("text", [
    "Don Domingo, el de la tienda, me vendió el pan más barato del barrio.",
    "Fui a la tienda de don Domingo a comprar pan.",
    "Mi primo Julio arregla bicicletas cerca de la plaza.",
    "Mi vecino Domingo toca la guitarra muy bien.",
    "mi primo Julio llega",
    "don Domingo vino",
    "mi amigo Abril vino",
    "Sr Lunes llegó",
    "Señor Lunes llegó",
    "mi papá Domingo vino",
    "mamá Domingo",
    "papá Domingo vino",
    # RAE spelling writes weekdays in lower case, so a bare capitalised
    # weekday after a kinship noun with no article is a name.
    "A mi tía Lunes la veo",
    "mi primo Julio a la tienda",
    "don Domingo de la tienda",
])
def test_name_after_cue_is_no_date(text):
    assert extract_timespan(text, "es", ANCHOR,
                            refuse=frozenset(Reason)) is None


# next Monday after Tue 2017-06-27 is 2017-07-03; next Friday 2017-06-30;
# next Tuesday 2017-07-04
@pytest.mark.parametrize("text,day", [
    ("Nos vemos el Lunes.", datetime(2017, 7, 3)),
    ("El Lunes nos vemos.", datetime(2017, 7, 3)),
    ("Plazo hasta el Viernes.", datetime(2017, 6, 30)),
    ('Dijo: "Lunes".', datetime(2017, 7, 3)),
    ("NOS VEMOS EL LUNES", datetime(2017, 7, 3)),
    ("Nos vemos el domingo.", datetime(2017, 7, 2)),
])
def test_capitalised_weekday_without_cue_reads(text, day):
    assert start(text) == ad(day)


def test_capitalised_weekday_with_clock_reads():
    assert start("Te veo el Martes a las 5") == ad(datetime(2017, 7, 4, 5, 0))


@pytest.mark.parametrize("lang", ["es-MX", "es-AR"])
def test_capitalised_weekday_regional(lang):
    r = extract_timespan("nos vemos el Lunes", lang, ANCHOR)
    assert r.span.start == ad(datetime(2017, 7, 3))


def test_sentence_initial_month_still_reads():
    assert start("Julio de 2018 fue muy caluroso.") == ad(datetime(2018, 7, 1))


# A comma, a colon or a full stop between the cue and the name ends the
# name phrase: a vocative or a new sentence.  Fri 2017-06-30, Mon 2017-07-03,
# Tue 2017-07-04; "Abril" alone is 2018-04-01, "5 de Abril" 2018-04-05.
F, M, T = datetime(2017, 6, 30), datetime(2017, 7, 3), datetime(2017, 7, 4)


@pytest.mark.parametrize("text,when", [
    ("Tía, Viernes nos vemos", F),
    ("Madre, Lunes sin falta", M),
    ("mi novia, Viernes cena", F),
    ("mi jefe, Lunes no", M),
    ("Pregunta a mi tío. Viernes vamos", F),
    ("Le pregunté a la señora. Lunes vale", M),
    ("le dije a mi tía: Viernes", F),
    ("le dije a mi jefe: Lunes", M),
    ("Doctor, Martes a las 10", datetime(2017, 7, 4, 10)),
    ("Padre: Viernes a las 9", datetime(2017, 6, 30, 9)),
    ("el Viernes", F),
    ("ven el Viernes", F),
    ("Agenda del Lunes", M),
    ("Dijo: Lunes a las 3", datetime(2017, 7, 3, 3)),
    ("CITA EL LUNES 3 DE JULIO", M),
    ("Sábado 5 de Abril", datetime(2018, 4, 5)),
    ("Madre, el Lunes vamos", M),
    ("Señor, el Viernes no puedo", F),
    ("mi amigo, en Abril vamos a Roma", datetime(2018, 4, 1)),
    ("dile a tu jefe el Lunes", M),
    ("PADRE LUNES", M),
])
def test_punctuated_or_uncued_weekday_reads(text, when):
    assert start(text) == ad(when)


def test_vocative_title_regional():
    r = extract_timespan("Señor, Viernes a las 3", "es-CO", ANCHOR)
    assert r.span.start == ad(datetime(2017, 6, 30, 3))


# Only one ASCII space joins a cue to a name.  A newline, a tab, a dash or an
# ellipsis between them keeps the date.
@pytest.mark.parametrize("text,when", [
    ("Doctor\nMartes a las 10", datetime(2017, 7, 4, 10)),
    ("Gracias, doctor\nMartes a las 10", datetime(2017, 7, 4, 10)),
    ("Gracias señor\nViernes a las 3", datetime(2017, 6, 30, 3)),
    ("Gracias señor\tViernes a las 3", datetime(2017, 6, 30, 3)),
    ("Hola señor-Viernes a las 3", datetime(2017, 6, 30, 3)),
    ("Señor…Viernes a las 3", datetime(2017, 6, 30, 3)),
    ("Mi jefe\nLunes a las 9", datetime(2017, 7, 3, 9)),
    ("mi jefe…Lunes a las 9", datetime(2017, 7, 3, 9)),
    ("mi jefe…Lunes", M),
    ("Tía\nViernes nos vemos", F),
    ("Madre\nLunes sin falta", M),
])
def test_cue_not_one_space_before_weekday_reads(text, when):
    assert start(text) == ad(when)


# A clock or a date after the name keeps the date reading.
@pytest.mark.parametrize("text,when", [
    ("el tío Lunes a las 9", datetime(2017, 7, 3, 9)),
    ("Gracias, señor Viernes a las 3", datetime(2017, 6, 30, 3)),
    ("mi tío Viernes a las 3", datetime(2017, 6, 30, 3)),
    ("Doctor Martes a las 10", datetime(2017, 7, 4, 10)),
    ("don Domingo a las nueve", datetime(2017, 7, 2, 9)),
    ("don Domingo 3 de marzo", datetime(2018, 3, 3)),
    # the clock is in the next sentence
    ("el tío Lunes. A las 9 vamos", datetime(2017, 7, 3)),
])
def test_cue_name_with_clock_or_date_reads(text, when):
    assert start(text) == ad(when)
