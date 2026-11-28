# -*- coding: utf-8 -*-
"""A scene frame that an indefinite article opens names no date, and a few
date words that are also common nouns read as the noun.

"Numa manhã de inverno", "una sera d'autunno" and "op een avond in de
winter" set a scene.  "Um dia útil" with no connector before it is any
business day.  "O mar" is the sea, "hun morgen grasland" a land unit.  The
date rows beside them keep their reading.  Anchor: Tuesday 2017-06-27 13:04;
each expected value is hand arithmetic from it.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

NO_DATE = [
    ("pt-PT", "Numa tarde de verão, o meu tio ensinou-me a nadar no rio."),
    ("pt-BR", "Numa manhã gelada de inverno, meu pai acendeu a lareira."),
    ("pt-PT", "Lembro-me de uma manhã de chuva em que o avô me levou à feira."),
    ("pt-PT", "Para quem trabalha num hospital, um dia útil nunca acaba a horas."),
    ("pt-PT", "O barco do meu tio voltou do mar cheio de peixe."),
    ("pt-BR", "Os pescadores saíram para o mar antes do sol nascer."),
    ("it", "Una sera d'autunno, mio padre mi raccontò della guerra."),
    ("it", "Un mattino d'inverno la nonna mi insegnò a cucire."),
    ("nl", "Op een regenachtige avond in de winter las mijn vader ons voor."),
    ("nl", "Op een warme ochtend in juli zat mijn oom op het bankje."),
    ("nl", "Hun morgen grasland ligt naast de rivier."),
]

DATES = [
    ("pt-PT", "Ligo-te amanhã de manhã.", "2017-06-28"),
    ("pt-PT", "A encomenda chega dentro de um dia útil.", "2017-06-28"),
    ("pt-BR", "O pacote sai em um dia útil.", "2017-06-28"),
    ("pt-PT", "Entrego o relatório a 3 de mar.", "2018-03-03"),
    ("it", "Domani mattina passo da te.", "2017-06-28"),
    ("nl", "Morgen kom ik langs.", "2017-06-28"),
    ("nl", "De offerte komt binnen één werkdag.", "2017-06-28"),
    ("nl", "In november ga ik naar Rome.", "2017-11-01"),
]


@pytest.mark.parametrize("lang,text", NO_DATE)
def test_frame_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,day", DATES)
def test_date_keeps_reading(lang, text, day):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None and got.span.start.isoformat()[:10] == day
