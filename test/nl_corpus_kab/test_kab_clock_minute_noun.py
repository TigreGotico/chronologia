# -*- coding: utf-8 -*-
"""The noun after the minutes of a Kabyle clock ("ddqayeq", "dqayeq").

Sources: kab.wikipedia, Tafsut n Yimaziɣen (revision 116328), writes "ɣef
lxemsa u xemsin n ddqayeq" (5:50).  Dallet, Dictionnaire kabyle-français (SELAF
1982), p. 150, writes a count of minutes without "n": "xemsa ddqayeq".
Tatoeba 12007743 writes the noun with one "d": "Mazal ɛecra n dqayeq."  The
sources give the words; the sentences here are built from them.

Anchor Wednesday 2026-12-23 10:00.  Gold is worked out by hand from the anchor:
a range of two hours with no day part starts at the next 5:00, and a lone clock
takes the next twelve-hour reading (ruling 17).
"""
from datetime import datetime, timedelta

import pytest
from chronologia import extract_duration, extract_timespan

NOW = datetime(2026, 12, 23, 10, 0)

# (text, start, last minute, remainder)
_CLOCKS = [
    ("seg lxemsa ar ssetta u ɛecra n {}", (24, 5, 0), (24, 6, 10), ""),
    ("seg lxemsa u ɛecra n {} ar ssetta", (24, 5, 10), (24, 6, 0), ""),
    ("seg lxemsa u ɛecra n {} ar ssetta u ɛecra n {}",
     (24, 5, 10), (24, 6, 10), ""),
    ("seg lxemsa ar ssetta u xemsa u ɛecrin n {}",
     (24, 5, 0), (24, 6, 25), ""),
    ("seg lxemsa ar ssetta ɣir ɛecra n {}", (24, 5, 0), (24, 5, 50), ""),
    ("seg lxemsa ar ssetta u ɛecra {}", (24, 5, 0), (24, 6, 10), ""),
    ("azekka seg ttesɛa ar lɛecṛa u ɛecrin n {}",
     (24, 9, 0), (24, 10, 20), ""),
    ("timlilit seg ttmanya ar ttesɛa u xemsa n {}",
     (24, 8, 0), (24, 9, 5), "timlilit"),
    ("ɣef lxemsa u xemsa n {}", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa u xemsa {}", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa u xemsa {} n tmeddit", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa ɣir xemsa {}", (23, 16, 55), (23, 16, 55), ""),
]


def _rows():
    for text, *want in _CLOCKS:
        for noun in ("ddqayeq", "dqayeq"):
            lost = noun == "dqayeq" or "n {}" not in text
            marks = [pytest.mark.xfail(
                strict=True, raises=AssertionError,
                reason="chronologia#2026")] if lost else []
            yield pytest.param(text, *want, noun, marks=marks)


@pytest.mark.parametrize("text, start, last, remainder, noun", _rows())
def test_the_noun_belongs_to_the_clock(text, start, last, remainder, noun):
    got = extract_timespan(text.replace("{}", noun), "kab", anchor=NOW)
    assert got is not None
    assert (got.span.start.datetime(), got.span.end.datetime(),
            got.remainder) == (
        datetime(2026, 12, *start),
        datetime(2026, 12, *last) + timedelta(minutes=1), remainder)


@pytest.mark.parametrize("text, minutes", [
    ("seg 5 ar 6 n dqayeq", 6),               # from 5 to 6 minutes
    ("seg xemsa ar ɛecra n dqayeq", 10),
    # 25: the "u" is inside the number
    ("seg xemsa ar xemsa u ɛecrin n dqayeq", 25),
    ("xemsa u ɛecrin dqayeq", 25),
])
def test_a_count_of_minutes_is_no_clock(text, minutes):
    assert extract_timespan(text, "kab", anchor=NOW) is None
    got = extract_duration(text, "kab")
    assert got is not None and got.duration == timedelta(minutes=minutes)
