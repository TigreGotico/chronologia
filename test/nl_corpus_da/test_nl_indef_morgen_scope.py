# -*- coding: utf-8 -*-
"""Danish "en morgen" removes only its own words from the reading.

Anchor Tue 2017-06-27 13:04: tomorrow is 2017-06-28.
"""
from datetime import datetime

import pytest

from ._corpus import nomatch, start

DATED = [
    ("En morgen kom han. Den 3. marts 2018 rejste han.", datetime(2018, 3, 3)),
    ("En morgen kom han, og i morgen kommer han igen.", datetime(2017, 6, 28)),
]


@pytest.mark.parametrize("text,gold", DATED)
def test_date_beside_indefinite_morning_is_kept(text, gold):
    assert start(text) == gold


@pytest.mark.parametrize("text", ["En morgen kom han.", "Han kom en morgen i januar.",
                                  "En aften klokken otte ringede telefonen."])
def test_indefinite_morning_alone_names_no_date(text):
    nomatch(text)
