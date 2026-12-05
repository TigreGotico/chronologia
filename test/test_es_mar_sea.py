"""Spanish «mar» after an article is the sea, not March or Tuesday.

Anchor: Tuesday 2017-06-27 13:04; each value is hand arithmetic.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)

NO_DATE = [
    "Se fue a vivir junto al mar.",
    "Vamos al mar.",
    "El mar estaba en calma.",
    "Los pescadores volvieron del mar.",
    "La mar estaba brava.",
]

DATES = [
    ("el 3 de mar", (2018, 3, 3), (2018, 3, 4)),
    ("del 3 al 5 de mar", (2018, 3, 3), (2018, 3, 6)),
    ("en mar de 2019", (2019, 3, 1), (2019, 4, 1)),
    ("el mar 4 de julio", (2017, 7, 4), (2017, 7, 5)),
]


@pytest.mark.parametrize("text", NO_DATE)
@pytest.mark.parametrize("lang", ["es", "es-CO"])
def test_the_sea_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("text,start,end", DATES)
@pytest.mark.parametrize("lang", ["es", "es-CO"])
def test_the_abbreviation_keeps_its_date(lang, text, start, end):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert (got.span.start, got.span.end) == (AstroDate(*start), AstroDate(*end))
