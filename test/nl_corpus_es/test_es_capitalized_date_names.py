"""A capitalised weekday or month right after a proper-noun cue is a name:
"don Domingo", "mi primo Julio".  Without the cue it keeps the date sense,
whatever its capital.

Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

from ._corpus import ANCHOR, ad, nomatch, start


@pytest.mark.parametrize("text", [
    "Don Domingo, el de la tienda, me vendió el pan más barato del barrio.",
    "Fui a la tienda de don Domingo a comprar pan.",
    "Mi primo Julio arregla bicicletas cerca de la plaza.",
    "Mi vecino Domingo toca la guitarra muy bien.",
])
def test_name_after_cue_is_no_date(text):
    nomatch(text)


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
