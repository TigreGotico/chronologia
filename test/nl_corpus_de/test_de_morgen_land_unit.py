"""German "Morgen" the land unit names no date.

"mehrere Morgen Ackerland" counts land, not tomorrow.  The land unit is a
noun and has a capital; lower-case "morgen" is the adverb "tomorrow".  Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, nomatch, start, start_end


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


# Lower-case "morgen" after a pronoun is the adverb: Wed 2017-06-28.
@pytest.mark.parametrize("text", [
    "Kannst du mir einen morgen mitbringen?",
    "Ich brauche einen morgen",
    "Ich kaufe mir einen morgen",
    "Er bekommt seinen morgen",
    "Sie bringt ihren morgen mit",
    "Ich hole meinen morgen ab",
    "Wir haben einige morgen",
])
def test_adverb_morgen_after_pronoun_reads_tomorrow(text):
    assert start(text) == ad(datetime(2017, 6, 28))


def test_adverb_morgen_with_clock_reads():
    assert start("Ich schicke dir einen morgen um 10") == ad(datetime(2017, 6, 28, 10))


def test_adverb_morgen_frueh_reads():
    # "morgen früh" is the early morning of Wed 2017-06-28; dev opens it at 05:00
    assert start("Ich repariere meinen morgen früh") == ad(datetime(2017, 6, 28, 5))
