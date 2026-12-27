"""A range that starts before the part of the day it is on and ends in it: da
"fra 9 til 11 i morgen formiddag", where "formiddag" opens at 10:00.

Said on Tuesday 27 June 2017.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def read(text, lang, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 4))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("hour", (8, 14, 22))
@pytest.mark.parametrize("lang, text, start, end, rest", [
    ("da", "fra 8 til 10 i morgen formiddag", 8, 10, ""),
    ("da", "mellem 9 og 11 i morgen formiddag", 9, 11, ""),
    ("da", "møde fra 9 til 11 i morgen formiddag", 9, 11, "møde"),
    ("nb", "fra 9 til 11 i morgen formiddag", 9, 11, ""),
    ("sv", "från 8 till 10 i morgon förmiddag", 8, 10, ""),
    ("sv", "möte mellan 9 och 11 i morgon förmiddag", 9, 11, "möte"),
    ("de", "von 8 bis 10 morgen Vormittag", 8, 10, ""),
    ("de", "von 9 bis 11 morgen Vormittag", 9, 11, ""),
    ("en", "from 4 to 6 tomorrow morning", 4, 6, ""),
    ("en", "from 11 to 1 tomorrow afternoon", 11, 13, ""),
    # a range that starts inside its band
    ("da", "fra 10 til 11 i morgen formiddag", 10, 11, ""),
    ("da", "fra 2 til 4 i morgen eftermiddag", 14, 16, ""),
    ("en", "from 8 to 10 tomorrow morning", 8, 10, ""),
])
def test_hours_of_tomorrow(lang, text, start, end, rest, hour):
    day = datetime(2017, 6, 28)
    assert read(text, lang, hour) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1),
        rest)


@pytest.mark.parametrize("lang, text, start, end", [
    ("da", "fra 9 til 11 om formiddagen", 9, 11),
    ("sv", "från 9 till 11 på förmiddagen", 9, 11),
    ("en", "from 11 to 1 in the afternoon", 11, 13),
])
def test_a_range_that_is_over_is_of_the_next_day(lang, text, start, end):
    day = datetime(2017, 6, 28)
    assert read(text, lang, 14) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1), "")


@pytest.mark.xfail(strict=True, reason=ISSUE + "2249")
@pytest.mark.parametrize("lang, text, start, end", [
    ("sv", "mellan 8 och 10 i morgon", 8, 10),
    ("sv", "mellan 2 och 4 i morgon", 2, 4),
])
def test_two_bare_hours_behind_between(lang, text, start, end):
    day = datetime(2017, 6, 28)
    assert read(text, lang, 14) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1), "")
