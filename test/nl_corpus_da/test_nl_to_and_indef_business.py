"""Danish "to" is the number two, and "en arbejdsdag" names any working day.

"klokken to om eftermiddagen" is 14:00; the English range word "to" must not
split it.  "en arbejdsdag føles lang" talks about a working day in general and
names no date, while "om en arbejdsdag" counts one.  Anchor Tue 2017-06-27
13:04; gold by calendar arithmetic.
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import ANCHOR, ad, nomatch, start

_TWO_PM = [
    ("Husk at vi har aftalt at mødes ved bageren om fem dage klokken to om eftermiddagen.", 5),
    ("Husk at vi skal hente de nye cykler hos værkstedet om fire dage klokken to om eftermiddagen.", 4),
    ("Husk at vi skal hente de nye malerier hos rammemageren om tre dage klokken to om eftermiddagen.", 3),
    ("Vi ses om seks dage klokken to om eftermiddagen ved søen.", 6),
]


@pytest.mark.parametrize("text,days", _TWO_PM)
def test_offset_then_spelled_two_pm(text, days):
    day = ANCHOR.date() + timedelta(days=days)
    assert start(text) == ad(datetime(day.year, day.month, day.day, 14, 0))


@pytest.mark.parametrize("text", [
    "Hun synes, at en arbejdsdag føles meget kortere, når kollegerne er i godt humør.",
    "Hos små håndværksfirmaer kan en arbejdsdag let strække sig langt ud over det, man havde planlagt.",
    "Hun elsker sit job, men en arbejdsdag uden kaffe virker næsten umulig for hende.",
    "Når man arbejder hjemmefra, kan en arbejdsdag nemt flyde sammen med fritiden.",
])
def test_indefinite_business_word_is_no_date(text):
    nomatch(text)


def test_counted_business_day_still_reads():
    # Tue 2017-06-27 + one working day = Wed 2017-06-28
    assert start("Pakken kommer om en arbejdsdag.") == ad(datetime(2017, 6, 28))
