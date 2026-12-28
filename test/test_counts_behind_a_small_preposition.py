"""A number behind it "a" or sq "në", or before "euro", counts the next noun: it
"domani fino a 12 persone" is all of tomorrow and not 12:00.

Said on Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHORS = [datetime(2026, 6, 1, hour) for hour in (9, 14, 22)]


def bounds(found):
    return found.span.start_datetime, found.span.end_datetime


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text, day", [
    ("it", "domani fino a 12 persone", 2),
    ("it", "domani una cena a 6 persone", 2),
    ("it", "il 5 giugno a 3 amici", 5),
    ("it", "domani fino a 12 euro", 2),
    ("it", "domani caffè a 1 euro", 2),
    ("fr", "demain café à 1 euro", 2),
    ("ca", "demà a 1 euro", 2),
    ("ca", "demà cafè a 1 euro", 2),
    ("gl", "mañá de 10 a 12 euro", 2),
    ("sq", "nesër në 12 veta", 2),
])
def test_a_count_keeps_the_whole_day(lang, text, day, anchor):
    whole = datetime(2026, 6, day), datetime(2026, 6, day + 1)
    assert bounds(extract_timespan(text, lang, anchor)) == whole
    assert [bounds(m) for m in extract_timespans(text, lang, anchor)] == [whole]


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text", [
    ("it", "fino a 12 persone"),
    ("ca", "de 10 a 12 euro"),
])
def test_a_count_alone_gives_nothing(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text, start, end", [
    ("it", "domani dalle 9 a 12", 9, 12),
    ("it", "domani dalle 9 alle 12 persone in fila", 9, 12),
    ("sq", "nesër në 12", 12, 12),
    ("sq", "takim nesër në 5 me 12 veta", 5, 5),
])
def test_a_clock_stays(lang, text, start, end, anchor):
    assert bounds(extract_timespan(text, lang, anchor)) == (
        datetime(2026, 6, 2, start), datetime(2026, 6, 2, end, 1))
