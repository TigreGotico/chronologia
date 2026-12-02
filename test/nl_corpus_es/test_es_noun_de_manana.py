"""A noun before "de mañana" makes it tomorrow's: "al partido de mañana",
"al partido de fútbol de mañana".  A second date elsewhere in the sentence
does not take the morning band off "mañana por la mañana".

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end

TOMORROW = (datetime(2017, 6, 28), datetime(2017, 6, 29))


def test_al_partido_de_manana():
    assert start_end("Parce, ¿usted sí va a ir al partido de mañana o le "
                     "toca quedarse camellando?") == TOMORROW


def test_al_partido_de_futbol_de_manana():
    assert start_end("Parce, ¿usted sí va a ir al partido de fútbol de mañana "
                     "o le toca quedarse camellando?") == TOMORROW


def test_manana_por_la_manana_with_a_later_weekday():
    got = start_end("Mi mamá me pidió que la acompañara mañana por la mañana "
                    "a la plaza de mercado a comprar las frutas para el "
                    "almuerzo del domingo.")
    assert got == (datetime(2017, 6, 28, 6), datetime(2017, 6, 28, 12))
