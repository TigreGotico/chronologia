# -*- coding: utf-8 -*-
"""A clock followed by a night word keeps an hour that lies inside the night.

"at 3 at night" is 03:00 of the coming night, not 15:00: the night band
holds the hours 1 to 5 as themselves.  The day part shifts a bare hour by
twelve only when the hour lies outside the band.  Every instant is calendar
arithmetic on the anchor (Tuesday 2017-06-27 13:04).
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

TUE = datetime(2017, 6, 27, 13, 4)

CASES = [
    ("en", "at 3 at night", datetime(2017, 6, 28, 3, 0)),
    ("en", "at 1 at night", datetime(2017, 6, 28, 1, 0)),
    ("en", "at 5 at night", datetime(2017, 6, 28, 5, 0)),
    ("en", "at 3 in the night", datetime(2017, 6, 28, 3, 0)),
    # outside the band the shift stays
    ("en", "at 9 at night", datetime(2017, 6, 27, 21, 0)),
    ("en", "at 11 at night", datetime(2017, 6, 27, 23, 0)),
    ("en", "at 3 in the afternoon", datetime(2017, 6, 27, 15, 0)),
    ("en", "at 7 in the evening", datetime(2017, 6, 27, 19, 0)),
    ("en", "at 12 at night", datetime(2017, 6, 28, 0, 0)),
    ("en", "half past seven at night", datetime(2017, 6, 27, 19, 30)),
    ("en", "quarter past ten at night", datetime(2017, 6, 27, 22, 15)),
    ("en", "on Friday at 9 at night", datetime(2017, 6, 30, 21, 0)),
]


@pytest.mark.parametrize("lang,text,expected", CASES)
def test_clock_then_night_word(lang, text, expected):
    r = extract_timespan(text, lang, TUE)
    assert r.span.start_datetime == expected
    assert r.remainder == ""
