"""A word for "except" or "instead of" behind the evening takes it off the clock."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 10, 8)


@pytest.mark.parametrize("lang, clock, words", [
    ("ko", "9시에 오늘 저녁", ("빼고", "말고", "제외하고", "대신", "전에", "까지")),
    ("hi", "9 बजे आज शाम", ("को छोड़कर", "के सिवाय", "के बजाय", "के अलावा")),
    ("bn", "৯টায় আজ সন্ধ্যা", ("ছাড়া",)),
    ("eu", "9etan gaur arratsaldean", ("izan ezik",))])
def test_the_hour_keeps_its_morning(lang, clock, words):
    assert extract_timespan(clock, lang, ANCHOR).span.start.hour == 21
    for word in words:
        start = extract_timespan(f"{clock} {word}", lang, ANCHOR).span.start
        assert (start.day, start.hour) == (10, 9), word


def test_vietnamese_nay_joins_the_part_of_the_day_to_the_clock():
    assert extract_timespan("chiều nay ba giờ", "vi", ANCHOR).span.start.hour == 15
    assert extract_timespan("tối nay 8 giờ", "vi", ANCHOR).span.start.hour == 20
