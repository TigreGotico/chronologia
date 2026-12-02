"""Words that are no date stay no date: a stranded numeral before an of-word still vetoes a weak winner.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import nomatch


def test_vocea_secunda_is_no_date():
    nomatch('Corista cea nouă a acceptat fără mofturi să cânte vocea secundă, deși visa de mult la un solo.')
