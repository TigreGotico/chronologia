"""A part of the day that says "this" is of today, also when it has ended."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

NOW = datetime(2026, 6, 10, 22)


@pytest.mark.parametrize("lang, text, start, end", [
    # https://en.wiktionary.org/wiki/nay: "of the current part of today"
    ("vi", "sáng nay", datetime(2026, 6, 10, 4), datetime(2026, 6, 10, 12)),
    ("vi", "chiều nay", datetime(2026, 6, 10, 12), datetime(2026, 6, 10, 18)),
    ("vi", "ba giờ chiều nay", datetime(2026, 6, 10, 15), datetime(2026, 6, 10, 15, 1)),
    ("vi", "chiều nay ba giờ", datetime(2026, 6, 10, 15), datetime(2026, 6, 10, 15, 1)),
    ("vi", "3 giờ chiều mai", datetime(2026, 6, 11, 15), datetime(2026, 6, 11, 15, 1)),
    ("hr", "večeras", datetime(2026, 6, 10, 18), datetime(2026, 6, 10, 21)),
    ("sr", "вечерас", datetime(2026, 6, 10, 18), datetime(2026, 6, 10, 21)),
    ("en", "is it a soft evening tonight", datetime(2026, 6, 10, 18), datetime(2026, 6, 10, 21)),
    ("en", "friday evening this is nice", datetime(2026, 6, 12, 18), datetime(2026, 6, 12, 21)),
])
def test_this_part_of_today(lang, text, start, end):
    span = extract_timespan(text, lang, NOW).span
    assert (span.start_datetime, span.end_datetime) == (start, end)
