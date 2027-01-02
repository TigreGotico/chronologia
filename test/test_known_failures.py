"""Each sentence of ``known_failures.tsv`` is a strict xfail that names its open issue.

The change that repairs a reading makes the run red, and moves the row to a test of its own.
"""
import csv
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_timespan

URL = "https://github.com/TigreGotico/chronologia/issues/"
with open(Path(__file__).with_name("known_failures.tsv"), encoding="utf-8", newline="") as f:
    ROWS = list(csv.DictReader((line for line in f if not line.startswith("#")),
                               delimiter="\t", quoting=csv.QUOTE_NONE))


def same(moment, expected):
    if "T" not in expected:
        return f"{moment:%Y-%m-%d}" == expected
    return moment == datetime.fromisoformat(expected)


@pytest.mark.parametrize("row", [
    pytest.param(row, id=f"{row['lang']}-{row['text']}", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=f"{URL}{row['issue']}"))
    for row in ROWS])
def test_the_right_reading(row):
    found = extract_timespan(row["text"], row["lang"], datetime.fromisoformat(row["now"]))
    if row["start"] == "none":
        assert found is None
        return
    assert found
    assert same(found.span.start.datetime(), row["start"])
    assert not row["end"] or same(found.span.end.datetime(), row["end"])


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2693")
@pytest.mark.parametrize("text, hour", [
    ("վաղը կեսօրից հետո ժամը 3-ին", 15),
    ("վաղը ժամը 9-ին կեսօրից առաջ", 9),
])
def test_an_armenian_case_ending_belongs_to_its_clock(text, hour):
    found = extract_timespan(text, "hy", datetime(2027, 9, 15, 9))
    assert found.span.start.datetime() == datetime(2027, 9, 16, hour)
    assert found.remainder == ""


def test_each_row_names_an_issue():
    assert all(row["issue"].isdigit() for row in ROWS)
    assert len({(row["lang"], row["now"], row["text"]) for row in ROWS}) == len(ROWS)
