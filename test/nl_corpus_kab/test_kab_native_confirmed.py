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


@pytest.mark.parametrize("text, start, end", [
    ("send iḍelli", datetime(2026, 12, 21), datetime(2026, 12, 22)),
    ("ixef n useggas amaynut", datetime(2027, 1, 1), datetime(2027, 1, 2)),
    # 10 Dhu al-Hijja 1448
    ("lɛid ameqran", datetime(2027, 5, 16), datetime(2027, 5, 17)),
])
def test_date_span(text, start, end):
    span = extract_timespan(text, "kab", anchor=NOW).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


def test_autumn_in_summer():
    span = extract_timespan("lexrif", "kab", anchor=datetime(2017, 6, 27)).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2017, 9, 1), datetime(2017, 12, 1))


@pytest.mark.parametrize("text", [
    "snat n ddqayeq", "nnefṣ n ssaɛa", "ṛbeɛ n ssaɛa",
])
def test_length_is_fully_read(text):
    assert extract_duration(text, "kab").remainder == ""


@pytest.mark.parametrize("separator", [", ", " "])
@pytest.mark.parametrize("hour", ["ɣef lxemsa", "ɣef lxemsa n tmeddit"])
@pytest.mark.parametrize("length, minutes", [
    ("nnefṣ n ssaɛa", 30), ("ṛbeɛ n ssaɛa", 15), ("snat n ddqayeq", 2),
])
def test_length_after_a_clock(hour, separator, length, minutes):
    # at five, half an hour
    result = extract_duration(hour + separator + length, "kab")
    assert (result.duration, result.remainder) == (timedelta(minutes=minutes), hour)


# Dallet 1982, Dictionnaire kabyle-français, p. 552: "ttlata u nnefṣ, trois
# heures et demi".  A lone hour takes the next reading after 10:00.
@pytest.mark.parametrize("text, hour, minute", [
    ("ɣef lxemsa u nnefṣ", 17, 30),
    ("ɣef lɛecṛa u nnefṣ n ṣṣbeḥ", 10, 30),
    ("ɣef tlata u nnefṣ n tmeddit", 15, 30),
    ("ɣef lxemsa u ṛbeɛ", 17, 15),
])
def test_half_past_the_hour(text, hour, minute):
    result = extract_timespan(text, "kab", anchor=NOW)
    assert result.span.start.datetime() == datetime(2026, 12, 23, hour, minute)
    assert result.remainder == ""


# Dallet 1982, p. 552: "d argaz u nnefṣ", a man and a half.
@pytest.mark.parametrize("text, expected", [
    ("yiwet n ssaɛa u nnefṣ", timedelta(hours=1, minutes=30)),
    ("snat n sswayeɛ u nnefṣ", timedelta(hours=2, minutes=30)),
    ("yiwet n ssaɛa u ṛbeɛ", timedelta(hours=1, minutes=15)),
    ("yiwet n ssaɛa u xemsa n ddqayeq", timedelta(hours=1, minutes=5)),
])
def test_length_and_a_part(text, expected):
    result = extract_duration(text, "kab")
    assert (result.duration, result.remainder) == (expected, "")


# Dallet 1982, p. 176: "sell-iḍelli / seld-iḍelli, avant-hier".
@pytest.mark.parametrize("text", ["seld iḍelli", "sell-iḍelli", "send-iḍelli"])
def test_day_before_yesterday_variants(text):
    result = extract_timespan(text, "kab", anchor=NOW)
    assert result.span.start.datetime() == datetime(2026, 12, 21)
    assert result.remainder == ""
