"""Marwari (mwr) corpus: clock times.

Gold comes from ``datetime`` arithmetic on the anchor, never from the parser.
Every surface is cited in the ``.voc`` file that ships it.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)  # a Tuesday


def start(text):
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s = r.span.start
    return datetime(s.year, s.month, s.day, s.hour, s.minute)


@pytest.mark.parametrize("text, gold", [
    ("15:30", ANCHOR.replace(hour=15, minute=30)),
    ("१५:३०", ANCHOR.replace(hour=15, minute=30)),
    ("4:30 सांम", ANCHOR.replace(hour=16, minute=30)),
    ("9:15 सबेरे", datetime(2017, 6, 28, 9, 15)),
    ("4 बज्या", ANCHOR.replace(hour=16, minute=0)),
    ("४ वज्या", ANCHOR.replace(hour=16, minute=0)),
    ("आज 9 बज्या", ANCHOR.replace(hour=21, minute=0)),
    ("9 बज्या सांम", ANCHOR.replace(hour=21, minute=0)),
    ("8 बज्या सबेरे", datetime(2017, 6, 28, 8, 0)),
    ("च्यार बज्या", ANCHOR.replace(hour=16, minute=0)),
    ("आज रात इग्यारै वज्या", ANCHOR.replace(hour=23, minute=0)),
    ("आज दोपारां पांच वज्या", ANCHOR.replace(hour=17, minute=0)),
    ("आज सांझ रा सात वज्या", ANCHOR.replace(hour=19, minute=0)),
    ("आज सिंझ्या सात वज्या", ANCHOR.replace(hour=19, minute=0)),
    ("आज दिनूगै साढै आठ वज्या", ANCHOR.replace(hour=8, minute=30)),
    ("आज रात सवा नव वज्या", ANCHOR.replace(hour=21, minute=15)),
])
def test_reads_clock(text, gold):
    assert start(text) == gold
