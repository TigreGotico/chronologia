"""Norwegian "to" is the number two: "fra klokka to til fire i ettermiddag"
is 14:00-16:00 today.  The English range word "to" must not split it, and a
bare hour before a daypart word ("fire i ettermiddag") is a clock.  Anchor
Tue 2017-06-27 13:04; gold by clock arithmetic (two and four pm).
"""
from datetime import datetime

import pytest

from ._corpus import ad, start_end

TWO_PM = ad(datetime(2017, 6, 27, 14, 0))
FOUR_PM_END = ad(datetime(2017, 6, 27, 16, 1))


@pytest.mark.parametrize("text", [
    "Vannet blir stengt i hele bygården fra klokka to til fire i ettermiddag, så fyll gjerne opp noen flasker.",
    "Bassenget i svømmehallen er stengt for vedlikehold i ettermiddag fra klokka to til fire.",
    "Butikken holder stengt fra klokka 2 til 4 i ettermiddag.",
])
def test_two_to_four_this_afternoon(text):
    assert start_end(text) == (TWO_PM, FOUR_PM_END)


def test_offset_then_spelled_two_pm():
    # five days after Tue 2017-06-27 is Sun 2017-07-02
    s, _ = start_end("Husk at vi har avtalt å møtes på kafeen om fem dager klokka to om ettermiddagen.")
    assert s == ad(datetime(2017, 7, 2, 14, 0))
