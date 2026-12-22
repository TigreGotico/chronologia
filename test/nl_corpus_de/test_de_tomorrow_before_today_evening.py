"""Tomorrow stays the date when a later "today <day part>" names another day: the first date is the reading.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end


def test_morgen_before_heute_abend():
    assert start_end('Kannst du mir bitte noch die Unterlagen für das Treffen morgen schicken, damit ich mich heute Abend in Ruhe vorbereiten kann?') == (datetime(2017, 6, 28),
                            datetime(2017, 6, 29))
