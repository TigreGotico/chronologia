"""A day and a month right after a place noun may be a place name.

"avenida 25 de abril" is a street, "calle 2 de mayo" a street, "rue du 4
septembre" a street.  The date stays a reading and carries
``Reason.LOCATION_NAME``; ``refuse`` drops it.  The anchor is Tuesday
2017-06-27, so a bare 25 April or 2 May next falls in 2018.  Every expected
day is the calendar date the sentence writes.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_candidates, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
PLACE = frozenset({Reason.LOCATION_NAME})

NAMES = [
    ("pt", "Moro na avenida 25 de abril.", (2018, 4, 25)),
    ("pt", "Moro na rua 1 de maio.", (2018, 5, 1)),
    ("pt", "A avenida 24 de julho tem trânsito.", (2017, 7, 24)),
    ("pt", "A praça 5 de outubro fica ao centro.", (2017, 10, 5)),
    ("pt", "A praça 5 de outubro de 1910 é bonita.", (1910, 10, 5)),
    ("es", "La plaza 2 de mayo está en Madrid.", (2018, 5, 2)),
    ("es", "La calle 2 de mayo es larga.", (2018, 5, 2)),
    ("es", "Vivo en la calle 3 de abril.", (2018, 4, 3)),
    ("es", "La avenida 9 de julio es ancha.", (2017, 7, 9)),
    ("fr", "J'habite rue du 4 septembre.", (2017, 9, 4)),
    ("fr", "La place du 8 mai 1945 est fermée.", (1945, 5, 8)),
    ("it", "Abito in via 20 settembre.", (2017, 9, 20)),
    ("it", "La piazza 25 aprile è bella.", (2018, 4, 25)),
    ("it", "Il viale 4 novembre è lungo.", (2017, 11, 4)),
]

PLAIN = [
    ("pt", "Fazemos ponte de 25 de abril a 1 de maio.", (2018, 4, 25)),
    ("pt", "Na rua, a 25 de abril, houve festa.", (2018, 4, 25)),
    ("pt", "O hospital abre a 25 de abril.", (2018, 4, 25)),
    ("pt", "O largo fecha em 25 de abril.", (2018, 4, 25)),
    ("pt", "Vou ao hospital no dia 3 de junho.", (2018, 6, 3)),
    ("pt", "A reunião é na escola a 3 de junho.", (2018, 6, 3)),
    ("pt", "Vou ao parque, 3 de junho.", (2018, 6, 3)),
    ("pt", "O jardim fecha dia 10 de julho.", (2017, 7, 10)),
    ("pt", "Moro na rua Augusta e chego a 3 de junho.", (2018, 6, 3)),
    ("pt", "25 de abril", (2018, 4, 25)),
    ("es", "En la plaza el 2 de mayo hay concierto.", (2018, 5, 2)),
    ("es", "Voy al hospital el 3 de junio.", (2018, 6, 3)),
    ("es", "La calle está cerrada hasta el 3 de junio.", (2018, 6, 3)),
    ("es", "Nos vemos en el parque el 5 de julio.", (2017, 7, 5)),
    ("es", "Pasamos por el puente. 2 de mayo es fiesta.", (2018, 5, 2)),
    ("es", "2 de mayo", (2018, 5, 2)),
    ("fr", "Place libre le 8 mai.", (2018, 5, 8)),
    ("fr", "Rendez-vous place le 14 juillet.", (2017, 7, 14)),
    ("fr", "La rue est fermée le 4 septembre.", (2017, 9, 4)),
    ("fr", "Le stade ouvre le 14 juillet.", (2017, 7, 14)),
    ("fr", "8 mai 1945", (1945, 5, 8)),
    ("it", "Via libera il 25 aprile.", (2018, 4, 25)),
    ("it", "Vado in piazza il 25 aprile.", (2018, 4, 25)),
    ("it", "Il corso inizia il 3 giugno.", (2018, 6, 3)),
    ("it", "Ci vediamo in via, il 20 settembre.", (2017, 9, 20)),
    ("it", "Lo stadio apre il 4 novembre.", (2017, 11, 4)),
    ("it", "25 aprile", (2018, 4, 25)),
]


def day(result):
    s = result.span.start
    return s.year, s.month, s.day


@pytest.mark.parametrize("lang,text,expected", NAMES)
def test_place_name_keeps_the_date_and_says_why(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert day(got) == expected
    assert got.reasons == PLACE


@pytest.mark.parametrize("lang,text,expected", NAMES)
def test_place_name_is_refused_on_request(lang, text, expected):
    assert extract_timespan(text, lang, ANCHOR, refuse=PLACE) is None


@pytest.mark.parametrize("lang,text,expected", PLAIN)
def test_other_dates_have_no_reason(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert day(got) == expected
    assert got.reasons == frozenset()
    assert day(extract_timespan(text, lang, ANCHOR, refuse=PLACE)) == expected


def test_refusing_a_place_name_leaves_the_clock():
    got = extract_timespan("Moro na avenida 25 de abril às 10h.", "pt",
                           ANCHOR, refuse=PLACE)
    assert (got.span.start.hour, got.span.start.minute) == (10, 0)
    assert "abril" in got.remainder


def test_result_still_unpacks_and_compares_as_two_fields():
    got = extract_timespan("Moro na avenida 25 de abril.", "pt", ANCHOR)
    span, remainder = got
    assert remainder == "Moro na avenida"
    assert got == (span, remainder)


def test_candidate_carries_the_reason():
    top = extract_candidates("La plaza 2 de mayo está en Madrid.", "es",
                             ANCHOR)[0]
    assert top.reasons == PLACE
    assert top.confidence < 0.3


def test_reason_values():
    assert Reason.LOCATION_NAME == "location_name"
    assert Reason.HOLIDAY_NAME == "holiday_name"
