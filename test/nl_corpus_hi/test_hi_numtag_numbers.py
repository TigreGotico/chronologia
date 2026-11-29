"""Hindi numbers read through numtag.

The ordinals are the headwords of en.wiktionary.org, Category:Hindi ordinal
numbers, each with the three forms of its own ``{{hi-adecl}}`` table
(-आ / -ए / -ई, -वाँ / -वें / -वीं).  पहले is not in the list: it is also the
adverb "before, ago" (en.wiktionary.org, entry "पहले").  Expected dates come
from Python date arithmetic, not from the parser.
"""
from datetime import date, timedelta

import pytest

from ._corpus import ANCHOR, start


def _gap(word, value):
    return pytest.param(word, value, marks=pytest.mark.xfail(
        strict=True, reason="numtag does not read this ordinal form"))


DAY_ORDINALS = [
    ("पहला", 1),
    ("पहली", 1),
    ("दूसरा", 2),
    ("दूसरी", 2),
    ("दूसरे", 2),
    ("तीसरा", 3),
    ("तीसरी", 3),
    ("तीसरे", 3),
    ("चौथा", 4),
    ("चौथी", 4),
    ("चौथे", 4),
    ("पाँचवाँ", 5),
    ("पाँचवीं", 5),
    ("पाँचवें", 5),
    _gap("छठवाँ", 6),
    _gap("छठवीं", 6),
    _gap("छठवें", 6),
    ("छठा", 6),
    ("छठी", 6),
    ("छठे", 6),
    ("सातवाँ", 7),
    _gap("सातवां", 7),
    ("सातवीं", 7),
    ("सातवें", 7),
    ("आठवाँ", 8),
    _gap("आठवां", 8),
    ("आठवीं", 8),
    ("आठवें", 8),
    ("नवाँ", 9),
    ("नवीं", 9),
    _gap("नवें", 9),
    ("नौवाँ", 9),
    ("नौवीं", 9),
    ("नौवें", 9),
    ("दसवाँ", 10),
    ("दसवीं", 10),
    ("दसवें", 10),
    ("ग्यारहवाँ", 11),
    ("ग्यारहवीं", 11),
    ("ग्यारहवें", 11),
    ("बारहवाँ", 12),
    ("बारहवीं", 12),
    ("बारहवें", 12),
    ("तेरहवाँ", 13),
    ("तेरहवीं", 13),
    ("तेरहवें", 13),
    ("चौदहवाँ", 14),
    ("चौदहवीं", 14),
    ("चौदहवें", 14),
    ("पंद्रहवाँ", 15),
    ("पंद्रहवीं", 15),
    _gap("पंद्रहवें", 15),
    _gap("पन्दरहवाँ", 15),
    _gap("पन्दरहवीं", 15),
    _gap("पन्दरहवें", 15),
    ("पन्द्रहवाँ", 15),
    _gap("पन्द्रहवीं", 15),
    ("पन्द्रहवें", 15),
    ("सोलहवाँ", 16),
    ("सोलहवीं", 16),
    ("सोलहवें", 16),
    _gap("सत्तरहवाँ", 17),
    _gap("सत्तरहवीं", 17),
    _gap("सत्तरहवें", 17),
    ("सत्रहवाँ", 17),
    ("सत्रहवीं", 17),
    ("सत्रहवें", 17),
    ("अठारहवाँ", 18),
    ("अठारहवीं", 18),
    ("अठारहवें", 18),
    ("उन्नीसवाँ", 19),
    ("उन्नीसवीं", 19),
    ("उन्नीसवें", 19),
    ("बीसवाँ", 20),
    ("बीसवीं", 20),
    ("बीसवें", 20),
    ("इक्कीसवाँ", 21),
    ("इक्कीसवीं", 21),
    ("इक्कीसवें", 21),
    ("बाईसवाँ", 22),
    ("बाईसवीं", 22),
    ("बाईसवें", 22),
    ("तेईसवाँ", 23),
    ("तेईसवीं", 23),
    ("तेईसवें", 23),
    ("चौबीसवाँ", 24),
    ("चौबीसवीं", 24),
    ("चौबीसवें", 24),
    ("पच्चीसवाँ", 25),
    ("पच्चीसवीं", 25),
    ("पच्चीसवें", 25),
    ("छब्बीसवाँ", 26),
    ("छब्बीसवीं", 26),
    ("छब्बीसवें", 26),
    ("सत्ताईसवाँ", 27),
    ("सत्ताईसवीं", 27),
    ("सत्ताईसवें", 27),
    ("अट्ठाईसवाँ", 28),
    ("अट्ठाईसवीं", 28),
    ("अट्ठाईसवें", 28),
    ("उनतीसवाँ", 29),
    ("उनतीसवीं", 29),
    ("उनतीसवें", 29),
    ("तीसवाँ", 30),
    ("तीसवीं", 30),
    ("तीसवें", 30),
    _gap("इकत्तीसवाँ", 31),
    _gap("इकत्तीसवीं", 31),
    _gap("इकत्तीसवें", 31),
]


@pytest.mark.parametrize("word,day", DAY_ORDINALS)
def test_ordinal_day_of_month(word, day):
    """"<ordinal> मार्च" is that day of the next March after the anchor."""
    s = start(f"{word} मार्च")
    assert (s.year, s.month, s.day) == (2018, 3, day)


@pytest.mark.parametrize("text,days", [
    ("क्रिसमस से दो दिन पहले", 2), ("नए साल से तीन दिन पहले", 3),
])
def test_ago_marker_is_not_the_ordinal_one(text, days):
    """numtag reads पहले as the ordinal 1; here it is "before"."""
    holiday = date(2017, 12, 25) if "क्रिसमस" in text else date(2018, 1, 1)
    s = start(text)
    assert (s.year, s.month, s.day) == (holiday - timedelta(days=days)).timetuple()[:3]


@pytest.mark.parametrize("text,hours", [
    ("ढाई दिन बाद", 60), ("डेढ़ घंटे बाद", 1.5),
])
def test_half_numbers_before_a_unit_are_counts(text, hours):
    """डेढ़ is 1.5 and ढाई is 2.5 before a unit (en.wiktionary.org, entries
    "डेढ़" and "ढाई"); alone they name the clock times 01:30 and 02:30."""
    s = start(text)
    expected = ANCHOR + timedelta(hours=hours)
    assert (s.year, s.month, s.day, s.hour, s.minute) == (
        expected.year, expected.month, expected.day, expected.hour,
        expected.minute)

