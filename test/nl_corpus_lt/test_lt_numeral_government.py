"""Numeral government: the counted noun's form is chosen by the numeral.

Lithuanian keys the counted noun off the numeral's LAST digit rather than its
magnitude.  A numeral ending in 1 (but not 11) takes the singular, one ending
in 2-9 (but not 12-19) the plural, and one ending in 0 or falling in 11-19 the
genitive plural: 21 diena, 25 dienos, 20 dienų, 111 dienų.

The forms of the nouns: en.wiktionary.org, declension tables of diena, savaitė
and minutė.
"""
from datetime import timedelta

import pytest

from ._corpus import ANCHOR, ad, start


@pytest.mark.parametrize("n,noun", [
    (1, "dieną"), (2, "dienas"), (3, "dienas"), (9, "dienas"),
    (10, "dienų"), (11, "dienų"), (12, "dienų"), (19, "dienų"),
    (20, "dienų"), (21, "dieną"), (22, "dienas"), (30, "dienų"),
    (31, "dieną"),
])
def test_days_ago_across_the_government_classes(n, noun):
    assert start(f"prieš {n} {noun}") == ad(ANCHOR - timedelta(days=n))


@pytest.mark.parametrize("n,noun", [
    (1, "savaitę"), (2, "savaites"), (5, "savaites"), (11, "savaičių"),
    (20, "savaičių"), (21, "savaitę"),
])
def test_weeks_ago_across_the_government_classes(n, noun):
    assert start(f"prieš {n} {noun}") == ad(ANCHOR - timedelta(weeks=n))


@pytest.mark.parametrize("n,noun", [
    (2, "minutes"), (3, "minutes"), (11, "minučių"), (20, "minučių"),
    (25, "minutes"), (45, "minutes"),
])
def test_minutes_ago_across_the_government_classes(n, noun):
    assert start(f"prieš {n} {noun}") == ad(ANCHOR - timedelta(minutes=n))


@pytest.mark.parametrize("phrase,n", [
    ("prieš vieną dieną", 1),
    ("prieš dvi dienas", 2),
    ("prieš vienuolika dienų", 11),
    ("prieš dvidešimt vieną dieną", 21),
    ("prieš dvidešimt dvi dienas", 22),
    ("prieš trisdešimt vieną dieną", 31),
])
def test_spelled_numeral_governs_its_noun(phrase, n):
    assert start(phrase) == ad(ANCHOR - timedelta(days=n))
