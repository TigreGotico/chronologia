"""Spelled dates and amounts.  Every value is worked out by hand.

The locative of the ordinals: en.wiktionary.org, declension tables of piektais
and pirmais; "pusotrs" (one and a half): the same source.
"""
import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, nomatch, parse, start


@pytest.mark.parametrize("text,month,day", [
    ("piektajā jūnijā", 6, 5),
    ("pirmajā maijā", 5, 1),
    ("divdesmit ceturtajā decembrī", 12, 24),
    ("trīsdesmit pirmajā janvārī", 1, 31),
])
def test_the_locative_ordinal_names_the_day(text, month, day):
    s = start(text)
    assert (s.month, s.day, parse(text)[1]) == (month, day, "")


def test_a_spelled_dateline():
    text = "divi tūkstoši divdesmit septītā gada piektais jūnijs"
    s = start(text)
    assert (s.year, s.month, s.day, parse(text)[1]) == (2027, 6, 5, "")


def test_an_amount_stays_beside_the_date():
    span, rest = parse("samaksāju divus tūkstošus eiro vakar")
    assert (ANCHOR.date() - span.start.datetime().date()).days == 1
    assert rest == "samaksāju divus tūkstošus eiro"


def test_one_and_a_half():
    length, rest = extract_duration("pusotras stundas", "lv")
    assert (length.total_seconds(), rest) == (5400, "")


@pytest.mark.parametrize("text,years", [
    ("pirms diviem simtiem gadu", 200), ("pirms divsimt gadiem", 200),
    ("pirms tūkstoš gadiem", 1000),
])
def test_hundreds_and_a_thousand_years_ago(text, years):
    assert start(text).year == ANCHOR.year - years


def test_the_genitive_year_before_another_word_is_not_the_year():
    """"2017. gada maija" is "of May 2017"."""
    nomatch("2017. gada maija")
