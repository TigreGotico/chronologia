"""A Romanian half and season year, and a Portuguese era year after "em".

Anchor Tuesday 2026-03-10 13:00: half an hour later is 13:30.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 3, 10, 13)


@pytest.mark.parametrize("text", ["peste o jumătate de oră",
                                  "peste o jumatate de ora"])
def test_ro_half_hour_offset(text):  # #1191
    got = extract_timespan(text, "ro", ANCHOR)
    assert got.span.start.datetime() == datetime(2026, 3, 10, 13, 30)
    assert got.remainder == ""


@pytest.mark.parametrize("text,month", [("primăvara anului 2027", 3),
                                        ("vara anului 2027", 6)])
def test_ro_season_of_a_year(text, month):  # #1510
    got = extract_timespan(text, "ro", ANCHOR)
    assert got.span.start.datetime() == datetime(2027, month, 1)
    assert got.remainder == ""


def test_pt_em_before_an_era_year_is_read():  # #1581
    got = extract_timespan("em 44 a.C.", "pt-PT", ANCHOR)
    assert (got.span.start.year, got.remainder) == (-43, "")
