"""A range whose end is an hour with no half of the day: "from 3 in the
afternoon to 5" ends at 17:00.

The languages here have a word for the night that is shorter than the words for
the afternoon.  The values are worked out by hand from Tuesday 27 June 2017 at
13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return (got.span.start_datetime, got.span.end_datetime, got.remainder)


def _at(day, hour, minute=0):
    return datetime(2017, 6, day, hour, minute)


@pytest.mark.parametrize("lang,text", [
    ("pl", "od 3 po południu do 5"),
    ("pt", "das 3 da tarde às 5"),
    ("gl", "das 3 da tarde ás 5"),
    ("ca", "de les 3 de la tarda a les 5"),
    ("sv", "från 3 på eftermiddagen till 5"),
    ("sl", "od 3 popoldne do 5"),
    ("sq", "nga ora 3 pasdite deri në 5"),
    ("ar", "من الساعة 3 مساء إلى 5"),
    ("fa", "از 3 عصر تا 5"),
])
def test_an_afternoon_ends_in_the_afternoon(lang, text):
    assert _read(text, lang) == (_at(27, 15), _at(27, 17, 1), "")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2222")
@pytest.mark.parametrize("lang,text", [
    ("pl", "jutro od 9 do 5"),
    ("pt", "amanhã das 9 às 5"),
    ("gl", "mañá das 9 ás 5"),
    ("ca", "demà de 9 a 5"),
    ("fr", "demain de 9 à 5"),
    ("sv", "imorgon från 9 till 5"),
    ("sl", "jutri od 9 do 5"),
    ("sq", "nesër nga 9 deri në 5"),
    ("ar", "غدا من 9 إلى 5"),
    ("fa", "فردا از 9 تا 5"),
])
def test_a_working_day_ends_in_the_afternoon(lang, text):
    assert _read(text, lang) == (_at(28, 9), _at(28, 17, 1), "")


@pytest.mark.parametrize("lang,text", [
    ("pl", "od 7 rano do 3"),
    ("pt", "das 7 da manhã às 3"),
    ("ca", "de les 7 del matí a les 3"),
    ("sv", "från 7 på morgonen till 3"),
    ("sl", "od 7 zjutraj do 3"),
    ("fa", "از 7 صبح تا 3"),
])
def test_a_morning_ends_in_the_afternoon(lang, text):
    assert _read(text, lang) == (_at(28, 7), _at(28, 15, 1), "")


@pytest.mark.parametrize("lang,text,start,end", [
    ("pl", "od 10 wieczorem do 5", 22, 5),
    ("pl", "od 8 wieczorem do 2", 20, 2),
    ("pl", "od 10 wieczorem do 5 w nocy", 22, 5),
    pytest.param("pl", "od 22 do 6 rano", 22, 6, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason="https://github.com/TigreGotico/chronologia/issues/2223")),
    ("pt", "das 10 da noite às 5", 22, 5),
    ("pt", "das 8 da noite às 2", 20, 2),
    ("pt", "das 10 da noite às 5 da manhã", 22, 5),
    ("gl", "das 10 da noite ás 5", 22, 5),
    ("ca", "de les 10 de la nit a les 5", 22, 5),
    ("sv", "från 10 på kvällen till 5", 22, 5),
    ("sl", "od 10 zvečer do 5", 22, 5),
])
def test_an_evening_ends_after_midnight(lang, text, start, end):
    assert _read(text, lang) == (_at(27, start), _at(28, end, 1), "")


@pytest.mark.parametrize("lang,text", [
    ("pl", "od 10 do 12 stron"),
    ("pl", "od 9 do 5 złotych"),
    ("sv", "från 10 till 12 kilo"),
    ("sl", "od 10 do 12 ljudi"),
    ("pt", "de 10 a 12 quilos"),
    ("fr", "de 10 à 12 personnes"),
])
def test_a_count_is_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,start", [
    ("pl", "od 12 w południe do 3 po południu", 12),
    ("pl", "od 1 po południu do 3 po południu", 13),
    ("pt", "da 1 da tarde às 3 da tarde", 13),
    ("en", "from 1 in the afternoon to 3 in the afternoon", 13),
    ("cs", "od 1 odpoledne do 3 odpoledne", 13),
    ("es", "de la 1 de la tarde a las 3 de la tarde", 13),
])
@pytest.mark.parametrize("hour,day", [(9, 27), (14, 27), (22, 28)])
def test_an_afternoon_that_is_over_is_the_next_one(lang, text, start, hour, day):
    span = extract_timespan(text, lang, _at(27, hour, 4)).span
    assert (span.start_datetime, span.end_datetime) == (
        _at(day, start), _at(day, 15, 1))
