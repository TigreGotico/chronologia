"""A lone «12 Uhr» names noon, not the midnight that follows.

DWDS, «Mittag», 1a: «Mitte des Tages, (etwa) 12 Uhr».  DWDS, «Uhr», Bedeutung 2,
lists «Punkt zwölf Uhr mittags» and «nachts»: only a night word gives midnight.
Gold is calendar arithmetic on the anchor, Tuesday 2017-06-27 13:04: noon has
passed, so a lone twelve is Wednesday noon.  Said at 11:00 it is that day's noon.
"""
from datetime import datetime

import pytest

from ._corpus import ad, start

NOON_NEXT_DAY = ad(datetime(2017, 6, 28, 12, 0))
MIDNIGHT_NEXT_DAY = ad(datetime(2017, 6, 28, 0, 0))


@pytest.mark.parametrize("text", [
    "Wir treffen uns um 12 Uhr",
    "Wir treffen uns um zwölf Uhr",
    "Pünktlich um 12 Uhr hat der Bäcker an der Ecke seine letzten Brezeln "
    "verkauft, und ich stand natürlich zu spät in der Schlange.",
    "Wir treffen uns um 12 Uhr mittags",
])
def test_lone_twelve_is_noon(text):
    assert start(text) == NOON_NEXT_DAY


def test_lone_twelve_before_noon_is_the_same_day():
    assert start("Wir treffen uns um 12 Uhr",
                 datetime(2017, 6, 27, 11, 0)) == ad(datetime(2017, 6, 27, 12, 0))


@pytest.mark.parametrize("text", [
    "Wir treffen uns um 12 Uhr nachts",
    "Wir treffen uns um zwölf Uhr nachts",
])
def test_twelve_with_a_night_word_is_midnight(text):
    assert start(text) == MIDNIGHT_NEXT_DAY


@pytest.mark.parametrize("text,when", [
    ("Wir treffen uns um 12:30 Uhr", (6, 28, 12, 30)),
    ("Wir treffen uns um 20 Uhr", (6, 27, 20, 0)),
    ("Wir treffen uns heute um 15 Uhr", (6, 27, 15, 0)),
    ("Wir treffen uns morgen um 9 Uhr", (6, 28, 9, 0)),
])
def test_other_clocks_do_not_move(text, when):
    got = start(text)
    assert (got.month, got.day, got.hour, got.minute) == when
