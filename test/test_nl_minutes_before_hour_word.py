"""Dutch "N minuten voor/over H" with a minute noun (#2303)."""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 6, 1, 14, 30)  # Monday afternoon


@pytest.mark.parametrize("text", [
    "tien minuten voor negen",
    "om tien minuten voor negen",
    "om tien minuten voor 9 uur",
])
def test_minutes_before_hour_with_minute_noun(text):
    found = extract_timespan(text, "nl", ANCHOR)
    assert found is not None, text
    assert found.span.start == AstroDate(2026, 6, 1, 20, 50)
    assert found.span.end == AstroDate(2026, 6, 1, 20, 51)
    assert found.remainder == ""


@pytest.mark.parametrize("text,hm", [
    ("tien minuten over negen", (21, 10)),
    ("drie minuten over negen", (21, 3)),
    ("vijf minuten voor half vier", (15, 25)),
    ("tien minuten over half vier", (15, 40)),
])
def test_minute_noun_around_full_and_half_hours(text, hm):
    found = extract_timespan(text, "nl", ANCHOR)
    assert found is not None, text
    assert found.span.start == AstroDate(2026, 6, 1, *hm)
    assert found.remainder == ""
