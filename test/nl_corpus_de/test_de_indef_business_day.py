"""German "ein Arbeitstag" names no date.

"ein Arbeitstag in der Pflege" talks about any working day; "in einem
Arbeitstag" counts one.  Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, nomatch, start


@pytest.mark.parametrize("text", [
    "Ein Arbeitstag in der Pflege ist oft anstrengender, als man denkt.",
    "Für viele Lehrer fühlt sich ein Arbeitstag vor den Ferien endlos an.",
    "Mit kleinen Kindern zu Hause wird ein Arbeitstag schnell zur Geduldsprobe.",
])
def test_indefinite_business_word_is_no_date(text):
    nomatch(text)


def test_counted_business_day_still_reads():
    # Tue 2017-06-27 + one working day = Wed 2017-06-28
    assert start("Die Lieferung kommt in einem Arbeitstag.") == ad(datetime(2017, 6, 28))
