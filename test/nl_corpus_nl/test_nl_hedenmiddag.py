"""Dutch "hedenmiddag" is the afternoon of the current day, like "vanmiddag".

Anchor Tuesday 2017-06-27 13:04; the afternoon band is [12:00, 18:00).
"""
from datetime import datetime

from ._corpus import span


def test_hedenmiddag_is_todays_afternoon():
    s = span("Hedenmiddag komt het bestuur bijeen om de plannen te bespreken.")
    assert s.start.datetime() == datetime(2017, 6, 27, 12, 0)
    assert s.end.datetime() == datetime(2017, 6, 27, 18, 0)
