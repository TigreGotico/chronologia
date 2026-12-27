"""Two counts joined by "and" before a noun of marker_counted_noun.voc (#1940)."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 25, 10, 0)


@pytest.mark.parametrize("lang,text", [
    ("es", "13 y 30 euros"), ("es", "13 y 30 personas"),
    ("gl", "13 e 30 euros"), ("gl", "13 e 30 persoas"),
    ("pt", "13 e 30 euros"), ("pt", "13 e 30 pessoas"),
    pytest.param("it", "13 e 30 euro",
                 marks=pytest.mark.xfail(strict=True, reason="#1940")),
    ("it", "13 e 30 persone"),
])
def test_two_counts_are_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text", [
    ("es", "a las 13 y 30 personas esperan"), ("es", "a las 13 y 30"),
    ("pt", "às 13 e 30"), ("it", "alle 13 e 30"),
])
def test_a_clock_preposition_keeps_the_minutes(lang, text):
    start = extract_timespan(text, lang, ANCHOR).span.start.datetime()
    assert start == datetime(2026, 11, 25, 13, 30)
