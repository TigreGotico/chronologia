# -*- coding: utf-8 -*-
"""The plural "ddqayeq" (minutes) as a unit of length in Kabyle.

Dallet 1982, Dictionnaire kabyle-français, p. 150: "ddqiqa ; fém. ar. ddqayeq
‖ Minute", "aṛǧu-yi xemsa ddqayeq, attends-moi cinq minutes".  Each expected
length is counted by hand.  "ddqayeq" is also the noun after the minutes of a
clock time ("ɣef lxemsa u xemsin n ddqayeq", 5:50), and there it is no length.
"""
from datetime import datetime, timedelta

import pytest

from chronologia.extract import extract_duration

from ._corpus import ANCHOR, ad, parse

LANG = "kab"

#: (text, seconds)
_LENGTHS = [
    ("xemsa ddqayeq", 5 * 60),
    ("xemsa n ddqayeq", 5 * 60),
    ("snat n ddqayeq", 2 * 60),
    ("ḥḍac n ddqayeq", 11 * 60),
    ("waḥed u ɛecrin n ddqayeq", 21 * 60),
    ("mya n ddqayeq", 100 * 60),
    ("snat n sswayeɛ xemsa n ddqayeq", 2 * 3600 + 5 * 60),
    ("yiwet n ssaɛa ṛebɛin n ddqayeq", 3600 + 40 * 60),
    ("snat n ddqayeq tlata u ṛebɛin n tsinin", 2 * 60 + 43),
    ("yiwet n ssaɛa d xemsa n ddqayeq", 3600 + 5 * 60),   # "d" is "and"
    # "tlata" is 3 and the hour 3, so this text is also the clock 3:20
    ("tlata u ɛecrin n ddqayeq", 23 * 60),
]


@pytest.mark.parametrize("text,secs", _LENGTHS)
def test_length(text, secs):
    got = extract_duration(text, LANG)
    assert got is not None, f"{text!r} did not read as a length"
    assert got[0] == timedelta(seconds=secs)
    assert got[1] == "", f"{text!r} left {got[1]!r}"


#: (text, seconds, remainder)
_SENTENCES = [
    ("aṛǧu-yi xemsa ddqayeq", 5 * 60, "aṛǧu-yi"),               # Dallet p. 150
    ("Efk-aɣ xemsa n ddqayeq.", 5 * 60, "Efk-aɣ"),              # Tatoeba 13756704
    ("Ɛecra n ddqayeq, ad tebdu lferja.", 10 * 60, "ad tebdu lferja"),  # Tatoeba 10673924
]


@pytest.mark.parametrize("text,secs,rest", _SENTENCES)
def test_length_in_a_sentence(text, secs, rest):
    got = extract_duration(text, LANG)
    assert got is not None, f"{text!r} did not read as a length"
    assert got[0] == timedelta(seconds=secs)
    assert got[1] == rest


def test_offset_span():
    res = parse("deg xemsa n ddqayeq")
    assert res is not None
    assert res.remainder == ""
    assert res[0].start == ad(ANCHOR + timedelta(minutes=5))
    assert res[0].end == ad(ANCHOR + timedelta(minutes=6))


# The anchor is 27 June 2017, 13:04.  A 12-hour time with no day part is the
# next such time: 13:05, 17:50 and 20:01 on the 27th, and 6:10 in the morning
# on the 28th.
#: (text, start)
_CLOCKS = [
    ("lweḥda u xemsa n ddqayeq", (2017, 6, 27, 13, 5)),
    ("d lweḥda u xemsa n ddqayeq", (2017, 6, 27, 13, 5)),
    ("ɣef lxemsa u xemsin n ddqayeq", (2017, 6, 27, 17, 50)),
    ("ttmanya u yiwet n ddqayeq", (2017, 6, 27, 20, 1)),
    ("tlata u xemsa u ɛecrin n ddqayeq", (2017, 6, 27, 15, 25)),
    ("ɣef ttmanya u ɛecrin n ddqayeq n tmeddit", (2017, 6, 27, 20, 20)),
    ("ssetta u ɛecra n ddqayeq n tṣebḥit", (2017, 6, 28, 6, 10)),
    # Dallet prints the count with no "n"
    ("lxemsa u xemsa ddqayeq", (2017, 6, 27, 17, 5)),
    ("ɣef lxemsa u ɛecra ddqayeq", (2017, 6, 27, 17, 10)),
    ("ɣef ttmanya u ɛecrin ddqayeq n tmeddit", (2017, 6, 27, 20, 20)),
]


@pytest.mark.parametrize("text,start", _CLOCKS)
def test_clock_minutes_are_no_length(text, start):
    res = parse(text)
    assert res is not None, f"{text!r} lost its clock reading"
    assert res.remainder == ""
    assert res[0].start == ad(datetime(*start))
    assert res[0].end == ad(datetime(*start) + timedelta(minutes=1))
    assert extract_duration(text, LANG) is None


def test_clock_range_that_ends_with_the_minute_noun():
    """"seg ... ar ..." is "from ... to ...".  The next five o'clock that starts
    the range is 5:00 on the 28th, and 5:10 is the last minute of it."""
    res = parse("seg lxemsa ar lxemsa u ɛecra n ddqayeq")
    assert res is not None
    assert res.remainder == ""
    assert res[0].start == ad(datetime(2017, 6, 28, 5, 0))
    assert res[0].end == ad(datetime(2017, 6, 28, 5, 11))


@pytest.mark.parametrize("text", [
    "ɣef tlata u ɛecrin n ddqayeq",       # at 3:20
    "d tlata u ɛecrin n ddqayeq",         # it is 3:20
    "tlata u ɛecrin n ddqayeq n tmeddit",  # 3:20 in the evening
])
def test_hour_that_is_also_a_number_is_no_length(text):
    assert extract_duration(text, LANG) is None


@pytest.mark.xfail(strict=True, reason="chronologia#2040: an hour with no "
                   "numeral before the minutes is dropped")
def test_hour_with_no_numeral():
    got = extract_duration("ssaɛa u xemsa n ddqayeq", LANG)
    assert (got[0], got[1]) == (timedelta(minutes=65), "")
