"""fy: a postposed daypart adverb moves a 12-hour clock reading.

"middeis" (afternoon) and "jûns" (evening) add twelve, "moarns" (morning)
keeps the hour, and "nachts" (night) crosses midnight: hours 1..5 stay AM,
6..11 go PM, twelve is midnight.  Gold is hand-derived by date arithmetic.
Anchor: Tuesday 2017-06-27 13:04.  Issue:
https://github.com/TigreGotico/chronologia/issues/1220
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import ANCHOR, ad, start

HOURS = {
    1: "ien", 2: "twa", 3: "trije", 4: "fjouwer", 5: "fiif", 6: "seis",
    7: "sân", 8: "acht", 9: "njoggen", 10: "tsien", 11: "alve", 12: "tolve",
}


def pm(h):
    return 12 if h == 12 else h + 12


def evening(h):
    return 0 if h == 12 else h + 12


def am(h):
    return 0 if h == 12 else h


def night(h):
    if h == 12:
        return 0
    return h if h <= 5 else h + 12


def next_at(hour, days=0):
    """The first hour:00 after the anchor, or on anchor day + days."""
    day = ANCHOR.replace(hour=0, minute=0) + timedelta(days=days)
    dt = day.replace(hour=hour)
    if days == 0 and dt <= ANCHOR:
        dt += timedelta(days=1)
    return ad(dt)


@pytest.mark.parametrize("h", sorted(HOURS))
@pytest.mark.parametrize("part,shift", [("middeis", pm), ("jûns", evening),
                                        ("moarns", am), ("nachts", night)])
def test_om_hour_oere_daypart(h, part, shift):
    assert start(f"om {HOURS[h]} oere {part}") == next_at(shift(h))


@pytest.mark.parametrize("text,expected", [
    ("Oer trije dagen om fjouwer oere middeis", datetime(2017, 6, 30, 16, 0)),
    ("Oer twa dagen om fiif oere middeis", datetime(2017, 6, 29, 17, 0)),
    ("Oer trije dagen om acht oere jûns", datetime(2017, 6, 30, 20, 0)),
    ("Om fjouwer oere middeis", datetime(2017, 6, 27, 16, 0)),
    ("Oer twa dagen om acht oere moarns", datetime(2017, 6, 29, 8, 0)),
    ("Oer twa dagen om trije oere nachts", datetime(2017, 6, 29, 3, 0)),
])
def test_offset_day_with_clock_daypart(text, expected):
    assert start(text) == ad(expected)
