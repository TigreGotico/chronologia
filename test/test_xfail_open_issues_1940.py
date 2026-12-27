"""Open issue #1940: two counts joined by "and" before a noun read as a clock."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 25, 10, 0)


@pytest.mark.xfail(strict=True, reason="#1940")
@pytest.mark.parametrize("lang,text", [
    ("es", "13 y 30 euros"), ("es", "13 y 30 personas"),
    ("gl", "13 e 30 euros"), ("gl", "13 e 30 persoas"),
    ("pt", "13 e 30 euros"), ("pt", "13 e 30 pessoas"),
    ("it", "13 e 30 euro"), ("it", "13 e 30 persone"),
])
def test_two_counts_are_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None
