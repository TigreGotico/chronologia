"""With every reason refused, a call returns what it returned before any
rule gave a reason: a place name reads nothing, and a plain date reads its
day.

The anchor is Tuesday 2017-06-27.  Every expected day is the calendar date
the sentence writes, or the day the relative word names from the anchor; a
date already past this year falls in 2018.
"""
from datetime import datetime

import pytest

from chronologia import (Reason, extract_candidates, extract_timespan,
                         extract_timespans)

from test_place_name_reason import NAMES, PLAIN

ANCHOR = datetime(2017, 6, 27, 13, 4)
ALL = frozenset(Reason)

OWN_PLACES = [
    ("pt", "Moro na avenida 5 de outubro."),
    ("pt", "A rua 1 de dezembro é estreita."),
    ("es", "La calle 12 de octubre está cortada."),
    ("es", "La plaza 3 de mayo es grande."),
    ("fr", "J'habite rue du 11 novembre."),
    ("it", "Abito in via 2 giugno."),
    ("it", "Abito in viale 24 maggio."),
]

OWN_PLAIN = [
    ("pt", "Chego a 3 de junho.", (2018, 6, 3)),
    ("pt", "A reunião é a 15 de julho.", (2017, 7, 15)),
    ("pt", "Nasci a 12 de março de 1990.", (1990, 3, 12)),
    ("pt", "Vemo-nos amanhã.", (2017, 6, 28)),
    ("pt", "Saio na sexta-feira.", (2017, 6, 30)),
    ("pt", "Fui lá ontem.", (2017, 6, 26)),
    ("pt", "Em 1999 mudei de casa.", (1999, 1, 1)),
    ("es", "Llego el 10 de agosto.", (2017, 8, 10)),
    ("es", "Te veo el lunes.", (2017, 7, 3)),
    ("es", "La reunión es el 20 de septiembre de 2019.", (2019, 9, 20)),
    ("es", "Ayer llovió.", (2017, 6, 26)),
    ("es", "Volvemos el 25 de diciembre.", (2017, 12, 25)),
    ("fr", "Je pars le 14 juillet.", (2017, 7, 14)),
    ("fr", "Rendez-vous demain.", (2017, 6, 28)),
    ("fr", "Il est né le 3 mars 1985.", (1985, 3, 3)),
    ("fr", "Je viens jeudi.", (2017, 6, 29)),
    ("it", "Parto il 5 agosto.", (2017, 8, 5)),
    ("it", "Ci vediamo domani.", (2017, 6, 28)),
    ("it", "È nato il 7 gennaio 2000.", (2000, 1, 7)),
    ("de", "Ich komme am 3. August.", (2017, 8, 3)),
    ("de", "Wir sehen uns morgen.", (2017, 6, 28)),
    ("de", "Er ist am 1. Mai 1990 geboren.", (1990, 5, 1)),
    ("de", "Am Freitag fahre ich.", (2017, 6, 30)),
    ("de", "Gestern war es kalt.", (2017, 6, 26)),
    ("en", "I arrive on August 3rd.", (2017, 8, 3)),
    ("en", "See you tomorrow.", (2017, 6, 28)),
    ("en", "She was born on March 5, 1980.", (1980, 3, 5)),
    ("en", "We meet on Friday.", (2017, 6, 30)),
    ("en", "Yesterday it rained.", (2017, 6, 26)),
    ("en", "The deadline is 1 July 2018.", (2018, 7, 1)),
    ("nl", "Ik kom op 3 augustus.", (2017, 8, 3)),
    ("nl", "Ik kom morgen.", (2017, 6, 28)),
    ("da", "Jeg kommer den 3. august.", (2017, 8, 3)),
    ("da", "Vi ses i morgen.", (2017, 6, 28)),
]

PLACES = [(lang, text) for lang, text, _ in NAMES] + OWN_PLACES
DATES = PLAIN + OWN_PLAIN


def day(span):
    s = span.start
    return s.year, s.month, s.day


@pytest.mark.parametrize("lang,text", PLACES)
def test_refused_place_name_reads_nothing(lang, text):
    assert extract_timespan(text, lang, ANCHOR, refuse=ALL) is None
    assert extract_timespans(text, lang, ANCHOR, refuse=ALL) == []
    assert extract_candidates(text, lang, ANCHOR, refuse=ALL) == []


@pytest.mark.parametrize("lang,text", PLACES)
def test_place_name_reads_its_date_by_default(lang, text):
    assert extract_timespan(text, lang, ANCHOR).reasons == {
        Reason.LOCATION_NAME}
    assert extract_candidates(text, lang, ANCHOR)[0].reasons == {
        Reason.LOCATION_NAME}


@pytest.mark.parametrize("lang,text,expected", DATES)
def test_plain_date_reads_the_same_with_every_reason_refused(lang, text,
                                                             expected):
    got = extract_timespan(text, lang, ANCHOR, refuse=ALL)
    assert day(got.span) == expected
    assert got.reasons == frozenset()
    assert expected in [day(m.span)
                        for m in extract_timespans(text, lang, ANCHOR,
                                                   refuse=ALL)]
    assert day(extract_candidates(text, lang, ANCHOR,
                                  refuse=ALL)[0].span) == expected
