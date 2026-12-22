"""A range that opens with the article-like hour one (#1777).

A bare range hour reads in the morning, as "das duas às três" does, so one
o'clock to three o'clock is 01:00 up to 03:01, and one to two 01:00 to 02:01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 9, 4)


@pytest.mark.parametrize("lang,text,end", [
    ("pt", "da uma às três", (3, 1)),
    ("pt", "de uma às três", (3, 1)),
    ("it", "dall'una alle tre", (3, 1)),
    ("ca", "d'una a dues", (2, 1)),
    ("oc", "d'una a doas", (2, 1)),
])
def test_range_keeps_its_start(lang, text, end):
    got = extract_timespan(text, lang, ANCHOR)
    start = got.span.start.datetime()
    stop = got.span.end.datetime()
    assert (start.hour, start.minute) == (1, 0)
    assert (stop.hour, stop.minute) == end
    assert stop.date() == start.date()
    assert got.remainder == ""
