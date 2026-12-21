# -*- coding: utf-8 -*-
"""de "N Uhr" is the 24-hour clock: "9 Uhr" is 09:00, not 21:00.

The lone-hour rule (ruling 17) reads an hour with no clock word as the next of
its two twelve-hour readings.  The word "Uhr" marks the written 24-hour time
(DIN 5008, "9 Uhr", "17:30 Uhr", as dewiki "Uhrzeit", Schreibweise gives), so a
clock that carries it has one reading.  Without "Uhr" the ruling stays.

Anchor: Tuesday 2017-06-27 13:04, so 09:00 has passed today and the next
09:00 is 2017-06-28.  Every expected value is worked out by hand from it.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))

CHANGED = [
    ("um 9 Uhr", (28, 9, 0)),
    ("um neun Uhr", (28, 9, 0)),
    ("um 3 Uhr", (28, 3, 0)),
    ("um drei Uhr", (28, 3, 0)),
    ("um 11 Uhr", (28, 11, 0)),
    ("um 8 Uhr", (28, 8, 0)),
    ("um 9:30 Uhr", (28, 9, 30)),
    ("um 9 Uhr CET", (28, 9, 0)),
    ("Das Konzert beginnt pünktlich um 9 Uhr CET", (28, 9, 0)),
    ("Der Bäcker hatte um 9 Uhr schon keine Croissants mehr", (28, 9, 0)),
    ("Um elf Uhr hatte ich endlich einen Kaffee", (28, 11, 0)),
    ("9 Uhr", (28, 9, 0)),
]

UNCHANGED = [
    ("um 9", (27, 21, 0)),
    ("um neun", (27, 21, 0)),
    ("um 3", (27, 15, 0)),
    ("um 9:30", (27, 21, 30)),
    ("um halb sieben", (27, 18, 30)),
    ("um halb neun", (27, 20, 30)),
    ("um 9 Uhr abends", (27, 21, 0)),
    ("um 9 Uhr morgens", (28, 9, 0)),
    ("um 3 Uhr nachts", (28, 3, 0)),
    ("um 3 Uhr nachmittags", (27, 15, 0)),
    ("morgen um 9 Uhr", (28, 9, 0)),
    ("heute um 9 Uhr", (27, 9, 0)),
    ("um 12 Uhr", (28, 12, 0)),
    ("um 14 Uhr", (27, 14, 0)),
    ("um 18 Uhr", (27, 18, 0)),
    ("um 21 Uhr", (27, 21, 0)),
    ("um 21 Uhr 30", (27, 21, 30)),
    ("um 23 Uhr", (27, 23, 0)),
]


def _read(text, lang="de"):
    return extract_timespan(text, lang, ANCHOR).span.start


@pytest.mark.parametrize("text,expected", CHANGED + UNCHANGED)
def test_de_uhr_reads_the_24_hour_clock(text, expected):
    start = _read(text)
    assert (start.day, start.hour, start.minute) == expected


@pytest.mark.parametrize("text,lang", [
    ("om 9 uur", "nl"),
    ("klokken 9", "da"),
    ("at 9 o'clock", "en"),
    ("at 9", "en"),
])
def test_other_languages_keep_the_next_twelve_reading(text, lang):
    start = _read(text, lang)
    assert (start.day, start.hour) == (27, 21)
