"""German "ein Arbeitstag" and "Morgen" the land unit name no date.

"ein Arbeitstag in der Pflege" talks about any working day; "in einem
Arbeitstag" counts one.  "mehrere Morgen Ackerland" counts land, not
tomorrow.  Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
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


@pytest.mark.parametrize("text", [
    "Mein Onkel besitzt mehrere Morgen Wald am Rand des Dorfes.",
    "Die Familie verkaufte einige Morgen Ackerland an die Gemeinde.",
    "Sie erbte einen Morgen Wiese hinter dem Hof.",
    "Er pachtete noch ein paar Morgen Weideland für seine Kühe.",
])
def test_morgen_land_unit_is_no_date(text):
    nomatch(text)


def test_bare_morgen_is_tomorrow():
    assert start("Wir sehen uns morgen.") == ad(datetime(2017, 6, 28))
