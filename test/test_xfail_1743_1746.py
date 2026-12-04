"""Strict xfails for four reader defects.

Each expected value comes from the issue text and the anchor, not from the
library output.  The anchor is Friday 2026-12-04, 10:00.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2026, 12, 4, 10, 0)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='#1743 "at 12 noon" leaves "noon" in the remainder')
def test_en_at_12_noon_remainder():
    r = extract_timespan("meet me at 12 noon", "en", ANCHOR)
    assert r.span.start == datetime(2026, 12, 4, 12, 0)
    assert r.remainder == "meet me"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='#1744 it "stanotte" gives no reading')
def test_it_stanotte_reads_a_night():
    # the issue leaves the direction open: the band of "questa notte"
    # (00:00 of the anchor day) or the night that comes
    r = extract_timespan("ci vediamo stanotte", "it", ANCHOR)
    assert r is not None
    assert r.remainder == "ci vediamo"
    start = r.span.start
    assert (start == datetime(2026, 12, 4, 0, 0)
            or datetime(2026, 12, 4, 18, 0) <= start < datetime(2026, 12, 5, 6, 0))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='#1745 the clock range "15h-17h" gives no reading')
@pytest.mark.parametrize("text, lang", [
    ("reunião das 15h-17h", "pt-PT"),
    ("réunion 15h-17h", "fr"),
])
def test_hour_letter_range_with_hyphen(text, lang):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None
    assert r.span.start == datetime(2026, 12, 4, 15, 0)
    assert (r.span.end.day, r.span.end.hour) == (4, 17)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='#1746 zh "这周四" gives no reading')
def test_zh_spoken_this_week_thursday():
    r = extract_timespan("这周四开会", "zh", ANCHOR)
    assert r is not None
    assert r.span.start == datetime(2026, 12, 3, 0, 0)


def test_zh_written_this_week_thursday():
    r = extract_timespan("本周四开会", "zh", ANCHOR)
    assert r.span.start == datetime(2026, 12, 3, 0, 0)
