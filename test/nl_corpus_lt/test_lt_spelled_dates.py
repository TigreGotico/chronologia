"""Days, years and amounts in words, from the table of issue #2133."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)


@pytest.mark.parametrize("text,first,last,rest", [
    ("kovo penktą", (2027, 3, 5), (2027, 3, 6), ""),
    ("kovo penktąją", (2027, 3, 5), (2027, 3, 6), ""),
    ("gruodžio dvidešimt penktąją", (2026, 12, 25), (2026, 12, 26), ""),
    ("nuo kovo penktos iki kovo dešimtos", (2027, 3, 5), (2027, 3, 11), ""),
    ("2020 metų kovo pirmą", (2020, 3, 1), (2020, 3, 2), ""),
    ("du tūkstančiai dvidešimt septintųjų metų birželio penktoji",
     (2027, 6, 5), (2027, 6, 6), ""),
    ("sumokėjau du tūkstančius eurų kovo 5 d.", (2027, 3, 5), (2027, 3, 6),
     "sumokėjau du tūkstančius eurų"),
    ("sumokėjau du tūkstančius vakar", (2026, 11, 21), (2026, 11, 22),
     "sumokėjau du tūkstančius"),
])
def test_days_and_amounts(text, first, last, rest):
    got, left = extract_timespan(text, "lt", ANCHOR)
    assert (got.start.year, got.start.month, got.start.day) == first
    assert (got.end.year, got.end.month, got.end.day) == last
    assert left == rest


@pytest.mark.xfail(strict=True, reason="#2664: the ordinal reads as the day")
@pytest.mark.parametrize("text,day", [
    ("pirmasis gegužės pirmadienis", (2027, 5, 3)),
    ("pirmąjį gegužės pirmadienį", (2027, 5, 3)),
    ("antrąjį birželio šeštadienį", (2027, 6, 12)),
])
def test_the_ordinal_ranks_the_weekday(text, day):
    got = extract_timespan(text, "lt", ANCHOR).span
    assert (got.start.year, got.start.month, got.start.day) == day
