"""Tomorrow stays the date when a later "today <day part>" names another day: the first date is the reading.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end


def test_homne_before_tana_ohtul():
    assert start_end('Homne ekskursioon vanalinna tundub nii põnev, et ma ei suuda täna õhtul vist üldse magama jääda.') == (datetime(2017, 6, 28),
                            datetime(2017, 6, 29))


def test_homne_matk_before_tana_ohtul():
    assert start_end('Homne matk mägedesse tundub nii põnev, et ma ei suuda täna õhtul vist üldse magada.') == (datetime(2017, 6, 28),
                            datetime(2017, 6, 29))
