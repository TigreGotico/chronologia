"""A day or a part of the day that opens the clause times the clock later in it.

"Ce soir, on se retrouve à 21 heures" names 21:00 this evening: the clause
words between the two readings do not break them apart.  A conjunction
between them ("lundi je travaille et à 10 heures je dors") still does, and so
does a clause opener ("qu'"), and a bare count of hours is a length, not a
clock ("demain je dors 8 heures").
Gold is calendar arithmetic on the anchor (Tuesday 2017-06-27 13:04).
"""
from datetime import datetime

import pytest

from ._corpus import ANCHOR, parse, span, start

TODAY = ANCHOR.date()


@pytest.mark.parametrize("text, hour, minute", [
    ("Ce soir, on se retrouve devant la gare à 21 heures.", 21, 0),
    ("Ce soir, la piscine ferme à 22 heures.", 22, 0),
    ("Aujourd'hui le facteur est passé à neuf heures et quart du matin.", 9, 15),
    ("Ce matin, la réunion a commencé à huit heures et quart.", 8, 15),
])
def test_fronted_today_times_the_clock(text, hour, minute):
    got = start(text)
    assert (got.year, got.month, got.day, got.hour, got.minute) == (
        TODAY.year, TODAY.month, TODAY.day, hour, minute)


def test_fronted_tomorrow_times_the_clock():
    got = start("Demain, le train part à huit heures et demie.")
    assert (got.month, got.day, got.hour, got.minute) == (6, 28, 8, 30)


def test_fronted_pair_keeps_the_clause_words():
    assert parse("Ce soir, on se retrouve à 21 heures.").remainder == (
        "on se retrouve")


def test_a_conjunction_keeps_the_day_alone():
    # the next Monday after Tuesday 2017-06-27 is 2017-07-03
    got = start("Lundi je travaille et à 10 heures je dors.")
    assert (got.month, got.day, got.hour) == (7, 3, 0)


# Monday 2026-11-30 10:00: "demain" is 2026-12-01, "lundi" is the anchor day,
# and "ce soir" is the soir band of 2026-11-30, from 18:00.
MONDAY = datetime(2026, 11, 30, 10, 0)


@pytest.mark.parametrize("text, day, hour", [
    ("Demain je dors 8 heures.", 1, 0),
    ("Demain il faut attendre 3 heures.", 1, 0),
    ("Ce soir j'ai travaillé 3 heures.", 30, 18),
    ("Lundi le trajet dure 2 heures.", 30, 0),
    ("Lundi il a dit qu'à 3 heures il partait.", 30, 0),
])
def test_a_length_or_another_clause_is_no_clock(text, day, hour):
    got = span(text, MONDAY).start
    assert (got.day, got.hour, got.minute) == (day, hour, 0)
