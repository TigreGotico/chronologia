"""Marwari (mwr) corpus: month dates.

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
    ("5 जुलाई", datetime(2017, 7, 5)),
    ("५ जुलाई २०१८", datetime(2018, 7, 5)),
    ("20 सितम्बर", datetime(2017, 9, 20)),
    ("3 फरवरी", datetime(2018, 2, 3)),
    ("पच्चीस अगस्त", datetime(2017, 8, 25)),
])
def test_reads_date(text, gold):
    assert start(text) == gold
