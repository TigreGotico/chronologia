""""i aftes" is yesterday evening, not this evening.

Den Danske Ordbog, "aften", fixed phrase "i (går) aftes": "den foregående
dags aften".  The gold is date
arithmetic: the anchor day minus one day, at the spoken hour plus 12; the
band alone is CLDR's da evening [18:00, 24:00) on that day.  Trap rows keep
"i aften" (this evening) and "i går aften" on their own days.
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import ANCHOR, ad, span

YESTERDAY = ANCHOR - timedelta(days=1)


@pytest.mark.parametrize("anchor", [
    ANCHOR, ANCHOR.replace(hour=2, minute=0), ANCHOR.replace(hour=23, minute=30),
])
@pytest.mark.parametrize("text,hour,minute", [
    ("klokken syv i aftes", 19, 0),
    ("klokken 7 i aftes", 19, 0),
    ("kvart over ni i aftes", 21, 15),
    ("halv otte i aftes", 19, 30),
    ("i aftes klokken syv", 19, 0),
    ("klokken syv i går aftes", 19, 0),
])
def test_clock_in_i_aftes_is_yesterday(text, hour, minute, anchor):
    want = (anchor - timedelta(days=1)).replace(hour=hour, minute=minute)
    assert span(text, anchor).start == ad(want)


@pytest.mark.parametrize("text", ["i aftes", "jeg så ham i aftes", "i går aftes"])
def test_i_aftes_band_is_yesterday_evening(text):
    s = span(text)
    assert s.start == ad(YESTERDAY.replace(hour=18, minute=0))
    assert s.end == ad(datetime(2017, 6, 27))


def test_trap_i_aften_stays_today():
    assert span("klokken syv i aften").start == ad(ANCHOR.replace(hour=19, minute=0))
    assert span("i aften").start == ad(ANCHOR.replace(hour=18, minute=0))
