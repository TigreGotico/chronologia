"""A season after "of" and a determined noun modifies the noun: "concert d'été".

The phrase names a kind of event, not a time.  The anchor is Tuesday
2017-06-27 13:04: "in five days" is 2017-07-02, "tomorrow" is 2017-06-28,
and meteorological summer starts on 2017-06-01.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def day(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    if got is None:
        return None
    s = got.span.start
    return date(s.year, s.month, s.day)


@pytest.mark.parametrize("lang,text", [
    ("fr", "Notre chorale donnera son concert d'été."),
    ("fr", "La chorale prépare un concert d'été"),
    ("it", "Per chi fa il cameriere d'estate, la giornata lavorativa "
           "sembra non finire mai."),
    ("it", "Il lavoro d'estate."),
    ("pt", "O concerto de verão."),
    ("pt", "O meu concerto de verão."),
])
def test_modifier_season_names_no_date(lang, text):
    assert day(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("fr", "Notre chorale donnera son concert d'été dans cinq jours, "
           "alors il faut absolument répéter le dernier morceau.",
     date(2017, 7, 2)),
    ("fr", "Les soldes d'été commencent le 28 juin.", date(2017, 6, 28)),
    ("fr", "Les vacances d'été commencent demain.", date(2017, 6, 28)),
    ("it", "Il concerto d'estate è tra tre giorni.", date(2017, 6, 30)),
    ("pt", "O concerto de verão é daqui a cinco dias.", date(2017, 7, 2)),
    ("it", "Un cameriere d'estate nel 2018.", date(2018, 1, 1)),
])
def test_modifier_season_gives_way_to_the_other_reading(lang, text, want):
    assert day(text, lang) == want


@pytest.mark.parametrize("lang,text,want", [
    ("fr", "L'été prochain nous partirons.", date(2018, 6, 1)),
    ("fr", "Cet été il fera chaud.", date(2017, 6, 1)),
    ("fr", "Nous partons en été.", date(2017, 6, 1)),
    ("fr", "Le festival d'été 2018 sera superbe.", date(2018, 6, 1)),
    ("fr", "Fin d'été.", date(2017, 8, 1)),
    ("fr", "Début d'été.", date(2017, 6, 1)),
    ("fr", "L'été.", date(2017, 6, 1)),
    ("fr", "En été, le concert d'été aura lieu.", date(2017, 6, 1)),
    ("it", "Dall'estate scorsa non ci vediamo.", date(2016, 6, 1)),
    ("it", "In estate si va al mare.", date(2017, 6, 1)),
    ("it", "Ci vediamo d'estate.", date(2017, 6, 1)),
    ("it", "Il festival d'estate 2018.", date(2018, 6, 1)),
    ("pt", "No verão vamos à praia.", date(2017, 6, 1)),
    ("pt", "Fim do verão.", date(2017, 8, 1)),
    ("pt", "O festival de verão 2018 é bom.", date(2018, 6, 1)),
    ("en", "The summer concert is in five days.", date(2017, 6, 1)),
])
def test_other_season_readings_stay(lang, text, want):
    assert day(text, lang) == want
