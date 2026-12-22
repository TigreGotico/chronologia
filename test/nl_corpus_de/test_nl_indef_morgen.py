# -*- coding: utf-8 -*-
"""German "einem Morgen" is "one morning" and names no date.

"Morgen" with a capital after an indefinite article is the noun "morning";
the lower-case adverb "morgen" is tomorrow.  Anchor Tue 2017-06-27 13:04:
tomorrow is 2017-06-28.
"""
from datetime import datetime

import pytest

from ._corpus import nomatch, start

NO_DATE = [
    "An einem kalten Morgen im Januar stand plötzlich ein fremder Hund vor unserer Haustür.",
    "An einem nebligen Morgen im Spätherbst beschloss meine Großmutter, das Klavier zu verkaufen.",
    "Eines Morgens im späten Herbst stand ein fremder Hund vor unserer Tür.",
    "An einem verregneten Morgen im Herbst beschloss sie, Klavier zu lernen.",
]


@pytest.mark.parametrize("text", NO_DATE)
def test_indefinite_morning_names_no_date(text):
    nomatch(text)


DATED = [
    ("Wir haben einen Termin morgen.", datetime(2017, 6, 28)),
    ("Ein Termin morgen um 9 Uhr.", datetime(2017, 6, 28, 9, 0)),
]


@pytest.mark.parametrize("text,gold", DATED)
def test_tomorrow_keeps_the_date(text, gold):
    assert start(text) == gold
