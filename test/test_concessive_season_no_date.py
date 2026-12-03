# -*- coding: utf-8 -*-
"""A season word under a concessive focus particle ("même en plein été",
"zelfs midden in de zomer", "ook al is het volop zomer") names no date.

Anchor 2017-06-27 13:04 +01:00.  Gold: summer starts on 1 June (meteorological
summer), so a season that still reads gives 2017-06-01 and one with a year or a
relative marker gives that year's 1 June.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))


def start(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return got and got.span.start.strftime("%Y-%m-%d")


@pytest.mark.parametrize("lang,text", [
    ("fr", "Chaque fois que je sens l'odeur de la cannelle, l'esprit de Noël me revient, même en plein été."),
    ("fr", "Chaque fois que j'entends un chant de Noël à la radio, même en plein été, je ne peux m'empêcher de sourire."),
    ("fr", "Même en été, je porte un manteau."),
    ("it", "Mia nonna dice sempre che il profumo dei biscotti allo zenzero le riporta subito lo spirito natalizio, anche in piena estate."),
    ("it", "Porta il cappotto anche in piena estate."),
    ("nl", "Zodra ik de geur van kaneel en sinaasappel ruik, krijg ik meteen dat warme kerstgevoel, zelfs midden in de zomer."),
    ("nl", "Zodra ik de geur van kaneel en sinaasappel ruik, krijg ik meteen dat warme kerstgevoel, ook al is het nog volop zomer."),
    ("nl", "Hij draagt een jas, zelfs in de zomer."),
    ("hi", "क्रिसमस के गीत सुनते ही मेरे मन में एक अजीब-सी गर्माहट भर जाती है, चाहे बाहर कितनी भी गर्मी क्यों न हो।"),
    ("en", "She sings carols even in summer."),
    ("es", "Lleva abrigo incluso en pleno verano."),
    ("de", "Er trägt einen Mantel, selbst mitten im Sommer."),
    ("de", "Sie singt Weihnachtslieder sogar im Sommer."),
])
def test_concessive_season_names_no_date(lang, text):
    assert start(text, lang) is None


@pytest.mark.parametrize("lang,text,date", [
    ("it", "Anche quest'estate andiamo al mare.", "2017-06-01"),
    ("it", "Anche l'estate prossima andiamo al mare.", "2018-06-01"),
    ("nl", "Zelfs deze zomer gaan we weg.", "2017-06-01"),
    ("nl", "Zelfs volgende zomer gaan we weg.", "2018-06-01"),
    ("nl", "Zelfs in de zomer van 2018 regende het.", "2018-06-01"),
    ("fr", "Même l'été prochain, nous partons.", "2018-06-01"),
    ("fr", "Même cet été nous partons.", "2017-06-01"),
    ("en", "Even this summer we go.", "2017-06-01"),
    ("en", "Even in summer 2019 it rained.", "2019-06-01"),
    ("pt", "Mesmo no verão de 2018 choveu.", "2018-06-01"),
    ("es", "Incluso este verano viajamos.", "2017-06-01"),
    ("de", "Selbst im Sommer 2019 regnete es.", "2019-06-01"),
    ("de", "Selbst diesen Sommer reisen wir.", "2017-06-01"),
    ("nl", "Ook al is het morgen koud, we gaan.", "2017-06-28"),
    ("it", "Anche domani andiamo al mare.", "2017-06-28"),
])
def test_season_with_year_or_marker_or_other_date_keeps_reading(lang, text, date):
    assert start(text, lang) == date


@pytest.mark.parametrize("lang,text", [
    ("fr", "On ira quand même en été."),
    ("fr", "On partira tout de même en été."),
    ("pt", "Vamos mesmo no verão."),
    ("it", "Ci vediamo anche in estate."),
    ("it", "Anche lui lo sa: in estate andiamo al mare."),
    ("nl", "Zelfs hij weet het, in de zomer gaan we weg."),
    ("nl", "Ook al is het koud\nin de zomer gaan we weg."),
])
def test_season_without_adjacent_concessive_particle_keeps_reading(lang, text):
    assert start(text, lang) == "2017-06-01"
