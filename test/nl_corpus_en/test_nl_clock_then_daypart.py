"""A spoken clock followed by a day part keeps its minutes and takes the day
part's half of the day: "half past seven in the evening" is 19:30.

Before the fix the bare-hour reading "seven in the evening" won the overlap
with "half past seven" (the fraction was left in the remainder), and a bare
"at night" after a clock stayed in the remainder with the 12-hour reading.

Anchor: Tuesday 2017-06-27 13:04.  Gold is worked out by hand: the PM-side
day parts add 12 to a spoken hour 1 to 11; "morning" leaves it, and an hour
already past rolls to tomorrow.
"""
import pytest

from ._corpus import parse

# (text, day, hour, minute)
_ROWS = [
    ("half past seven in the evening", 27, 19, 30),
    ("ten past three in the afternoon", 27, 15, 10),
    ("quarter past ten at night", 27, 22, 15),
    ("quarter past ten in the evening", 27, 22, 15),
    ("quarter to six in the evening", 27, 17, 45),
    ("five to nine at night", 27, 20, 55),
    ("at ten at night", 27, 22, 0),
    ("twenty past nine in the morning", 28, 9, 20),
    ("half past seven at night tomorrow", 28, 19, 30),
]


@pytest.mark.parametrize("text,day,hour,minute", _ROWS)
def test_clock_keeps_minutes_and_takes_the_day_part(text, day, hour, minute):
    r = parse(text)
    assert r is not None, text
    s = r[0].start
    assert (s.year, s.month, s.day, s.hour, s.minute) == (2017, 6, day, hour, minute)
    assert r[1] == ""


# (text, hour, minute): readings that must stay as they were
_UNCHANGED = [
    ("at 7 in the evening", 19, 0),
    ("7pm", 19, 0),
    ("half past seven", 19, 30),
    ("quarter past ten", 22, 15),
    ("half past seven this evening", 19, 30),
]


@pytest.mark.parametrize("text,hour,minute", _UNCHANGED)
def test_plain_clocks_unchanged(text, hour, minute):
    s = parse(text)[0].start
    assert (s.day, s.hour, s.minute) == (27, hour, minute)
