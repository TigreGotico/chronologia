"""Italian dates dictated as three bare numbers: "del cinque tre duemilaventisei".

Expected values are worked out by hand from the calendar, never read back from
the parser.  The rows in ``data/it_dictated_dates.tsv`` are synthetic and shaped
on dictated radiology reports.
"""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import (ImpossibleDateError, extract_candidates,
                        extract_timespan, extract_timespans)

ANCHOR = datetime(2026, 4, 21, 10, 0)
#: numtag reads a tens word and a unit word as one number ("trenta quattro"
#: is 34, "venti tre" is 23), so the two never reach the date as two numbers.
FUSED = pytest.mark.xfail(strict=True, reason="numtag joins a tens word and "
                          "a unit word into one number")
ROWS = [
    pytest.param(*row, marks=FUSED) if " trenta quattro " in row[0] else row
    for row in (line.split("\t") for line in
                (Path(__file__).parent / "data" / "it_dictated_dates.tsv")
                .read_text().splitlines() if not line.startswith("#"))][1:]


def _expected(date):
    """The (start, end) a row's date column names."""
    parts = [int(p) for p in date.split("/")]
    if len(parts) == 3:
        day, month, year = parts
        start = datetime(year, month, day)
        return start, start + timedelta(days=1)
    if len(parts) == 2:
        month, year = parts
        return (datetime(year, month, 1),
                datetime(year + month // 12, month % 12 + 1, 1))
    return datetime(parts[0], 1, 1), datetime(parts[0] + 1, 1, 1)


def _read(text):
    result = extract_timespan(text, "it", ANCHOR)
    return result.span.start_datetime, result.span.end_datetime


def _dates(text):
    """The (start, text slice) of each date-sized reading in ``text``."""
    return [(m.span.start_datetime, text[slice(*m.char_span)])
            for m in extract_timespans(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,date,phrase", ROWS)
def test_dictated_rows_value(text, date, phrase):
    assert _read(text) == _expected(date)


@pytest.mark.parametrize("text,date,phrase", ROWS)
def test_dictated_rows_char_span(text, date, phrase):
    start = text.index(phrase)
    for found in (extract_timespans(text, "it", ANCHOR)[0],
                  extract_candidates(text, "it", ANCHOR)[0]):
        assert found.char_span == (start, start + len(phrase))
        assert text[slice(*found.char_span)] == phrase


@pytest.mark.parametrize("text,day", [
    ("del zero cinque zero tre duemilaventisei", datetime(2026, 3, 5)),
    ("del cinque zero tre duemilaventisei", datetime(2026, 3, 5)),
    ("del zero cinque tre duemilaventisei", datetime(2026, 3, 5)),
    ("del primo due duemilaventi", datetime(2020, 2, 1)),
    ("del uno due duemilaventi", datetime(2020, 2, 1)),
    ("del 5 3 2026", datetime(2026, 3, 5)),
    ("del 05 03 2026", datetime(2026, 3, 5)),
    ("del 0 5 0 3 2026", datetime(2026, 3, 5)),
    ("del 31 12 2022", datetime(2022, 12, 31)),
])
def test_zero_one_and_digit_forms(text, day):
    assert _read(text) == (day, day + timedelta(days=1))


@FUSED
def test_tens_word_then_unit_word_is_one_number():
    assert _read("del venti tre duemilaventi") == (datetime(2020, 3, 20),
                                                    datetime(2020, 3, 21))


def test_two_dates_in_one_line():
    text = ("confronto tra il cinque tre duemilaventisei "
            "e il dieci nove duemilaventicinque")
    assert _dates(text) == [(datetime(2026, 3, 5), "cinque tre duemilaventisei"),
                            (datetime(2025, 9, 10),
                             "dieci nove duemilaventicinque")]


def test_two_dates_with_comma():
    text = "del cinque tre duemilaventisei, del dieci nove duemilaventicinque"
    assert [d for d, _ in _dates(text)] == [datetime(2026, 3, 5),
                                             datetime(2025, 9, 10)]


@pytest.mark.parametrize("text", [
    "trentuno due duemilaventi",
    "trenta due duemilaventi",
    "ventinove due duemilaventitre",
])
def test_impossible_day_gives_nothing(text):
    assert extract_timespan(text, "it", ANCHOR) is None


@pytest.mark.parametrize("text,year", [
    ("zero zero uno duemilaventi", 2020),
    ("del tredici tredici duemilaventi", 2020),
    ("del trentadue due duemilaventi", 2020),
])
def test_unreadable_run_keeps_the_year_only_reading(text, year):
    assert _read(text) == (datetime(year, 1, 1), datetime(year + 1, 1, 1))


@pytest.mark.parametrize("text", [
    "del cinque tre",
    "lesione di cinque tre millimetri",
    "tre quattro noduli",
    "cinque tre duemila euro",
    "cinque tre duemilaventi unità",
    "zero sei zero sette zero otto duemilaventisei",
    "zero sei zero sette duemilaventisei 4",
    "cinque tre duemilaventisei noduli",
    "cinque, tre, duemilaventisei",
    "pazienti numero quattro cinque duemilaventi",
])
def test_guards_give_no_day_month_year(text):
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,year", [
    ("cinque tre duemila euro", 2000),
    ("zero sei zero sette zero otto duemilaventisei", 2026),
])
def test_guards_keep_the_dev_reading(text, year):
    assert _read(text) == (datetime(year, 1, 1), datetime(year + 1, 1, 1))


def test_other_languages_do_not_read_spoken_runs():
    result = extract_timespan("on five three 2026", "en", ANCHOR)
    assert result is None or result.span.start_datetime == datetime(2026, 1, 1)


def test_impossible_day_raises_on_request():
    with pytest.raises(ImpossibleDateError):
        extract_timespan("del trentuno due duemilaventi", "it", ANCHOR,
                         impossible="raise")
