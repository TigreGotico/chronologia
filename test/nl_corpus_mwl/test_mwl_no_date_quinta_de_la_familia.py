"""Words that are no date stay no date: a stranded numeral before an of-word still vetoes a weak winner.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import nomatch


def test_quinta_de_la_familia_is_no_date():
    nomatch('La mie tie bendiu la quinta de la família a un home de Lisboua i nunca mais se calhou de ir alhá.')
