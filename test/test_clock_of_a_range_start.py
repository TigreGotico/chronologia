"""The "at" of a range's start is also a "to" word: "du 5 juin à 9h au 6 juin à
12h" goes from 5 June at 09:00 to 6 June at 12:00.

The values are worked out by hand from Monday 1 June 2026: 5 June is the Friday
and 6 June the Saturday of that week.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 1)


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("lang,text,start,end", [
    ("fr", "du 5 juin à 9h au 6 juin à 12h", _june(5, 9), _june(6, 12, 1)),
    ("fr", "du 5 juin à 9h30 au 6 juin à 12h30", _june(5, 9, 30), _june(6, 12, 31)),
    ("fr", "du 5 juin à 9h jusqu'au 8 juin à 18h", _june(5, 9), _june(8, 18, 1)),
    ("fr", "de demain à 9h jusqu'au 6 juin à 18h", _june(2, 9), _june(6, 18, 1)),
    ("fr", "du 5 juin à 9 heures et demie au 6 juin à midi",
     _june(5, 9, 30), _june(6, 12, 1)),
    ("fr", "du 5 juin à 9h au 1er juillet",
     _june(5, 9), datetime(2026, 7, 2)),
    ("es", "del 5 de junio a las 9 al 6 de junio a las 12",
     _june(5, 9), _june(6, 12, 1)),
    ("es", "del viernes a las 9 al sábado a las 12", _june(5, 9), _june(6, 12, 1)),
    ("es", "desde mañana a las 9 hasta el 6 de junio a las 18",
     _june(2, 9), _june(6, 18, 1)),
    ("es", "del 5 de junio a las 9 de la noche al 6 de junio a las 12",
     _june(5, 21), _june(6, 12, 1)),
    ("es", "desde mañana a las 9 hasta las 18", _june(2, 9), _june(2, 18, 1)),
    ("gl", "desde mañá ás 9 ata o 6 de xuño ás 18", _june(2, 9), _june(6, 18, 1)),
    ("fr", "du vendredi 5 juin à 9h au samedi 6 juin à 12h",
     _june(5, 9), _june(6, 12, 1)),
    ("fr", "du 5 juin 2026 à 9h au 6 juin 2026 à 12h",
     _june(5, 9), _june(6, 12, 1)),
    ("ca", "del 5 de juny a les 9 al 6 de juny a les 12",
     _june(5, 9), _june(6, 12, 1)),
    ("ca", "des de demà a les 9 fins al 6 de juny a les 18",
     _june(2, 9), _june(6, 18, 1)),
    ("ro", "de mâine la ora 9 până pe 6 iunie la ora 18",
     _june(2, 9), _june(6, 18, 1)),
    ("pt", "de 5 de junho às 9h a 6 de junho às 12h", _june(5, 9), _june(6, 12, 1)),
    ("it", "dal 5 giugno alle ore 9 al 6 giugno alle ore 12",
     _june(5, 9), _june(6, 12, 1)),
])
def test_the_start_keeps_its_clock(lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    # words between the clock and the next "to": the appointment moves
    ("fr", "la réunion du 5 juin à 9h est reportée au 7 juin à 18h",
     _june(5, 9), _june(5, 9, 1)),
    ("fr", "réunion vendredi à 14h et retour au 7 juin à 18h", _june(5, 14), _june(5, 14, 1)),
    ("es", "la reunión del 5 de junio a las 9 se pasa al 7 de junio a las 18",
     _june(5, 9), _june(5, 9, 1)),
    # no second "to" word
    ("fr", "le vol de Paris à Lyon demain à 9h", _june(2, 9), _june(2, 9, 1)),
    # the next "to" word opens a place
    ("fr", "La fête est samedi à 20h au 8 rue des Lilas",
     _june(6, 20), _june(6, 20, 1)),
    ("fr", "On se retrouve demain à 9h au 2 place de la Mairie",
     _june(2, 9), _june(2, 9, 1)),
    ("fr", "rendez-vous demain à 9h au 12 rue Victor Hugo",
     _june(2, 9), _june(2, 9, 1)),
    ("fr", "Rendez-vous vendredi à 14h au 25 avenue Foch.",
     _june(5, 14), _june(5, 14, 1)),
    ("fr", "Réunion lundi à 10h au 4e étage.", _june(1, 10), _june(1, 10, 1)),
    ("fr", "J'arrive demain à 9h au quai 3", _june(2, 9), _june(2, 9, 1)),
    ("it", "La festa è sabato alle 20 al 3 piano",
     _june(6, 20), _june(6, 20, 1)),
    ("it", "Riunione lunedì alle 10 al 4 piano.", _june(1, 10), _june(1, 10, 1)),
    ("it", "il 5 giugno alle 9:30 al 6 piano", _june(5, 9, 30), _june(5, 9, 31)),
    ("it", "Ci vediamo venerdì alle 15 al 12 via Maggio", _june(5, 15), _june(5, 15, 1)),
    ("it", "Cena il 5 giugno alle 20 al 7 piazza Maggio", _june(5), _june(6)),
    ("fr", "Rendez-vous vendredi à 9h au 12 rue Avril", _june(5, 9), _june(5, 9, 1)),
    # two events
    ("fr", "Demain à 9h au bureau, à 18h au gymnase", _june(2, 9), _june(2, 9, 1)),
    ("fr", "Vendredi à 9h au bureau à 11h au parc", _june(5, 9), _june(5, 9, 1)),
    ("fr", "Dentiste vendredi à 9h au centre, puis à 14h au stade",
     _june(5, 9), _june(5, 9, 1)),
    ("fr", "demain à 9h au 5 rue de Paris à 18h", _june(2, 9), _june(2, 9, 1)),
    ("it", "Domani alle 9 al lavoro, alle 18 al parco", _june(2, 9), _june(2, 9, 1)),
    ("it", "venerdì alle 9 al ristorante alle 12 al cinema", _june(5, 9), _june(5, 9, 1)),
    # the clock of the start is given up, the day of the end is not (#1970)
    ("it", "La mostra è aperta da domani alle 9 a venerdì alle 18.",
     _june(2), _june(5, 18, 1)),
    ("it", "da oggi alle 9 a sabato alle 18", _june(1), _june(6, 18, 1)),
    ("es", "del 5 de junio al 7 de junio", _june(5), _june(8)),
])
def test_a_to_word_that_opens_no_clock_of_the_start(lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,starts", [
    ("it", "venerdì alle 9 al ristorante alle 12 al cinema",
     [_june(5, 9), _june(1, 12)]),
    ("fr", "demain à 9h au 5 rue de Paris à 18h", [_june(2, 9), _june(1, 18)]),
])
def test_two_events_stay_two_readings(lang, text, starts):
    found = extract_timespans(text, lang, datetime(2026, 6, 1, 8, 4))
    assert [m.span.start_datetime for m in found] == starts


@pytest.mark.xfail(strict=True, reason="#1970")
@pytest.mark.parametrize("lang,text,end", [
    ("it", "da domani alle 9 a venerdì alle 18", _june(5, 18, 1)),
    ("ca", "de demà a les 9 a divendres a les 18", _june(5, 18, 1)),
    ("es", "de mañana a las 9 a pasado mañana a las 11", _june(3, 11, 1)),
])
def test_a_named_day_with_a_clock_to_a_day_with_a_clock(lang, text, end):
    assert _read(text, lang)[:2] == (_june(2, 9), end)
