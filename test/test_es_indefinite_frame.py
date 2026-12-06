"""Spanish: an indefinite article before a part of the day opens a scene.

«Una mañana de neblina» names no date: «una» is no clock hour and «mañana»
is no "tomorrow".  A number, a weekday or a year in the text keeps its own
reading.  Anchor: Tuesday 2017-06-27 13:04; each value is hand arithmetic.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)

NO_DATE = [
    "Una mañana de esas frías en Bogotá, mi abuela me dijo algo.",
    "Mi abuela contaba que una mañana de neblina llegó el circo.",
    "Tengo una mañana libre.",
    "Una mañana cualquiera se fue del pueblo.",
    "Una tarde de verano nos sentamos en el parque.",
    "Una noche de diciembre salimos a caminar.",
    "Fue una noche antes de la boda.",
    "Una mañana de esas frías de agosto, mi abuela se fue caminando hasta la plaza.",
    "Una mañana de esas frías de enero, mi abuela se fue caminando hasta la finca.",
    "Una noche de esas largas de diciembre.",
    "Una tarde de esas de agosto salimos.",
]

# (text, start, end)
DATES = [
    ("Tengo una cita mañana.", (2017, 6, 28), (2017, 6, 29)),
    ("Mañana tengo una reunión.", (2017, 6, 28), (2017, 6, 29)),
    ("Te llamo mañana.", (2017, 6, 28), (2017, 6, 29)),
    ("Quiero una. Mañana vuelvo.", (2017, 6, 28), (2017, 6, 29)),
    ("Quiero una, mañana.", (2017, 6, 28), (2017, 6, 29)),
    ("Nos vemos pasado mañana.", (2017, 6, 29), (2017, 6, 30)),
    ("Una mañana de agosto de 2019 llegó la carta.", (2019, 8, 1), (2019, 9, 1)),
    ("Fue una mañana de 2019.", (2019, 1, 1), (2020, 1, 1)),
    ("Fue una mañana de lunes.", (2017, 7, 3), (2017, 7, 4)),
    ("Llegó a la una de la mañana.", (2017, 6, 28, 1), (2017, 6, 28, 1, 1)),
    ("Un día de estos viajo en diciembre.", (2017, 12, 1), (2018, 1, 1)),
    ("Una mañana de lunes en agosto.", (2017, 8, 1), (2017, 9, 1)),
    ("Viajo en agosto, una mañana de esas.", (2017, 8, 1), (2017, 8, 2)),
    ("Una noche de esas largas del 5 de diciembre.", (2017, 12, 5), (2017, 12, 6)),
    ("Una tarde a las 5 sonó el teléfono.", (2017, 6, 27, 17), (2017, 6, 27, 17, 1)),
]


@pytest.mark.parametrize("text", NO_DATE)
@pytest.mark.parametrize("lang", ["es", "es-CO"])
def test_a_scene_frame_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("text,start,end", DATES)
@pytest.mark.parametrize("lang", ["es", "es-CO"])
def test_a_date_keeps_its_reading(lang, text, start, end):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert (got.span.start, got.span.end) == (AstroDate(*start), AstroDate(*end))
