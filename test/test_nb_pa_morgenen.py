"""Bokmål "på morgenen" names the morning, with and without a clock.

Each expected time is computed by hand from the anchor, Tuesday 27 June 2017 at
13:04.  The morning is 06:00 to 10:00 (CLDR, locale no).
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text,start,end,left", [
    ("klokken 0 på morgenen", (28, 0, 0), (28, 0, 1), ""),
    ("Flyet går klokken 0 på morgenen.", (28, 0, 0), (28, 0, 1), "Flyet går"),
    ("klokken 0:30 på morgenen", (28, 0, 30), (28, 0, 31), ""),
    ("klokken 7 på morgenen", (28, 7, 0), (28, 7, 1), ""),
    ("Møtet er på fredag klokken 7 på morgenen.", (30, 7, 0), (30, 7, 1),
     "Møtet er"),
    ("Vi drar klokken 5 tidlig på morgenen.", (28, 5, 0), (28, 5, 1),
     "Vi drar"),
    ("halv åtte på morgenen", (28, 7, 30), (28, 7, 31), ""),
    ("Ring meg på fredag på morgenen.", (30, 6, 0), (30, 10, 0), "Ring meg"),
    ("i morgen på morgenen", (28, 6, 0), (28, 10, 0), ""),
    ("på morgenen", (27, 6, 0), (27, 10, 0), ""),
])
def test_pa_morgenen(text, start, end, left):
    found = extract_timespan(text, "nb", ANCHOR)
    assert found.span.start_datetime == datetime(2017, 6, *start)
    assert found.span.end_datetime == datetime(2017, 6, *end)
    assert found.remainder == left


def test_an_hour_after_noon_is_no_morning():
    assert extract_timespan("klokken 14 på morgenen", "nb", ANCHOR) is None
