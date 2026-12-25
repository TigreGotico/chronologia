"""Two independent systems decide the form of a counted Latvian noun.

The first is government by a duration marker: "pirms" and "pēc" put their
phrase in the dative, and the unit noun is the genitive SINGULAR when the
numeral ends in 1 and is not 11, the DATIVE PLURAL otherwise -- "pirms gada",
"pirms 21 gada", "pirms 11 gadiem", "pirms 20 gadiem".  Note the plural is
the dative (gadiem, dienām), not the genitive plural (gadu, dienu); the two
are distinct in every Latvian declension.

The second is the register split of a bare count: after 11-19 and the round
tens a formal text puts the noun in the genitive plural ("vienpadsmit gadu")
where a colloquial one leaves it in the nominative ("vienpadsmit gadi").  No
source gives a mechanical trigger for which register a text is written in, so
both surfaces are accepted and neither is ever inferred from the input.  The
tests below assert exactly that: both readings resolve, and to the same span.

The gold is the rule itself, written out here by hand before any phrase is
assembled, so a wrong surface in the implementation makes a wrong phrase that
the extractor refuses rather than quietly agrees with.
"""
from datetime import timedelta

import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, ad, nomatch, start

# -- government -------------------------------------------------------------
# The forms: en.wiktionary.org, declension tables of diena, nedēļa, minūte and
# stunda.

@pytest.mark.parametrize("n,noun", [
    (1, "dienas"), (2, "dienām"), (3, "dienām"), (9, "dienām"),
    (10, "dienām"), (11, "dienām"), (12, "dienām"), (19, "dienām"),
    (20, "dienām"), (21, "dienas"), (22, "dienām"), (30, "dienām"),
    (31, "dienas"),
])
def test_days_across_the_government(n, noun):
    assert start(f"pirms {n} {noun}") == ad(ANCHOR - timedelta(days=n))
    assert start(f"pēc {n} {noun}") == ad(ANCHOR + timedelta(days=n))


@pytest.mark.parametrize("n,noun", [
    (1, "nedēļas"), (2, "nedēļām"), (5, "nedēļām"), (11, "nedēļām"),
    (20, "nedēļām"), (21, "nedēļas"),
])
def test_weeks_ago_across_the_government(n, noun):
    assert start(f"pirms {n} {noun}") == ad(ANCHOR - timedelta(weeks=n))


@pytest.mark.parametrize("n,noun", [
    (2, "minūtēm"), (3, "minūtēm"), (11, "minūtēm"), (20, "minūtēm"),
    (21, "minūtes"), (45, "minūtēm"),
])
def test_minutes_ago_across_the_government(n, noun):
    assert start(f"pirms {n} {noun}") == ad(ANCHOR - timedelta(minutes=n))


@pytest.mark.parametrize("n", [2, 3, 12, 30])
def test_hours_ahead_across_the_government(n):
    assert start(f"pēc {n} stundām") == ad(ANCHOR + timedelta(hours=n))


# -- the register split -----------------------------------------------------

@pytest.mark.parametrize("n", [11, 12, 19, 20, 30])
def test_both_registers_read_the_same_offset(n):
    """The genitive plural "gadu" and the dative plural "gadiem" name the same
    moment."""
    assert start(f"pirms {n} gadu") == start(f"pirms {n} gadiem")


@pytest.mark.parametrize("phrase,n", [
    ("pirms vienpadsmit gadiem", 11),
    ("pirms vienpadsmit gadu", 11),
    ("pirms divdesmit gadiem", 20),
    ("pirms divdesmit gadu", 20),
])
def test_spelled_numeral_in_both_registers(phrase, n):
    assert start(phrase).year == ANCHOR.year - n


@pytest.mark.parametrize("phrase,n", [
    ("pirms divām dienām", 2),
    ("pirms trim dienām", 3),
    ("pirms piecām dienām", 5),
    ("pirms desmit dienām", 10),
    ("pirms divdesmit piecām dienām", 25),
])
def test_spelled_dative_numeral_governs_its_noun(phrase, n):
    assert start(phrase) == ad(ANCHOR - timedelta(days=n))


# -- composition ------------------------------------------------------------

@pytest.mark.parametrize("text,value", [
    ("viens", 1), ("divi", 2), ("desmit", 10), ("vienpadsmit", 11),
    ("deviņpadsmit", 19), ("divdesmit", 20), ("divdesmit pieci", 25),
    ("deviņdesmit deviņi", 99), ("simts", 100), ("simts divdesmit pieci", 125),
    ("divi simti", 200), ("trīs simti", 300),
    ("tūkstotis", 1000), ("divi tūkstoši", 2000),
    ("divi tūkstoši divdesmit pieci", 2025),
])
def test_a_spelled_count(text, value):
    length, rest = extract_duration(f"{text} minūtes", "lv")
    assert (length.total_seconds(), rest) == (value * 60, "")


def test_a_teen_never_continues_a_run():
    """11-19 are whole numerals: "divdesmit vienpadsmit" is not 31, and not a
    number at all."""
    nomatch("pirms divdesmit vienpadsmit dienām")
