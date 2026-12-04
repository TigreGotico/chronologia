"""A range, an open range and a composed reading carry the reasons of the
readings they are built from, and ``refuse`` applies to them.

The anchor is Friday 2026-12-04 10:00.  A day and month with no year that
lies before the anchor in the year falls in 2027, so "2 de mayo" is
2027-05-02.  A span end is exclusive: "5 de junio" ends on 2027-06-06.  An
open range "since X" runs from X in the past up to the anchor.

With ``refuse``, the words of a refused endpoint are no date.  The expected
value is the reading of the same text with those words replaced by a place
name that holds no date ("calle Mayor", "via Roma").
"""
from datetime import datetime

import pytest

from chronologia import (Reason, extract_candidates, extract_timespan,
                         extract_timespans)

ANCHOR = datetime(2026, 12, 4, 10)
PLACE = frozenset({Reason.LOCATION_NAME})
ALL = frozenset(Reason)


def _days(got):
    s, e = got.span.start, got.span.end
    return ((s.year, s.month, s.day, s.hour), (e.year, e.month, e.day, e.hour))


RANGES = [
    ("es", "desde la calle 2 de mayo hasta el 5 de junio",
     ((2027, 5, 2, 0), (2027, 6, 6, 0))),
    ("it", "dalla via 20 settembre al 4 novembre",
     ((2027, 9, 20, 0), (2027, 11, 5, 0))),
    ("pt-PT", "da avenida 25 de abril até à rua 1 de maio",
     ((2027, 4, 25, 0), (2027, 5, 2, 0))),
]


@pytest.mark.parametrize("lang,text,days", RANGES)
def test_range_carries_the_place_reason(lang, text, days):
    got = extract_timespan(text, lang, ANCHOR)
    assert _days(got) == days
    assert got.reasons == PLACE


REFUSED = [
    # "desde ... el 5 de junio": since 5 June 2026, up to the anchor
    ("es", "desde la calle 2 de mayo hasta el 5 de junio",
     "desde la calle Mayor hasta el 5 de junio",
     ((2026, 6, 5, 0), (2026, 12, 4, 10)), "la calle 2 de mayo hasta"),
    # "dalla ... 4 novembre": since 4 November 2026, up to the anchor
    ("it", "dalla via 20 settembre al 4 novembre",
     "dalla via Roma al 4 novembre",
     ((2026, 11, 4, 0), (2026, 12, 4, 10)), "via 20 settembre al"),
]


@pytest.mark.parametrize("lang,text,plain,days,rest", REFUSED)
def test_refused_endpoint_leaves_the_other_one(lang, text, plain, days, rest):
    got = extract_timespan(text, lang, ANCHOR, refuse=ALL)
    assert _days(got) == days
    assert got.remainder == rest
    assert got.reasons == frozenset()
    assert _days(extract_timespan(plain, lang, ANCHOR)) == days


def test_both_endpoints_refused_is_none():
    assert extract_timespan("da avenida 25 de abril até à rua 1 de maio",
                            "pt-PT", ANCHOR, refuse=ALL) is None


def test_open_range_since_a_place():
    got = extract_timespan("desde la avenida 25 de mayo", "es", ANCHOR)
    assert _days(got) == ((2026, 5, 25, 0), (2026, 12, 4, 10))
    assert got.reasons == PLACE
    assert extract_timespan("desde la avenida 25 de mayo", "es", ANCHOR,
                            refuse=ALL) is None


def test_open_range_until_a_place():
    got = extract_timespan("até à rua 1 de maio", "pt-PT", ANCHOR)
    assert _days(got) == ((2026, 12, 4, 10), (2027, 5, 2, 0))
    assert got.reasons == PLACE
    assert extract_timespan("até à rua 1 de maio", "pt-PT", ANCHOR,
                            refuse=ALL) is None


@pytest.mark.parametrize("lang,text,days", [
    ("pt-PT", "de 2 de maio a 5 de junho", ((2027, 5, 2, 0), (2027, 6, 6, 0))),
    ("fr", "du 3 au 7 mars", ((2027, 3, 3, 0), (2027, 3, 8, 0))),
    ("en", "from May 2 to June 5", ((2027, 5, 2, 0), (2027, 6, 6, 0))),
])
@pytest.mark.parametrize("refuse", [frozenset(), ALL])
def test_range_with_no_place_is_the_same(lang, text, days, refuse):
    got = extract_timespan(text, lang, ANCHOR, refuse=refuse)
    assert _days(got) == days
    assert got.remainder == ""
    assert got.reasons == frozenset()


def test_day_and_clock_after_a_place_carry_the_reason():
    got = extract_timespan("na avenida 25 de abril às 10h", "pt-PT", ANCHOR)
    assert _days(got) == ((2027, 4, 25, 10), (2027, 4, 25, 10))
    assert got.span.start.minute == 0 and got.span.end.minute == 1
    assert got.reasons == PLACE
    assert extract_candidates("na avenida 25 de abril às 10h", "pt-PT",
                              ANCHOR)[0].reasons == PLACE


@pytest.mark.parametrize("lang,text,place", [
    ("es", "desde la calle 2 de mayo hasta el 5 de junio", "2 de mayo"),
    ("it", "dalla via 20 settembre al 4 novembre", "20 settembre"),
    ("pt-PT", "da avenida 25 de abril até à rua 1 de maio", "25 de abril"),
])
def test_every_api_agrees_under_refuse(lang, text, place):
    single = extract_timespan(text, lang, ANCHOR, refuse=ALL)
    top = extract_candidates(text, lang, ANCHOR, refuse=ALL)
    mentions = extract_timespans(text, lang, ANCHOR, refuse=ALL)
    lo = text.index(place)
    hi = lo + len(place)
    assert all(m.char_span[1] <= lo or hi <= m.char_span[0] for m in mentions)
    if single is None:
        assert top == [] and mentions == []
    else:
        assert top[0].span == single.span
        assert top[0].reasons == frozenset()


def test_candidates_range_carries_the_reason():
    top = extract_candidates("desde la calle 2 de mayo hasta el 5 de junio",
                             "es", ANCHOR)[0]
    assert _days(top) == ((2027, 5, 2, 0), (2027, 6, 6, 0))
    assert top.reasons == PLACE
