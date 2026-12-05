"""es: a month after a scene frame with a demonstrative phrase, and a weekday
after «se llama», name no date.

Anchor: Tuesday 2017-06-27 13:04; each value is hand arithmetic.  The name
rows carry `Reason.PROPER_NAME`, so they are read with every reason refused.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate
from chronologia.extract.model import Reason

ANCHOR = datetime(2017, 6, 27, 13, 4)
REFUSE = frozenset(Reason)

NO_DATE = [
    "Una mañana de esas frías de agosto, mi abuela se fue caminando.",
    "Una mañana de esas frías de enero, mi abuela se fue.",
    "Una noche de esas largas de diciembre.",
    "Una tarde de esas de verano.",
    "El señor se llama Domingo y prepara empanadas.",
    "Mi perro se llama Domingo.",
]

DATES = [
    ("Una mañana de esas frías de agosto de 2019.", (2019, 8, 1), (2019, 9, 1)),
    ("Una mañana de esas, el 3 de agosto, salimos.", (2017, 8, 3), (2017, 8, 4)),
    ("Una mañana de esas frías del 3 de agosto.", (2017, 8, 3), (2017, 8, 4)),
    ("Me llama Domingo a las 9.", (2017, 7, 2, 9), (2017, 7, 2, 9, 1)),
    ("Te llamo el domingo.", (2017, 7, 2), (2017, 7, 3)),
    ("Me llama el Domingo.", (2017, 7, 2), (2017, 7, 3)),
]


@pytest.mark.parametrize("text", NO_DATE)
def test_no_date(text):
    assert extract_timespan(text, "es-CO", ANCHOR, refuse=REFUSE) is None


@pytest.mark.parametrize("text,start,end", DATES)
def test_a_date_keeps_its_reading(text, start, end):
    got = extract_timespan(text, "es-CO", ANCHOR, refuse=REFUSE)
    assert got is not None
    assert (got.span.start, got.span.end) == (AstroDate(*start), AstroDate(*end))
