# -*- coding: utf-8 -*-
"""Kabyle "yiwet n tṣebḥit" removes only its own words from the reading.

Anchor Tue 2017-06-27 13:04: azekka (tomorrow) is 2017-06-28.
"""
from datetime import datetime

from ._corpus import nomatch, start


def test_tomorrow_beside_indefinite_morning_is_kept():
    text = "Yiwet n tṣebḥit n tegrest, yemma tekker-d, azekka ad d-yas."
    assert start(text) == datetime(2017, 6, 28)


def test_indefinite_morning_alone_names_no_date():
    nomatch("Yiwet n tṣebḥit n tegrest, yemma tekker-d.")
