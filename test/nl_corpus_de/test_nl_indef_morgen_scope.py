# -*- coding: utf-8 -*-
"""German "eines Morgens" removes only its own words from the reading.

The phrase names no date, but a date that stands elsewhere in the text keeps
its reading.  Anchor Tue 2017-06-27 13:04: tomorrow is 2017-06-28.
"""
from datetime import datetime

import pytest

from ._corpus import nomatch, start

DATED = [
    ("Eines Morgens am 3. März 2018 kam er.", datetime(2018, 3, 3)),
    ("Er kam eines Morgens. Am 3. März 2018 reiste er ab.", datetime(2018, 3, 3)),
    ("Eines Morgens kam er, und morgen kommt er wieder.", datetime(2017, 6, 28)),
    ("Eines Abends am 5. Mai 2019 sang sie.", datetime(2019, 5, 5)),
    ("Sie kam am 3. März 2018 eines Morgens.", datetime(2018, 3, 3)),
]


@pytest.mark.parametrize("text,gold", DATED)
def test_date_beside_indefinite_morning_is_kept(text, gold):
    assert start(text) == gold


NO_DATE = [
    "Eines Morgens kam er.",
    "Eines Morgens im späten Herbst stand ein fremder Hund vor unserer Tür.",
    "An einem kalten Morgen im Januar stand ein Hund vor der Tür.",
]


@pytest.mark.parametrize("text", NO_DATE)
def test_indefinite_morning_alone_names_no_date(text):
    nomatch(text)
