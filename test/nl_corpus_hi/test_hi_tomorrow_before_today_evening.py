"""Tomorrow stays the date when a later "today <day part>" names another day: the first date is the reading.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end


def test_kal_before_aaj_shaam():
    assert start_end('दादी कल बगीचे में गुलाब के नए पौधे लगाने वाली हैं, इसलिए मैं आज शाम बाज़ार से खाद ले आऊँगा।') == (datetime(2017, 6, 28),
                            datetime(2017, 6, 29))
