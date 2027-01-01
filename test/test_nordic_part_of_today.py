"""Nordic "i" before a part of the day names that part of today, also for a clock."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


@pytest.mark.parametrize("hour", [8, 14, 22])
@pytest.mark.parametrize("lang, text, start", [
    ("da", "klokken 3 i eftermiddag", "2026-06-10 15:00"),
    ("nb", "klokka 3 i ettermiddag", "2026-06-10 15:00"),
    ("nn", "klokka 3 i ettermiddag", "2026-06-10 15:00"),
    ("sv", "klockan 9 i förmiddag", "2026-06-10 09:00"),
    ("nb", "klokka 9 i kveld", "2026-06-10 21:00"),
    ("nb", "i morgen klokka 3 i ettermiddag", "2026-06-11 15:00"),
    ("sv", "i morgon klockan 3 i eftermiddag", "2026-06-11 15:00"),
])
def test_clock(lang, text, start, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.remainder) == (datetime.fromisoformat(start), "")
