# -*- coding: utf-8 -*-
"""A Persian compound written with a space reads as the compound.

The OVOS utterance normalizer turns a zero-width non-joiner into a space, so
"پس‌فردا" arrives as "پس فردا" and "نیمه‌شب" as "نیمه شب".

Every date is worked out by hand from the anchor, Tuesday 2017-06-27 13:04.
The day after tomorrow is 06-29, midnight is the coming one, 06-28 00:00, and
Thursday is 06-29.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

from ._corpus import ANCHOR, LANG

SPACED = [
    ("پس فردا", "پس‌فردا", datetime(2017, 6, 29), datetime(2017, 6, 30)),
    ("پس فردا ساعت ۸", "پس‌فردا ساعت ۸",
     datetime(2017, 6, 29, 8), datetime(2017, 6, 29, 8, 1)),
    ("نیمه شب", "نیمه‌شب",
     datetime(2017, 6, 28), datetime(2017, 6, 28, 0, 1)),
    ("پنج شنبه", "پنج‌شنبه", datetime(2017, 6, 29), datetime(2017, 6, 30)),
]


def _bounds(found):
    return found.span.start.datetime(), found.span.end.datetime()


@pytest.mark.parametrize("spaced,joined,start,end", SPACED)
def test_spaced_compound_reads_as_the_compound(spaced, joined, start, end):
    for text in (spaced, joined):
        found = extract_timespan(text, LANG, ANCHOR)
        assert _bounds(found) == (start, end)
        assert found.remainder == ""
        mentions = extract_timespans(text, LANG, anchor=ANCHOR)
        assert [_bounds(m) for m in mentions] == [(start, end)]
