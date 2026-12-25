# -*- coding: utf-8 -*-
"""The second as a unit of length in Aragonese.

``unit_second.voc`` lists "segundo" and "segundos".  Each expected length is
counted by hand, and each expected span is the anchor moved by that number of
seconds.  "segundo" is also the ordinal, and its ordinal readings stay.
"""
from datetime import datetime, timedelta

import pytest

from chronologia.extract import extract_duration

from ._corpus import ANCHOR, ad, parse

LANG = "an"

#: (text, seconds)
_LENGTHS = [
    ("cinco segundos", 5),
    ("un segundo", 1),
    ("30 segundos", 30),
    ("zero segundos", 0),
    ("un minuto cuaranta segundos", 60 + 40),
    ("dos minutos cuaranta y tres segundos", 2 * 60 + 43),
    ("una hora un minuto un segundo", 3600 + 60 + 1),
    ("un día una hora un minuto un segundo", 86400 + 3600 + 60 + 1),
]


@pytest.mark.parametrize("text,secs", _LENGTHS)
def test_length(text, secs):
    got = extract_duration(text, LANG)
    assert got is not None, f"{text!r} did not read as a length"
    assert got[0] == timedelta(seconds=secs)
    assert got[1] == "", f"{text!r} left {got[1]!r}"


#: (text, signed offset in seconds from the anchor)
_OFFSETS = [
    ("en 15 segundos", 15),
    ("dentro de 15 segundos", 15),
    ("en un segundo", 1),
    ("en 1 segundo", 1),
    ("fa 30 segundos", -30),
    ("fa dos segundos", -2),
    ("un segundo fa", -1),
]


@pytest.mark.parametrize("text,secs", _OFFSETS)
def test_offset_span(text, secs):
    res = parse(text)
    assert res is not None, f"{text!r} did not parse as a span"
    assert res.remainder == "", f"{text!r} left {res.remainder!r}"
    assert res[0].start == ad(ANCHOR + timedelta(seconds=secs))
    assert res[0].end == ad(ANCHOR + timedelta(seconds=secs + 1))


# The anchor is 5 June 2018, so March has ended and the month is March 2019.
# 1 March 2019 is a Friday: the Mondays are the 4th and the 11th.
#: (text, first day, day after the last day)
_ORDINALS = [
    ("o segundo luns de marzo", (2019, 3, 11), (2019, 3, 12)),
    ("o segundo diya de marzo", (2019, 3, 2), (2019, 3, 3)),
    ("a segunda semana de marzo", (2019, 3, 11), (2019, 3, 18)),
]


@pytest.mark.parametrize("text,first,last", _ORDINALS)
def test_ordinal_reading_stays(text, first, last):
    res = parse(text)
    assert res is not None, f"{text!r} lost its ordinal reading"
    assert res.remainder == ""
    assert res[0].start == ad(datetime(*first))
    assert res[0].end == ad(datetime(*last))
    assert extract_duration(text, LANG) is None


@pytest.mark.parametrize("text", [
    "un segundo puesto",                    # a second place
    "un segundo libro",                     # a second book
    "en un segundo momento",                # at a second moment
    "un segundo luns",                      # a second Monday
    "cinco segundo puesto",
    "a las 5 segundo piso",                 # at 5, second floor
    "en chunyo de 2018 segundo clasificau",  # in June 2018, the runner-up
])
def test_ordinal_before_a_noun_is_no_length(text):
    assert extract_duration(text, LANG) is None


def test_ordinal_before_a_noun_is_no_offset():
    assert parse("en un segundo momento") is None


# "en" and "dentro" stand before their count, so the count here is no offset.
@pytest.mark.parametrize("text,first,last,rest", [
    ("dos segundos en marzo", (2019, 3, 1), (2019, 4, 1), "dos segundos"),
    ("un segundo en 2018", (2018, 1, 1), (2019, 1, 1), "un segundo"),
])
def test_preposition_after_the_count_belongs_to_the_date(text, first, last, rest):
    res = parse(text)
    assert res is not None
    assert res[0].start == ad(datetime(*first))
    assert res[0].end == ad(datetime(*last))
    assert res.remainder == rest


@pytest.mark.parametrize("text", [
    "cinco segundos en a cursa",       # five seconds in the race
    "un segundo en a cursa",
    "dos segundos dentro d'o coche",   # two seconds inside the car
])
def test_preposition_after_the_count_gives_no_offset(text):
    assert parse(text) is None


@pytest.mark.xfail(strict=True, reason="chronologia#2039: the seconds after a "
                   "clock hour are dropped")
def test_seconds_after_a_clock_hour():
    res = parse("a las 10 y 5 segundos")
    assert res[0].start == ad(datetime(2018, 6, 5, 22, 0, 5))
    assert extract_duration("a las 10 y 5 segundos", LANG) is None


@pytest.mark.xfail(strict=True, reason="chronologia#2034: the plural ordinal "
                   "before a noun reads as a length")
def test_plural_ordinal_before_a_noun_is_no_length():
    # two second prizes
    assert extract_duration("dos segundos premios", LANG) is None
