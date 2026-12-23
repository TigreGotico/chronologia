"""Kabyle forms confirmed by a native speaker (@athmanemokraoui)."""
from datetime import datetime, timedelta

import pytest
from chronologia import extract_duration, extract_timespan

NOW = datetime(2026, 12, 23, 10, 0)


@pytest.mark.parametrize("text", [
    "send iḍelli", "lexrif", "ixef n useggas amaynut", "lɛid ameqran",
])
def test_date_is_fully_read(text):
    result = extract_timespan(text, "kab", anchor=NOW)
    assert result is not None and result.remainder == ""


def test_day_before_yesterday():
    result = extract_timespan("send iḍelli", "kab", anchor=NOW)
    assert f"{result.span.start}".startswith("2026-12-21")


@pytest.mark.parametrize("text, expected", [
    ("snat n ddqayeq", timedelta(minutes=2)),
    ("nnefṣ n ssaɛa", timedelta(minutes=30)),
    ("ṛbeɛ n ssaɛa", timedelta(minutes=15)),
])
def test_duration(text, expected):
    result = extract_duration(text, "kab")
    assert result is not None and result.duration == expected
