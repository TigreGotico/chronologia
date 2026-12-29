# -*- coding: utf-8 -*-
"""da: a postposed "om <daypart>" phrase shifts a 12-hour clock into 24h form.

Danish disambiguates a bare 12-hour reading with a trailing "om
<daypart>en".  The afternoon/evening half (eftermiddag [12:00, 18:00),
aften [18:00, 24:00)) is pm and adds twelve; the morning half
(formiddag [10:00, 12:00)) is am and leaves the hour.  "om natten" is a
midnight-crossing BAND, not a flat am shift: the small hours 1..5 stay AM
("klokken tre om natten" == 03:00), eleven is PM ("klokken elleve om
natten" == 23:00) and twelve is midnight 00:00.  AM ceiling follows the CLDR
da nat band [00:00, 05:00).  The hours 6..10 beside "om natten" name no
time: a native speaker reports that "klokken seks om natten" is not said
(six is "om morgenen" or "om aftenen") and that 18:00-22:00 is "om aftenen";
eleven "om natten" is heard, if rarely.  The locale sets night_pm_floor 11.  Bands: Unicode CLDR 47
Day Period Rules, locale da (transcribed in chronologia.dayparts).

Gold is hand-derived from the sentence, never pinned from the engine.
Anchor: Tuesday 2017-06-27 13:04.
"""
import pytest

from ._corpus import clk, nomatch, span

# Hour 2 ("to") is deliberately omitted from the bare-hour sweep: the Danish
# number word "to" is a homograph of the range connector "to", which the
# pre-fold range splitter treats as a "A to B" boundary before the clock is
# read.  That collision is a pre-existing locale defect independent of the
# daypart shift under test here (it already mis-parses "klokken to over tre"
# on the unmodified locale), so hour 2 is covered only via forms that never
# expose a bare "to" token (the fractional "halv to ..." case below).
_HOURS = {
    1: "et", 3: "tre", 4: "fire", 5: "fem", 6: "seks",
    7: "syv", 8: "otte", 9: "ni", 10: "ti", 11: "elleve", 12: "tolv",
}


def _pm(h):
    return h + 12 if h < 12 else 12


def _evening(h):
    return h + 12 if h < 12 else 0


def _am(h):
    return 0 if h == 12 else h


def _night(h):
    # midnight-crossing band: 12 -> midnight, 1..5 stay AM, 11 goes PM;
    # 6..10 are not the night in Danish and name no time (None)
    if h == 12:
        return 0
    if 6 <= h <= 10:
        return None
    return h if h <= 5 else h + 12


@pytest.mark.parametrize("h", sorted(_HOURS))
@pytest.mark.parametrize("part,shift", [("eftermiddagen", _pm), ("aftenen", _evening),
                                        ("formiddagen", _am), ("natten", _night)])
def test_hour_times_daypart(h, part, shift):
    text = f"klokken {_HOURS[h]} om {part}"
    if shift(h) is None:
        nomatch(text)
    else:
        assert span(text).start == clk(shift(h), 0)


def test_evening_twelve_is_midnight():
    # noon is in no evening; the midnight that ends the anchor's day
    assert span("klokken tolv om aftenen").start == clk(0, 0)


def test_night_midnight_edge_wraps_to_zero():
    assert span("klokken tolv om natten").start == clk(0, 0)


@pytest.mark.parametrize("text,h,mi", [
    ("kvart over tre om eftermiddagen", 15, 15),
    ("kvart i ni om aftenen", 20, 45),
    ("halv to om eftermiddagen", 13, 30),
])
def test_fractional_readings_shift(text, h, mi):
    assert span(text).start == clk(h, mi)
