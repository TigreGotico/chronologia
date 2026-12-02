"""Tomorrow stays the date when a later "today <day part>" names another day: the first date is the reading.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end


def test_zavtra_before_sogodni_vvecheri():
    assert start_end('Мамо, не забудь, що завтра в мене контрольна з хімії, тож сьогодні ввечері я трохи посиджу над підручником.') == (datetime(2017, 6, 28),
                            datetime(2017, 6, 29))
