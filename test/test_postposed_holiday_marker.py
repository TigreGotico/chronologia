"""A marker after the holiday, and a copula that dates the holiday (#1866, #1867).

Anchor Tuesday 2017-06-27 13:04.  By the calendar: the last Christmas is
2016-12-25, the next 2017-12-25; Easter Sunday 2017 is 16 April (past) and
Easter Sunday 2018 is 1 April.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _day(text, lang):
    return extract_timespan(text, lang, ANCHOR).span.start.datetime().date()


@pytest.mark.parametrize("lang,text,expected", [
    ("pt-PT", "No Natal passado fomos ao Porto.", date(2016, 12, 25)),
    ("pt-PT", "O Natal passado foi frio.", date(2016, 12, 25)),
    ("pt-PT", "A Páscoa passada foi fria.", date(2017, 4, 16)),
    ("fr", "Noël dernier", date(2016, 12, 25)),
    ("fr", "à Noël passé", date(2016, 12, 25)),
    ("fr", "Pâques prochaines", date(2018, 4, 1)),
    ("ro", "de Crăciun trecut", date(2016, 12, 25)),
    ("pt-PT", "no Natal este ano", date(2017, 12, 25)),
    ("pt-PT", "A consoada é amanhã.", date(2017, 6, 28)),
    ("pt-PT", "a consoada é hoje", date(2017, 6, 27)),
    ("pt-PT", "a consoada foi ontem", date(2017, 6, 26)),
    ("pt-PT", "a páscoa é depois de amanhã", date(2017, 6, 29)),
    ("pt-PT", "no Natal é hoje hábito", date(2017, 12, 25)),
])
def test_holiday_reading(lang, text, expected):
    assert _day(text, lang) == expected


def test_year_after_a_holiday_keeps_the_remainder_empty():
    assert extract_timespan("no Natal este ano", "pt", ANCHOR).remainder == ""


def test_unaccented_passe_is_the_verb():
    # "passe" without the accent is a form of "passer", not "passé"
    assert _day("Le film passe dimanche soir.", "fr") == date(2017, 7, 2)
