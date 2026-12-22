# -*- coding: utf-8 -*-
"""Danish "i morgen onsdag, for ..." is tomorrow, Wednesday.

"for" after the date is the conjunction "because", not "before".  Anchor
Tue 2017-06-27 13:04: tomorrow is Wednesday 2017-06-28.
"""
from datetime import datetime

import pytest

from ._corpus import start

DATED = [
    ("Husk at tage paraplyen med i morgen onsdag, for de har lovet regn.", datetime(2017, 6, 28)),
    ("Husk at vande tomaterne i morgen onsdag, for så er jeg i sommerhuset.", datetime(2017, 6, 28)),
    ("Vi ses i overmorgen torsdag, for jeg har travlt.", datetime(2017, 6, 29)),
]


@pytest.mark.parametrize("text,gold", DATED)
def test_day_word_weekday_before_because(text, gold):
    assert start(text) == gold
