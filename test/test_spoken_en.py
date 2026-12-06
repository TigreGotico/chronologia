"""The spoken form of an English date, clock time and year.

The gold rows are in test/data/spoken_en_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/en/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_en_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    write = {"date": spoken_date, "year": spoken_year}.get(kind, spoken_time)
    if kind == "time":
        args = (fields.pop("hour"), fields.pop("minute"))
    elif kind == "year":
        args = (fields.pop("year"),)
    else:
        args = ()
    assert write(tag, *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 45


@pytest.mark.parametrize("tag", ["en", "en-US", "en-GB", "en-AU", "en-CA",
                                 "en-IN", "en-GB-x-scouse"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["en-IE", "en-NZ", "en-ZA"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("tag,fields,expected", [
    ("en-US", dict(day=1, month=5, year=2026), "May first twenty twenty-six"),
    ("en-CA", dict(day=1, month=5, year=2026), "May first twenty twenty-six"),
    ("en", dict(day=1, month=5, year=2026), "May first twenty twenty-six"),
    ("en-GB", dict(day=1, month=5, year=2026),
     "first of May twenty twenty-six"),
    ("en-AU", dict(day=2, month=5), "second of May"),
    ("en-IN", dict(day=31, month=12, year=1999),
     "thirty-first of December nineteen ninety-nine"),
    ("en-GB", dict(month=5, year=2026), "May twenty twenty-six"),
    ("en-GB", dict(month=3), "March"),
    ("en-GB", dict(day=3), "third"),
    ("en-US", dict(weekday=6), "Sunday"),
    ("en-US", dict(day=9, month=9, year=2023, weekday=5),
     "Saturday September ninth twenty twenty-three"),
    ("en-GB", dict(day=9, month=9, year=2023, weekday=5),
     "Saturday ninth of September twenty twenty-three"),
    ("en-GB", dict(day=21, month=6), "twenty-first of June"),
    ("en-GB", dict(day=22, month=6), "twenty-second of June"),
])
def test_dates(tag, fields, expected):
    assert spoken_date(tag, **fields) == expected


@pytest.mark.parametrize("year,us,gb", [
    (1, "one", "one"),
    (72, "seventy-two", "seventy-two"),
    (150, "one hundred fifty", "one hundred and fifty"),
    (235, "two thirty-five", "two thirty-five"),
    (911, "nine eleven", "nine eleven"),
    (1000, "one thousand", "one thousand"),
    (1004, "one thousand four", "one thousand and four"),
    (1010, "ten ten", "ten ten"),
    (1050, "ten fifty", "ten fifty"),
    (1066, "ten sixty-six", "ten sixty-six"),
    (1234, "twelve thirty-four", "twelve thirty-four"),
    (1900, "nineteen hundred", "nineteen hundred"),
    (1901, "nineteen oh-one", "nineteen oh-one"),
    (1919, "nineteen nineteen", "nineteen nineteen"),
    (1999, "nineteen ninety-nine", "nineteen ninety-nine"),
    (2000, "two thousand", "two thousand"),
    (2001, "two thousand one", "two thousand and one"),
    (2009, "two thousand nine", "two thousand and nine"),
    (2010, "twenty ten", "twenty ten"),
    (2026, "twenty twenty-six", "twenty twenty-six"),
    (2099, "twenty ninety-nine", "twenty ninety-nine"),
    (2100, "two thousand one hundred", "two thousand one hundred"),
])
def test_years(year, us, gb):
    assert spoken_year("en-US", year) == us
    assert spoken_year("en-GB", year) == gb


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "zero eight hundred"),
    ((8, 5), "zero eight oh five"),
    ((14, 0), "fourteen hundred"),
    ((14, 30), "fourteen thirty"),
    ((14, 4), "fourteen oh four"),
    ((20, 15), "twenty fifteen"),
    ((0, 0), "zero zero hundred"),
    ((23, 59), "twenty-three fifty-nine"),
])
def test_digits_24h(clock, expected):
    assert spoken_time("en-GB", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "eight o'clock"),
    ((20, 0), "eight o'clock"),
    ((8, 5), "eight oh five"),
    ((13, 30), "one thirty"),
    ((0, 15), "twelve fifteen"),
    ((12, 0), "twelve o'clock"),
])
def test_digits_12h(clock, expected):
    assert spoken_time("en-US", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "eight o'clock"),
    ((8, 1), "one minute past eight"),
    ((8, 5), "five past eight"),
    ((8, 10), "ten past eight"),
    ((8, 15), "quarter past eight"),
    ((8, 17), "seventeen minutes past eight"),
    ((8, 20), "twenty past eight"),
    ((8, 25), "twenty-five past eight"),
    ((8, 30), "half past eight"),
    ((8, 35), "twenty-five to nine"),
    ((8, 38), "twenty-two minutes to nine"),
    ((8, 40), "twenty to nine"),
    ((8, 45), "quarter to nine"),
    ((8, 50), "ten to nine"),
    ((8, 55), "five to nine"),
    ((8, 59), "one minute to nine"),
    ((11, 45), "quarter to twelve"),
    ((12, 45), "quarter to one"),
    ((12, 30), "half past twelve"),
    ((0, 40), "twenty to one"),
    ((17, 22), "twenty-two minutes past five"),
])
def test_phrase(clock, expected):
    for tag in ("en-US", "en-GB"):
        assert spoken_time(tag, *clock, clock="12h",
                           style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "eight o'clock in the morning"),
    ((8, 30), "half past eight in the morning"),
    ((9, 45), "quarter to ten in the morning"),
    ((12, 30), "half past twelve in the afternoon"),
    ((17, 45), "quarter to six in the afternoon"),
    ((18, 0), "six o'clock in the evening"),
    ((20, 10), "ten past eight in the evening"),
    ((21, 0), "nine o'clock at night"),
    ((23, 50), "ten to twelve at night"),
    ((0, 30), "half past twelve in the morning"),
    ((3, 15), "quarter past three in the morning"),
    ((0, 0), "midnight"),
    ((12, 0), "noon"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("en-GB", *clock, clock="12h", style="phrase",
                       period=True) == expected


def test_digits_with_period():
    assert spoken_time("en-US", 14, 5, clock="12h", period=True) \
        == "two oh five in the afternoon"
    assert spoken_time("en-US", 14, 0, clock="12h", period=True) \
        == "two o'clock in the afternoon"


def test_noon_in_australia_is_midday():
    assert spoken_time("en-AU", 12, 0, clock="12h", period=True) == "midday"
    assert spoken_time("en-GB", 12, 0, clock="12h", period=True) == "noon"
    assert spoken_time("en-AU", 0, 0, clock="12h", period=True) == "midnight"


@pytest.mark.parametrize("call", [
    lambda: spoken_time("en", 14, 30, style="units"),
    lambda: spoken_time("en", 14, 30, 5),
    lambda: spoken_time("en", 14, 30, style="phrase"),
    lambda: spoken_time("en", 14, 30, case="dative"),
    lambda: spoken_year("en", 2024, ordinal=True),
    lambda: spoken_date("en", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("en-US", **fields)


# The period follows the clock time (CLDR en: morning1 to 12:00, afternoon1
# 12:00-18:00, evening1 18:00-21:00, night1 from 21:00), not the named hour.
@pytest.mark.parametrize("tag,clock,expected", [
    ("en", (11, 45), "quarter to twelve in the morning"),
    ("en", (23, 45), "quarter to twelve at night"),
    ("en-GB", (17, 45), "quarter to six in the afternoon"),
    ("en-US", (20, 45), "quarter to nine in the evening"),
    ("en", (12, 45), "quarter to one in the afternoon"),
    ("en-US", (17, 31), "twenty-nine minutes to six in the afternoon"),
    ("en-AU", (20, 35), "twenty-five to nine in the evening"),
    ("en-US", (17, 35), "twenty-five to six in the afternoon"),
    ("en-GB", (17, 35), "twenty-five to six in the afternoon"),
    ("en-US", (20, 40), "twenty to nine in the evening"),
    ("en-GB", (20, 59), "one minute to nine in the evening"),
    ("en-GB", (21, 40), "twenty to ten at night"),
    ("en", (12, 15), "quarter past twelve in the afternoon"),
    ("en", (0, 15), "quarter past twelve in the morning"),
])
def test_phrase_period_follows_clock_time(tag, clock, expected):
    assert spoken_time(tag, *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("tag", ["en-IE", "en-NZ", "en-ZA"])
def test_day_first_tags_read_as_en_gb(tag):
    assert spoken_date(tag, day=1, month=1, year=2024) \
        == "first of January twenty twenty-four"
    assert spoken_date(tag, day=1, month=1, year=2024, weekday=0) \
        == "Monday first of January twenty twenty-four"
