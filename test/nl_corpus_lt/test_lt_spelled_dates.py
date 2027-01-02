"""Days, years and amounts in words, from the table of issue #2133."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)


@pytest.mark.parametrize("text,first,last,rest", [
    ("kovo penktą", (2027, 3, 5), (2027, 3, 6), ""),
    ("kovo penktąją", (2027, 3, 5), (2027, 3, 6), ""),
    ("kovo penktą dieną", (2027, 3, 5), (2027, 3, 6), ""),
    ("kovo 3 dieną", (2027, 3, 3), (2027, 3, 4), ""),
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


@pytest.mark.parametrize("text,first,last", [
    ("pirmasis gegužės pirmadienis", (2027, 5, 3), (2027, 5, 4)),
    ("pirmąjį gegužės pirmadienį", (2027, 5, 3), (2027, 5, 4)),
    ("antrąjį birželio šeštadienį", (2027, 6, 12), (2027, 6, 13)),
    ("trečią birželio sekmadienį", (2027, 6, 20), (2027, 6, 21)),
    ("pirmąjį gegužės savaitgalį", (2027, 5, 1), (2027, 5, 3)),
    ("trečioji gegužės diena", (2027, 5, 3), (2027, 5, 4)),
    ("pirmas gegužės pirmadienis 2028", (2028, 5, 1), (2028, 5, 2)),
])
def test_the_ordinal_ranks_the_noun_after_the_month(text, first, last):
    """"Lietuvoje švenčiama pirmąjį gegužės sekmadienį", lt.wikipedia.org,
    Motinos diena; "Turkija - trečią birželio sekmadienį", Tėvo diena."""
    got, rest = extract_timespan(text, "lt", ANCHOR)
    assert (got.start.year, got.start.month, got.start.day) == first
    assert (got.end.year, got.end.month, got.end.day) == last
    assert rest == ""


@pytest.mark.parametrize("text,day,rest", [
    ("po trijų dienų dešimtą valandą", (2026, 11, 25), "dešimtą valandą"),
    ("šiandien trečią valandą po pietų", (2026, 11, 22),
     "trečią valandą po pietų"),
])
def test_an_ordinal_counts_no_hours(text, day, rest):
    """"dešimtą valandą" is "at ten o'clock", and never ten hours more."""
    got, left = extract_timespan(text, "lt", ANCHOR)
    assert (got.start.year, got.start.month, got.start.day) == day
    assert left == rest


@pytest.mark.parametrize("text,month,rest", [
    # the third meeting of May, and one day in March
    ("trečią gegužės susitikimą", 5, "trečią susitikimą"),
    ("vieną kovo dieną", 3, "vieną dieną"),
])
def test_a_number_before_the_month_is_no_day(text, month, rest):
    got, left = extract_timespan(text, "lt", ANCHOR)
    assert (got.start.year, got.start.month, got.start.day) == (2027, month, 1)
    assert (got.end.year, got.end.month, got.end.day) == (2027, month + 1, 1)
    assert left == rest
