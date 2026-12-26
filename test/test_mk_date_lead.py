"""Macedonian "во" before a day belongs to the date.

Real sentences: Tatoeba (CC BY 2.0 FR), number in the comment.  Each expected
time is computed by hand from the anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)


@pytest.mark.parametrize("text,start,length,left", [
    ("во петок", datetime(2017, 6, 30), DAY, ""),
    ("во петок во 15:00", datetime(2017, 6, 30, 15), MINUTE, ""),
    ("во петок во 10 навечер", datetime(2017, 6, 30, 22), MINUTE, ""),
    ("во петок во 5 наутро", datetime(2017, 6, 30, 5), MINUTE, ""),
    ("во 10 навечер во петок", datetime(2017, 6, 30, 22), MINUTE, ""),
    # 4105200
    ("Том замина во понеделник.", datetime(2017, 7, 3), DAY, "Том замина"),
    # 4392763
    ("Зафатен сум во сабота.", datetime(2017, 7, 1), DAY, "Зафатен сум"),
    # "во" of a place stays
    ("во собата утре", datetime(2017, 6, 28), DAY, "во собата"),
    ("во Скопје во петок во 10", datetime(2017, 6, 30, 10), MINUTE,
     "во Скопје"),
])
def test_vo_opens_the_date(text, start, length, left):
    found = extract_timespan(text, "mk", ANCHOR)
    assert found.span.start_datetime == start
    assert found.span.end_datetime == start + length
    assert found.remainder == left
