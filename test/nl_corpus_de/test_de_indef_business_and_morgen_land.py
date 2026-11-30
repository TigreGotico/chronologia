"""German "ein Arbeitstag" and "Morgen" the land unit name no date.

"ein Arbeitstag in der Pflege" talks about any working day; "in einem
Arbeitstag" counts one.  "mehrere Morgen Ackerland" counts land, not
tomorrow.  Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, nomatch, start, start_end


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


# "eins" is the numeral, not the article: "um eins morgen" is 01:00 on Wed
# 2017-06-28, the day after the anchor.
@pytest.mark.parametrize("text", [
    "Wir sehen uns um eins morgen",
    "Wir treffen uns um eins morgen",
])
def test_numeral_eins_before_morgen_reads_clock(text):
    assert start(text) == ad(datetime(2017, 6, 28, 1, 0))


@pytest.mark.parametrize("text", ["eins morgen", "Treffpunkt eins morgen"])
def test_numeral_eins_before_morgen_reads_tomorrow(text):
    assert start(text) == ad(datetime(2017, 6, 28))


def test_until_eins_morgen_ends_after_tomorrow():
    # from the anchor to the end of Wed 2017-06-28
    assert start_end("Bis eins morgen") == (ad(datetime(2017, 6, 27, 13, 4)),
                                            ad(datetime(2017, 6, 29)))
