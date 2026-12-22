"""Nynorsk "to" is the number two: "frå klokka to til fem i ettermiddag" is
14:00-17:00 today.  Anchor Tue 2017-06-27 13:04; gold by clock arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, start_end


@pytest.mark.parametrize("text,end_hour", [
    ("Loppemarknaden på skuleplassen held ope frå klokka to til fem i ettermiddag, så du rekk enno å finne noko.", 17),
    ("Korøvinga i kyrkjelyden går frå klokka to til klokka fire i ettermiddag.", 16),
])
def test_two_to_n_this_afternoon(text, end_hour):
    assert start_end(text) == (ad(datetime(2017, 6, 27, 14, 0)),
                               ad(datetime(2017, 6, 27, end_hour, 1)))


def test_offset_then_spelled_two_pm():
    # three days after Tue 2017-06-27 is Fri 2017-06-30
    s, _ = start_end("Me har bestemt at vi skal møtast ved fjorden om tre dagar klokka to om ettermiddagen.")
    assert s == ad(datetime(2017, 6, 30, 14, 0))
