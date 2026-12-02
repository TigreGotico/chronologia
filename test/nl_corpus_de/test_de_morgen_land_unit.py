"""German "Morgen" the land unit names no date.

"mehrere Morgen Ackerland" counts land, not tomorrow.  The land unit is a
noun and has a capital; lower-case "morgen" is the adverb "tomorrow".  Anchor Tue 2017-06-27 13:04; gold by calendar arithmetic.
"""
from datetime import datetime

import pytest

from ._corpus import ad, nomatch, parse, start, start_end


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


# A sentence-initial "Morgen" after punctuation, a line break, a tab or a
# dash is the adverb, not the noun after a determiner.  Wed 2017-06-28.
@pytest.mark.parametrize("text,when", [
    ("Ich hole meinen. Morgen um 10 komme ich", datetime(2017, 6, 28, 10)),
    ("Er bringt seinen. Morgen um 9 ist Abgabe", datetime(2017, 6, 28, 9)),
    ("Sie bringt ihren\nMorgen um 9 Treffen", datetime(2017, 6, 28, 9)),
    ("Wir brauchen noch einige. Morgen um 10 kaufen wir sie", datetime(2017, 6, 28, 10)),
    ("Ich habe mehrere. Morgen um 8 zeige ich sie dir", datetime(2017, 6, 28, 8)),
    ("Das war der Letzten. Morgen um 8", datetime(2017, 6, 28, 8)),
    ("Nimm die übrigen. Morgen um 8 Treffen", datetime(2017, 6, 28, 8)),
    ("Nimm die übrigen\nMorgen um 8 Treffen", datetime(2017, 6, 28, 8)),
    ("Ich hole meinen - Morgen um 10", datetime(2017, 6, 28, 10)),
    ("Ich hole meinen\tMorgen um 10", datetime(2017, 6, 28, 10)),
    ("Ich hole meinen  Morgen um 10", datetime(2017, 6, 28, 10)),
    ("Ich hole meinen! Morgen um 10", datetime(2017, 6, 28, 10)),
    ("Ich hole meinen. Morgen früh", datetime(2017, 6, 28, 5)),
    ("Ich hole meinen. Morgen komme ich", datetime(2017, 6, 28)),
    ("Ich hole meinen. Morgen", datetime(2017, 6, 28)),
    ("Wir haben einige. Morgen", datetime(2017, 6, 28)),
    ("Nimm die übrigen.\n\nMorgen beginnt die Woche", datetime(2017, 6, 28)),
])
def test_morgen_after_break_reads_tomorrow(text, when):
    assert start(text) == ad(when)


# Dev reads no date here; the veto must not add a false one (gold 10:00 on
# Wed 2017-06-28).
@pytest.mark.parametrize("text", [
    "Ich kaufe mir einen. Morgen um 10 hole ich ihn ab",
    "Brauchst du einen? Morgen um 10 bringe ich ihn",
    "Hast du einen: Morgen um 10",
    "Hast du einen, Morgen um 10?",
    "Ich habe einen\nMorgen um 10",
])
def test_morgen_after_break_no_false_date(text):
    r = parse(text)
    assert r is None or r.span.start == ad(datetime(2017, 6, 28, 10))
