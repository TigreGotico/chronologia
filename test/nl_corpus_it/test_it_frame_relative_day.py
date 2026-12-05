"""An indefinite pronoun before a relative day or a weekday keeps the day part.

"Ne ho una domani sera" is "I have one tomorrow evening": "una" counts a
thing, and "domani sera" is a date.  Anchor: Tuesday 2017-06-27 13:04.
CLDR 47 ``it`` bands: mattina [06:00, 12:00), sera [18:00, 24:00).
"""
from datetime import datetime as dt

import pytest

from ._corpus import ad, span


@pytest.mark.parametrize("text,start,end", [
    ("Ne ho una domani sera.", dt(2017, 6, 28, 18), dt(2017, 6, 29)),
    ("Ne ho uno lunedì mattina.", dt(2017, 7, 3, 6), dt(2017, 7, 3, 12)),
])
def test_relative_day_after_article_keeps_day_part(text, start, end):
    s = span(text)
    assert (s.start, s.end) == (ad(start), ad(end)), f"{text!r} resolved to {s}"
