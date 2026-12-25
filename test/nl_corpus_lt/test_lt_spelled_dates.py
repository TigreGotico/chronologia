"""Spelled dates, years and amounts.  Every value is worked out by hand from
the anchor, Tuesday 27 June 2017, 13:04.

The case forms of the ordinals: en.wiktionary.org, declension tables of
penktas, antras and vienuoliktas.
"""
import pytest

from chronologia import extract_duration

from ._corpus import nomatch, parse, start


def first(text):
    s = start(text)
    return s.year, s.month, s.day


@pytest.mark.parametrize("text,date", [
    ("birželio penktą", (2018, 6, 5)),
    ("birželio penktąją", (2018, 6, 5)),
    ("birželio penktą dieną", (2018, 6, 5)),
    ("kovo vienuoliktąją", (2018, 3, 11)),
    ("gruodžio dvidešimt ketvirtąją", (2017, 12, 24)),
    ("gruodžio dvidešimt penktą dieną", (2017, 12, 25)),
    ("2027 m. birželio penktą dieną", (2027, 6, 5)),
    ("du tūkstančiai dvidešimt septintųjų metų birželio penktoji", (2027, 6, 5)),
])
def test_an_ordinal_names_the_day_in_every_case(text, date):
    assert first(text) == date
    assert parse(text)[1] == ""


@pytest.mark.parametrize("text,year", [
    ("du tūkstančiai dvidešimt septintieji metai", 2027),
    ("tūkstantis devyni šimtai aštuonioliktaisiais metais", 1918),
])
def test_an_ordinal_before_the_year_word_is_the_year(text, year):
    span, rest = parse(text)
    assert (span.start.year, span.end.year, rest) == (year, year + 1, "")


@pytest.mark.parametrize("text,date,rest", [
    ("po penkių dienų trečią valandą", (2017, 7, 2), "trečią valandą"),
    ("šiandien, trečią valandą", (2017, 6, 27), "trečią valandą"),
])
def test_an_ordinal_counts_no_hours(text, date, rest):
    """"trečią valandą" is "at three o'clock", and not three hours."""
    assert first(text) == date
    assert parse(text)[1] == rest


def test_an_amount_stays_beside_the_date():
    assert first("sumokėjau du tūkstančius eurų vakar") == (2017, 6, 26)
    assert parse("sumokėjau du tūkstančius eurų vakar")[1] == (
        "sumokėjau du tūkstančius eurų")


def test_a_half_after_su_is_no_length_of_its_own():
    """"dviejų su puse valandos" is two and a half hours, not half an hour."""
    assert extract_duration("po dviejų su puse valandos", "lt") is None


def test_half_past_twelve_takes_the_ordinal():
    s = start("pusė pirmos")
    assert (s.hour, s.minute) == (0, 30)
    nomatch("pusė trečios")
