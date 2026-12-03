"""A German clock followed by a day part keeps its minutes and takes the day
part's half of the day: "um Viertel vor sechs am Abend" is 17:45.

Anchor: Tuesday 2017-06-27 13:04.  "halb sieben" is 6:30 (half toward seven).
"""
import pytest

from ._corpus import parse

# (text, hour, minute)
_ROWS = [
    ("heute um Viertel vor sechs am Abend", 17, 45),
    ("um Viertel nach sechs am Abend", 18, 15),
    ("um zehn nach sechs am Abend", 18, 10),
    ("um zehn vor sechs am Abend", 17, 50),
    ("um sechs am Abend", 18, 0),
    ("um halb sieben am Abend", 18, 30),
]


@pytest.mark.parametrize("text,hour,minute", _ROWS)
def test_clock_keeps_minutes_and_takes_the_day_part(text, hour, minute):
    r = parse(text)
    assert r is not None, text
    s = r[0].start
    assert (s.year, s.month, s.day, s.hour, s.minute) == (2017, 6, 27, hour, minute)
    assert r[1] == ""


@pytest.mark.parametrize("text,hour,minute", [
    ("um sechs abends", 18, 0),
    ("um Viertel vor sechs", 17, 45),
])
def test_plain_clocks_unchanged(text, hour, minute):
    s = parse(text)[0].start
    assert (s.day, s.hour, s.minute) == (27, hour, minute)
