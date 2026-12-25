# -*- coding: utf-8 -*-
"""A night or evening word after "twelve o'clock", and 00:30 said at 00:30.

Every expected instant is worked out by hand from the anchor of its row.
Ruling 40: twelve beside a night word is the midnight that ends the day.
Ruling 36: a night word picks the half of the clock that falls in the night.
Ruling C: an instant equal to the anchor is the anchor.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan


def dt(*parts):
    return datetime(2017, *parts)


# Tuesday 2017-06-27
A0000, A0020, A0030 = dt(6, 27), dt(6, 27, 0, 20), dt(6, 27, 0, 30)
A1304, A2359 = dt(6, 27, 13, 4), dt(6, 27, 23, 59)


def read(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert got is not None, text
    return got.span.start.datetime(), got.remainder


@pytest.mark.parametrize("anchor", [A0000, A0020, A1304, A2359])
@pytest.mark.parametrize("lang, text, rest", [
    ("en", "set the timer for twelve o'clock at night", "set the timer for"),
    ("en", "12 o'clock at night", ""),
    ("en", "12 o'clock in the night", ""),
    ("en", "at twelve o'clock at night", ""),
    ("en", "tonight at twelve o'clock", ""),
    ("de", "12 Uhr in der Nacht", ""),
    ("de", "12 Uhr am Abend", ""),
    ("nl", "12 uur in de nacht", ""),
    ("nl", "12 uur in de avond", ""),
    ("ro", "ora 12 noaptea", ""),
    ("hr", "12 sati noću", ""),
    ("sr", "12 sati noću", ""),
    ("mk", "12 часот ноќе", ""),
    ("ko", "12시 밤", ""),
])
def test_twelve_ends_the_day_of_the_anchor(lang, text, rest, anchor):
    assert read(lang, text, anchor) == (dt(6, 28), rest)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "nine o'clock at night", dt(6, 27, 21)),
    ("en", "eleven o'clock at night", dt(6, 27, 23)),
    ("en", "two o'clock at night", dt(6, 28, 2)),
    ("en", "tomorrow twelve o'clock at night", dt(6, 29)),
    ("en", "friday twelve o'clock at night", dt(7, 1)),
    ("de", "8 Uhr am Abend", dt(6, 27, 20)),
    ("nl", "8 uur in de avond", dt(6, 27, 20)),
    ("hr", "11 sati noću", dt(6, 27, 23)),
    ("sr", "11 sati noću", dt(6, 27, 23)),
    ("ro", "ora 11 noaptea", dt(6, 27, 23)),
    ("ro", "ora 3 noaptea", dt(6, 28, 3)),
])
def test_the_part_of_the_day_sets_the_half(lang, text, start):
    assert read(lang, text, A1304) == (start, "")


def test_both_ends_of_a_range_take_their_night_word():
    got = extract_timespan("from 10 o'clock at night to 2 o'clock at night",
                           "en", A1304)
    assert (got.span.start.datetime(), got.span.end.datetime(),
            got.remainder) == (dt(6, 27, 22), dt(6, 28, 2, 1), "")


@pytest.mark.parametrize("lang, text, rest", [
    # another sentence or clause is not beside the clock
    ("en", "12 o'clock. at night we dance", "at night we dance"),
    # eight hours of sleep: the night does not hold the hour
    ("nl", "ik slaap 8 uur in de nacht", "ik slaap in de nacht"),
    ("hr", "spavam 8 sati noću", "spavam noću"),
])
def test_the_part_of_the_day_stays_unread(lang, text, rest):
    assert read(lang, text, A1304)[1] == rest


HALF_PAST_TWELVE = [
    ("en", "half past twelve at night"),
    ("en", "at 12:30 at night"),
    ("de", "halb eins nachts"),
    ("de", "12 Uhr 30 nachts"),
    ("nl", "half een 's nachts"),
    ("es", "a las doce y media de la noche"),
    ("fr", "à douze heures et demie de la nuit"),
    ("it", "le dodici e mezza di notte"),
    ("pt", "às doze e meia da noite"),
    ("pl", "wpół do pierwszej w nocy"),
    ("ru", "половина первого ночи"),
    ("hr", "u pola jedan noću"),
]


@pytest.mark.parametrize("anchor, start", [
    (A0020, dt(6, 27, 0, 30)),
    (A0030, dt(6, 27, 0, 30)),
    (dt(6, 27, 0, 30, 1), dt(6, 28, 0, 30)),
    (A1304, dt(6, 28, 0, 30)),
])
@pytest.mark.parametrize("lang, text", HALF_PAST_TWELVE)
def test_half_past_twelve_said_at_half_past_twelve(lang, text, anchor, start):
    assert read(lang, text, anchor) == (start, "")


@pytest.mark.parametrize("lang, text, start", [
    ("de", "um zwölf Uhr nachts", dt(6, 28)),
    ("en", "at 12 at night", dt(6, 28)),
    ("de", "um Mitternacht", dt(6, 27)),
    ("en", "at midnight", dt(6, 27)),
])
def test_twelve_and_midnight_said_at_midnight(lang, text, start):
    assert read(lang, text, A0000) == (start, "")


URL = "https://github.com/TigreGotico/chronologia/issues/"


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2072")
@pytest.mark.parametrize("lang, text, start", [
    ("en", "at 12 at night tomorrow", dt(6, 29)),
    ("en", "at 11 at night tomorrow", dt(6, 28, 23)),
    ("en", "twelve o'clock at night on friday", dt(7, 1)),
    ("de", "um 12 Uhr in der Nacht am Freitag", dt(7, 1)),
])
def test_a_day_word_after_the_night_word(lang, text, start):
    assert read(lang, text, A1304) == (start, "")


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2073")
@pytest.mark.parametrize("lang, text, start", [
    ("cs", "ve 12 v noci", dt(6, 28)),
    ("sk", "o 12 hodine v noci", dt(6, 28)),
    ("bg", "в 12 през нощта", dt(6, 28)),
    ("cy", "deuddeg o'r gloch y nos", dt(6, 28)),
    ("ga", "12 a chlog san oíche", dt(6, 28)),
    ("is", "klukkan 12 að nóttu", dt(6, 28)),
    ("eu", "gaueko hamabietan", dt(6, 28)),
    ("de", "um 11 Uhr in der Nacht", dt(6, 27, 23)),
    ("nl", "om 11 uur in de nacht", dt(6, 27, 23)),
])
def test_a_night_phrase_that_does_not_set_the_half(lang, text, start):
    assert read(lang, text, A0020) == (start, "")
