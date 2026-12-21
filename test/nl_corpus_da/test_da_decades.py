"""da: spoken decades ("firserne", "i halvfemserne", "slutningen af tresserne").

Den Danske Ordbog glosses "firserne" as the decade 1980-1989 (and the same
pattern for tyverne ... halvfemserne): the definite plural of the tens word
names the ten-year span of the twentieth century, written with no separate
article. The early/mid/late thirds follow the same split the English corpus
asserts for "the early nineties" (1990-1993) and "late 2020s" (2027-2030),
derived by hand: early = first three years, mid = years 3-6, late = last
three years.
"""
import pytest

from ._corpus import start_end, nomatch, AstroDate


@pytest.mark.parametrize("text,y0", [
    ("tyverne", 1920), ("trediverne", 1930), ("fyrrerne", 1940),
    ("halvtredserne", 1950), ("tresserne", 1960), ("halvfjerdserne", 1970),
    ("firserne", 1980), ("halvfemserne", 1990),
    ("i firserne", 1980), ("i tyverne", 1920),
])
def test_decade(text, y0):
    assert start_end(text) == (AstroDate(y0, 1, 1), AstroDate(y0 + 10, 1, 1))


def test_decade_in_a_sentence():
    assert start_end("han blev født i halvfjerdserne") == (
        AstroDate(1970, 1, 1), AstroDate(1980, 1, 1))


@pytest.mark.parametrize("text,y0,y1", [
    ("begyndelsen af firserne", 1980, 1983),
    ("i de tidlige halvfemserne", 1990, 1993),
    ("midten af tresserne", 1963, 1967),
    ("slutningen af halvfemserne", 1997, 2000),
    ("i de sene firserne", 1987, 1990),
])
def test_decade_part(text, y0, y1):
    assert start_end(text) == (AstroDate(y0, 1, 1), AstroDate(y1, 1, 1))


@pytest.mark.parametrize("text", ["firs", "tyve", "halvfems"])
def test_tens_numbers_are_not_decades(text):
    # the bare cardinal is a number, not the decade
    nomatch(text)


# -- digit decades ("1980'erne") ---------------------------------------------
#
# Retskrivningsordbogen writes the decade in digits with an apostrophe before
# the definite plural ending (1980'erne, 80'erne). Before this the engine read
# "1980'erne" as the single year 1980 with "erne" left over -- a wrong span.

@pytest.mark.parametrize("text,y0", [
    ("1980'erne", 1980), ("80'erne", 1980), ("1990'erne", 1990),
    ("2020'erne", 2020), ("1980erne", 1980), ("i 1990'erne", 1990),
])
def test_digit_decade(text, y0):
    assert start_end(text) == (AstroDate(y0, 1, 1), AstroDate(y0 + 10, 1, 1))


@pytest.mark.parametrize("text,y0,y1", [
    ("begyndelsen af 1980'erne", 1980, 1983),
    ("slutningen af 90'erne", 1997, 2000),
])
def test_digit_decade_part(text, y0, y1):
    assert start_end(text) == (AstroDate(y0, 1, 1), AstroDate(y1, 1, 1))


def test_bare_year_is_still_a_year():
    # without the 'erne ending the digits stay the single year they spell
    assert start_end("1980") == (AstroDate(1980, 1, 1), AstroDate(1981, 1, 1))
