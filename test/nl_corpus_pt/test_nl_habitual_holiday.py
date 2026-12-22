# -*- coding: utf-8 -*-
"""A holiday name in a clause of custom ("nunca", "sempre") names no date.

"o bacalhau nunca falta na consoada" says what a family does every year, not
when the next Christmas Eve is.  A name with a year, a demonstrative, "para",
or a clause without the adverb keeps its date.  Christmas Day is 25 December
and Christmas Eve 24 December; the anchor 2017-06-27 is before both.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

from ._corpus import ANCHOR, ad, start

HABITUAL = [
    "Lá em casa, o bacalhau com todos nunca pode faltar na consoada, mesmo que metade da família torça o nariz às couves.",
    "Lá em casa, o bacalhau com todos nunca falta na consoada, e a minha avó jura que o segredo está no azeite que traz da aldeia.",
    "Lá em casa, o bacalhau com todos nunca pode faltar na consoada, por mais que os miúdos torçam o nariz.",
    "Lá em casa nunca falta bacalhau no Natal.",
    "Lá em casa, sempre houve bacalhau na consoada, e ninguém se queixa.",
    "Em casa da avó, o bolo-rei sempre foi servido no Natal, mesmo nos anos de pouco dinheiro.",
    "Os miúdos nunca dormem na noite de Natal, por mais que a mãe insista.",
    "Sempre comemos peru no Natal.",
    "Nunca passo no Natal sozinho.",
]


@pytest.mark.parametrize("text", HABITUAL)
def test_habitual_holiday_names_no_date(text):
    assert extract_timespan(text, "pt", ANCHOR,
                            refuse=frozenset(Reason)) is None


KEPT = [
    ("No Natal vamos a casa da avó.", datetime(2017, 12, 25)),
    ("Na consoada vamos ter bacalhau.", datetime(2017, 12, 24)),
    ("Este Natal nunca mais chega!", datetime(2017, 12, 25)),
    ("No Natal de 2018 nunca vou esquecer a cara dela.", datetime(2018, 12, 25)),
    ("O bacalhau nunca falta na consoada deste ano.", datetime(2017, 12, 24)),
    ("Sempre que chega o Natal, a casa enche-se de gente.", datetime(2017, 12, 25)),
    ("Para o Natal quero sempre meias novas.", datetime(2017, 12, 25)),
    ("Prometo que no Natal nunca mais me atraso.", datetime(2017, 12, 25)),
    ("No Natal nunca mais como bacalhau.", datetime(2017, 12, 25)),
    ("Na consoada nunca mais falto.", datetime(2017, 12, 24)),
    ("Sempre na véspera de Natal, às 20h, jantamos.", datetime(2017, 12, 24, 20)),
]


@pytest.mark.parametrize("text,when", KEPT)
def test_dated_holiday_kept(text, when):
    assert start(text) == ad(when)
