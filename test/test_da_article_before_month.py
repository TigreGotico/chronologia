"""The da article «en» before a month name is no day of the month (TigreGotico/chronologia#1791)."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "en august skikkelse", "han var en august skikkelse", "en august aften",
    "En August skikkelse", "på en august dag"])
def test_the_article_before_august_names_no_date(text):
    assert extract_timespan(text, "da", ANCHOR) is None


@pytest.mark.parametrize("text, day", [
    ("1. august", 1), ("den 1. august", 1), ("den første august", 1),
    ("1 august 2020", 1), ("første august", 1), ("d. 1 august", 1)])
def test_a_day_of_august_keeps_its_reading(text, day):
    span, _ = extract_timespan(text, "da", ANCHOR)
    assert (span.start.month, span.start.day) == (8, day)
    assert (span.end.month, span.end.day) == (8, day + 1)


@pytest.mark.parametrize("text", ["i august", "hele august"])
def test_the_month_alone_keeps_its_reading(text):
    span, _ = extract_timespan(text, "da", ANCHOR)
    assert (span.start.year, span.start.month, span.start.day) == (2017, 8, 1)
    assert (span.end.month, span.end.day) == (9, 1)
