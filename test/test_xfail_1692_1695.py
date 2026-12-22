"""Strict xfails for clock readings that resolve to the wrong day or hour.

Each expected value comes from the issue text, not from the library output.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia.extract import extract_timespan

UTC = timezone.utc
ANCHOR_JST_EST = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))
ANCHOR_DE = datetime(2017, 6, 27, 13, 4)


@pytest.mark.xfail(strict=True, reason="#1692 a JST clock rolls by the anchor's wall clock, not JST")
def test_jst_clock_rolls_to_next_day_in_written_zone():
    r = extract_timespan("the call is at 2pm JST", "en", ANCHOR_JST_EST)
    assert r is not None
    assert r.span.start.astimezone(UTC) == datetime(2017, 6, 28, 5, 0, tzinfo=UTC)


@pytest.mark.xfail(strict=True, reason="#1692 an EST clock rolls by the anchor's wall clock, not EST")
def test_est_clock_rolls_to_same_day_in_written_zone():
    r = extract_timespan("the show is at 1pm EST", "en", ANCHOR_JST_EST)
    assert r is not None
    assert r.span.start.astimezone(UTC) == datetime(2017, 6, 27, 18, 0, tzinfo=UTC)


@pytest.mark.xfail(strict=True, reason="#1695 de 'von 12 bis 14 Uhr' starts at midnight, not noon")
def test_de_clock_range_from_12_starts_at_noon():
    r = extract_timespan("von 12 bis 14 Uhr", "de", ANCHOR_DE)
    assert r is not None
    assert r.span.start == datetime(2017, 6, 27, 12, 0)
