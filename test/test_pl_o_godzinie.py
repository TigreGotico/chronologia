"""Polish "o godzinie" before a clock says "at", as the bare "o" does.

Real sentences: Tatoeba (CC BY 2.0 FR), number in the comment.  Each expected
time is computed by hand from the anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text,start,left", [
    ("jutro o godzinie ósmej wieczorem", datetime(2017, 6, 28, 20), ""),
    ("jutro o godzinie 9", datetime(2017, 6, 28, 9), ""),
    ("o godzinie 9 jutro", datetime(2017, 6, 28, 9), ""),
    ("o godzinie 15", datetime(2017, 6, 27, 15), ""),
    ("w piątek o godzinie 9 rano", datetime(2017, 6, 30, 9), ""),
    ("jutro o godzinie dwudziestej", datetime(2017, 6, 28, 20), ""),
    ("15 maja o godzinie 10", datetime(2018, 5, 15, 10), ""),
    # 11135195
    ("Czy ty kończysz zwykle pracę o godzinie 17:30?",
     datetime(2017, 6, 27, 17, 30), "Czy ty kończysz zwykle pracę"),
    # 11135212
    ("Czy zawsze chodzimy spać o godzinie 23:00?",
     datetime(2017, 6, 27, 23), "Czy zawsze chodzimy spać"),
    # 663855
    ("Jestem umówiony z mamą na dworcu o godzinie 16.",
     datetime(2017, 6, 27, 16), "Jestem umówiony z mamą na dworcu"),
])
def test_o_godzinie_opens_a_clock(text, start, left):
    found = extract_timespan(text, "pl", ANCHOR)
    assert found.span.start_datetime == start
    assert found.span.end_datetime == start + timedelta(minutes=1)
    assert found.remainder == left


@pytest.mark.parametrize("text", [
    "rozmawialiśmy o godzinie snu", "o godzinie policyjnej",
    # Tatoeba 1348458
    "Wypożyczymy samochód na godzinę."])
def test_the_hour_noun_alone_is_no_clock(text):
    assert extract_timespan(text, "pl", ANCHOR) is None
