"""Open issue #1941: an Asturian count pair behind "les" reads as a clock."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


@pytest.mark.xfail(strict=True, reason="#1941")
def test_two_counts_behind_les_are_no_clock():
    assert extract_timespan("les 20 y 30 persones", "ast",
                            datetime(2026, 6, 1)) is None
