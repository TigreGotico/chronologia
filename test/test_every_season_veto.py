"""A bare season directly after an "every" word names no single date.

"ogni inverno" and "cada estiu" repeat each year.  Meteorological seasons
of the northern hemisphere start on 1 March, 1 June, 1 September and
1 December; the anchor is Tuesday 2017-06-27, so the next summer starts on
2017-06-01 and the next winter on 2017-12-01.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
SUMMER = date(2017, 6, 1)


def day(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    if got is None:
        return None
    s = got.span.start
    return date(s.year, s.month, s.day)


@pytest.mark.parametrize("lang,text", [
    ("it", "Mia nonna sforna biscotti alla cannella ogni inverno."),
    ("oc", "Ma grand nos daissava culhir las pomas cada estiu."),
    ("sq", "Pemët e mollës japin fruta të ëmbla çdo verë."),
    ("de", "Die alten Apfelbäume tragen jeden Herbst viele Früchte."),
    ("en", "My grandmother bakes cinnamon cookies every winter."),
])
def test_every_season_names_no_date(lang, text):
    assert day(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("it", "Ogni inverno 2018 andiamo in montagna.", date(2018, 12, 1)),
    ("fr", "Chaque été 2019 sera différent.", date(2019, 6, 1)),
    ("en", "Every summer of 2018 we went north.", date(2018, 6, 1)),
    ("it", "Siamo tutti in estate al mare.", SUMMER),
    ("it", "Tutti in estate andiamo al mare.", SUMMER),
    ("pt", "Todos no verão vamos à praia.", SUMMER),
    ("pt", "Passámos toda a primavera em Lisboa.", date(2017, 3, 1)),
    ("fr", "Tous en été partent en vacances.", SUMMER),
    ("de", "Alle im Sommer fahren weg.", SUMMER),
    ("ca", "Tots a l'estiu anem a la platja.", SUMMER),
    ("nl", "Elk jaar, in de zomer gaan we weg.", SUMMER),
    ("it", "Ne vedo ogni giorno.\nInverno arriva presto.", date(2017, 12, 1)),
    ("fr", "Il en a pris chaque.\nÉté prochain on verra.", date(2018, 6, 1)),
    ("fr", "EN ÉTÉ NOUS PARTONS.", SUMMER),
    ("pt", "Ele disse isso mesmo, e no verão vamos à praia.", SUMMER),
    ("it", "Anche lui lo sa: in estate andiamo al mare.", SUMMER),
    ("nl", "Zelfs hij weet het, in de zomer gaan we weg.", SUMMER),
    ("pt", "Foi mesmo assim; no verão vamos viajar.", SUMMER),
    ("fr", "Il a dit la même chose, puis en été nous partons.", SUMMER),
    ("it", "Ci vediamo anche in estate.", SUMMER),
    ("fr", "On ira quand même en été.", SUMMER),
    ("fr", "On partira tout de même en été.", SUMMER),
    ("pt", "Vamos mesmo no verão.", SUMMER),
])
def test_season_without_every_keeps_its_date(lang, text, want):
    assert day(text, lang) == want


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="TigreGotico/chronologia#1657: concessive season")
@pytest.mark.parametrize("lang,text", [
    ("fr", "L'odeur de la cannelle me rappelle mon enfance, même en plein été."),
    ("nl", "Ik krijg meteen dat warme kerstgevoel, zelfs midden in de zomer."),
])
def test_concessive_season_names_no_date(lang, text):
    assert day(text, lang) is None
