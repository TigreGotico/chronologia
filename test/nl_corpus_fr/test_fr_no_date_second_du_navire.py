"""Words that are no date stay no date: a stranded numeral before an of-word still vetoes a weak winner.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import nomatch


def test_second_du_navire_is_no_date():
    nomatch("Le second du navire a toujours été plus respecté par l'équipage que le capitaine lui-même.")
