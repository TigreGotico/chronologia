"""Spanish writes weekdays and months in lower case, so a capitalised one
inside a sentence is a name: "don Domingo", "mi primo Julio".

Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, nomatch, start


@pytest.mark.parametrize("text", [
    "Don Domingo, el de la tienda, me vendió el pan más barato del barrio.",
    "Mi primo Julio arregla bicicletas cerca de la plaza.",
    "Le pedí a Abril que me prestara su paraguas.",
    "Mi vecino Domingo toca la guitarra muy bien.",
])
def test_capitalized_name_is_no_date(text):
    nomatch(text)


def test_lowercase_weekday_still_reads():
    # next Sunday after Tue 2017-06-27 is 2017-07-02
    assert start("Nos vemos el domingo.") == ad(datetime(2017, 7, 2))


def test_sentence_initial_month_still_reads():
    assert start("Julio de 2018 fue muy caluroso.") == ad(datetime(2018, 7, 1))
