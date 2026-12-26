"""An amount beside every shape of a time expression.

An amount changes no reading: "nililipa milioni mbili wiki iliyopita" is last
week.  The other files of this corpus work out the readings of the time
expressions by hand, so this one takes each expression alone as the expected
value.
"""
import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, nomatch, parse, start

AMOUNTS = ("elfu mbili", "elfu tano", "elfu ishirini na tano", "laki moja", "mia tano", "milioni mbili",
           "milioni 2", "shilingi elfu kumi", "shilingi laki tano")
RELATIVE = [f"{unit} {n} {past}" for unit in ("sekunde", "dakika", "saa", "siku", "wiki")
            for n, past in (("moja", "iliyopita"), ("tatu", "zilizopita"), ("kumi na mbili", "zilizopita"))]
RELATIVE += [f"baada ya {unit} {n}" for unit in ("dakika", "saa", "siku", "wiki") for n in ("mbili", "tano", "5")]
RELATIVE += [f"baada ya {unit} {n}" for unit in ("miezi", "miaka") for n in ("miwili", "mitano", "kumi")]
RELATIVE += ["mwezi mmoja uliopita", "miaka mitatu iliyopita", "saa mbili na nusu iliyopita"]
DATES = ["leo", "jana", "juzi", "kesho", "kesho kutwa", "jana usiku", "kesho asubuhi", "mchana", "Jumatatu",
         "Jumamosi", "Ijumaa iliyopita", "wiki iliyopita", "wiki ijayo", "mwezi huu", "mwezi uliopita",
         "mwaka ujao", "mwaka uliopita", "Machi", "Machi 2020", "Januari 5", "5 Machi 2020", "mwaka 2020",
         "mwaka elfu mbili ishirini", "mwaka wa elfu mbili na ishirini", "mnamo elfu mbili na kumi",
         "Machi elfu mbili ishirini", "kati ya Machi na Mei", "kutoka Machi hadi Mei"]


def reading(text):
    span, length = parse(text), extract_duration(text, "sw", anchor=ANCHOR)
    return (span and (span[0].start, span[0].end)), length and length.duration


@pytest.mark.parametrize("phrase", RELATIVE + DATES)
def test_an_amount_keeps_the_reading_beside_it(phrase):
    alone = reading(phrase)
    assert alone[0] is not None
    for amount in AMOUNTS:
        assert reading(f"nililipa {amount} {phrase}") == alone, amount
        assert reading(f"{phrase} nililipa {amount}") == alone, amount


@pytest.mark.parametrize("text", [
    "mwezi wa kumi", "mwezi wa kumi na mbili", "mwezi wa tatu", "mwaka wa tatu", "siku ya kumi"])
def test_a_ranked_unit_is_no_length(text):
    """"mwezi wa kumi" is October, the tenth month, and no ten months."""
    assert reading(text) == (None, None)


@pytest.mark.parametrize("text", ["siku ya kumi na mbili Desemba", "wiki ya tatu Machi"])
def test_a_ranked_unit_before_a_month_is_no_length(text):
    assert reading(text)[1] is None


def test_an_amount_after_a_month_is_no_year():
    span, rest = parse("Machi elfu tano")
    assert (span.start.year, span.start.month, rest) == (2028, 3, "elfu tano")


@pytest.mark.parametrize("text,days", [
    ("wiki elfu tisini", 630_000), ("wiki laki moja", None), ("siku laki moja", None), ("siku elfu tisini", 90_000),
    ("saa laki moja", 4166), ("dakika laki tisa", 625), ("saa milioni mbili", None)])
def test_the_largest_count_of_a_unit(text, days):
    length = extract_duration(text, "sw", anchor=ANCHOR)
    assert (length and length.duration.days) == days


def test_a_spelled_year_needs_a_year_word_before_other_words():
    """"alitoa elfu mbili na kumi Mombasa" (he gave 2010 in Mombasa) has the
    same shape."""
    assert start("nilihamia elfu mbili na kumi").year == 2010
    assert start("nilihamia mwaka elfu mbili na kumi Mombasa").year == 2010
    nomatch("nilihamia elfu mbili na kumi Mombasa")
