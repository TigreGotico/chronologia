"""A number mention that starts inside a token closes no range (#1756)."""
from datetime import datetime

import pytest

from chronologia.extract import extract_duration, extract_timespan

ANCHOR = datetime(2026, 12, 5, 10, 30)


@pytest.mark.parametrize("text", [
    "per d'un quart d'ora e mièg",
    "per l'una e mièg e mièg",
])
def test_elided_article_number_does_not_raise(text):
    assert extract_timespan(text, "oc", ANCHOR) is None
    extract_duration(text, "oc")  # no TypeError


def test_range_of_two_mentions_still_reads():
    got = extract_timespan("de dos mil a dos mil diez", "es", ANCHOR)
    assert (got.span.start.year, got.span.end.year) == (2000, 2011)
