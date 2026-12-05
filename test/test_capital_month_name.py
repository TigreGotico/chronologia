"""es, fr: a month written with a capital inside a sentence can be a name.

Spanish and French write months in lower case, so «Parce, Julio me dijo» and
«la surface de Mars» carry `Reason.PROPER_NAME`: the reading stays, and a
caller that refuses the reason gets nothing.  A date connector before the word
keeps a plain date.  Anchor: Tuesday 2017-06-27 13:04; the next July starts
on 2017-07-01 and the next March on 2018-03-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate
from chronologia.extract.model import Reason

ANCHOR = datetime(2017, 6, 27, 13, 4)
NAME = frozenset({Reason.PROPER_NAME})
JULY = (AstroDate(2017, 7, 1), AstroDate(2017, 8, 1))
MARCH = (AstroDate(2018, 3, 1), AstroDate(2018, 4, 1))

NAMES = [
    ("es", "Parce, Julio me dijo que la arepa está buenísima.", JULY),
    ("es-CO", "¿Usted sabe si Julio por fin le devolvió la bicicleta?", JULY),
    ("es", "Viene Julio, el de la tienda.", JULY),
    ("es", "Oiga, Julio me prestó la licuadora.", JULY),
    ("fr", "Un robot explore la surface de Mars.", MARCH),
    ("fr", "Il scrute Mars avec son télescope.", MARCH),
    ("fr", "Le robot roule sur Mars.", MARCH),
    ("fr-BE", "Les canyons poussiéreux de Mars sont immenses.", MARCH),
]

DATES = [
    ("es", "Nos vemos en Julio.", JULY),
    ("es", "Vuelvo a finales de Julio.", None),
    ("es", "Será en el mes de Julio.", JULY),
    ("es", "Desde Julio no lo veo.", None),
    ("es", "Hasta Julio no hay clases.", None),
    ("es", "Pago antes de Julio.", None),
    ("es", "A partir de Julio.", None),
    ("es", "Todo Julio estaré fuera.", JULY),
    ("es", "Para Julio ya estará listo.", None),
    ("es", "La reunión es el 3 de Julio.", (AstroDate(2017, 7, 3), AstroDate(2017, 7, 4))),
    ("es", "NOS VEMOS EN JULIO", JULY),
    ("es", "Julio me prestó la cicla.", JULY),
    ("es", "nos vemos en julio", JULY),
    ("fr", "On se voit en Mars.", MARCH),
    ("fr", "Depuis Mars il ne vient plus.", None),
    ("fr", "Fin Mars je pars.", None),
    ("fr", "Au mois de Mars il pleut.", MARCH),
    ("fr", "À partir de Mars.", None),
    ("fr", "D'ici Mars.", None),
    ("fr", "Avant Mars.", None),
    ("fr", "Le 3 Mars je pars.", (AstroDate(2018, 3, 3), AstroDate(2018, 3, 4))),
    ("fr", "Mars arrive vite cette année.", None),
    ("fr", "on se voit en mars", MARCH),
]


@pytest.mark.parametrize("lang,text,span", NAMES)
def test_a_capital_month_inside_a_sentence_carries_the_name_reason(lang, text, span):
    got = extract_timespan(text, lang, ANCHOR)
    assert (got.span.start, got.span.end) == span
    assert Reason.PROPER_NAME in got.reasons
    assert extract_timespan(text, lang, ANCHOR, refuse=NAME) is None


@pytest.mark.parametrize("lang,text,span", DATES)
def test_a_date_cue_keeps_a_plain_date(lang, text, span):
    got = extract_timespan(text, lang, ANCHOR)
    refused = extract_timespan(text, lang, ANCHOR, refuse=NAME)
    assert got is not None and not got.reasons
    assert refused is not None and refused.span == got.span
    if span is not None:
        assert (got.span.start, got.span.end) == span
