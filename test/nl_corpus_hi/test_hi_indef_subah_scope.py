# -*- coding: utf-8 -*-
"""Hindi "एक सुबह" removes only its own words from the reading.

Anchor Tue 2017-06-27 13:04: कल (tomorrow) is 2017-06-28.
"""
from datetime import datetime

import pytest

from ._corpus import nomatch, start

DATED = [
    ("एक सुबह वह आया। 3 मार्च 2018 को वह चला गया।", datetime(2018, 3, 3)),
    ("एक सुबह वह आया, और कल वह फिर आएगा।", datetime(2017, 6, 28)),
]


@pytest.mark.parametrize("text,gold", DATED)
def test_date_beside_indefinite_morning_is_kept(text, gold):
    assert start(text) == gold


@pytest.mark.parametrize("text", ["एक सुबह वह आया।", "एक शाम आठ बजे फोन बजा।"])
def test_indefinite_morning_alone_names_no_date(text):
    nomatch(text)
