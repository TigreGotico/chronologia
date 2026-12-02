"""Marwari (mwr) corpus: आज and day offsets.

Gold comes from ``datetime`` arithmetic on the anchor, never from the parser.
Every surface is cited in the ``.voc`` file that ships it.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)  # a Tuesday
MIDNIGHT = ANCHOR.replace(hour=0, minute=0)


def start(text):
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s = r.span.start
    return datetime(s.year, s.month, s.day, s.hour, s.minute)


@pytest.mark.parametrize("text, gold", [
    ("आज", MIDNIGHT),
    ("म्हैं आज बजार जासूं", MIDNIGHT),
    ("3 दिनां में", ANCHOR + timedelta(days=3)),
    ("३ दिनां में", ANCHOR + timedelta(days=3)),
    ("2 दिन पछै", ANCHOR + timedelta(days=2)),
    ("१० दिनां पछै", ANCHOR + timedelta(days=10)),
    ("2 बरस पछै", ANCHOR.replace(year=2019)),
    ("तीन दिनां में", ANCHOR + timedelta(days=3)),
    ("दो दिन पछै", ANCHOR + timedelta(days=2)),
    ("आज सूं पांच दिनां पछै", ANCHOR + timedelta(days=5)),
])
def test_reads_relative(text, gold):
    assert start(text) == gold
