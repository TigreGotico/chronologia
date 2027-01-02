"""de: "um eine <music noun>" counts steps, it is not the clock hour 1.

Anchor Tuesday 2017-06-27 13:04.  Hour readings are worked out by hand.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "Die Melodie steigt nur um eine kleine Sekunde, was dem Lied etwas Unruhiges verleiht",
    "Die Melodie steigt an dieser Stelle nur um eine kleine Sekunde",
    "Die Stimme steigt um eine Terz",
    "Der Weg steigt um eine Stufe",
    "Der Ton steigt um eine große Terz",
])
def test_interval_is_not_a_clock(text):
    assert extract_timespan(text, "de", ANCHOR) is None


@pytest.mark.parametrize("text, hour, minute", [
    ("um eins", 1, 0),
    ("um ein Uhr", 1, 0),
    ("Der Zug fährt um eins ab", 1, 0),
    ("Um eins kommt die Terz", 1, 0),
    ("um acht Uhr dreißig", 8, 30),
    ("Um fünf kleine Kinder abholen.", 17, 0),
    ("Um vier kleine Runde im Park.", 16, 0),
])
def test_clock_hour_stays(text, hour, minute):
    s = extract_timespan(text, "de", ANCHOR).span.start
    assert (s.hour, s.minute) == (hour, minute)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2674")
def test_a_measure_behind_um_is_no_clock():
    s = extract_timespan("Um drei Sekunden schneller als gestern", "de", ANCHOR).span.start
    assert (s.hour, s.minute) == (0, 0)
