"""Each sentence of ``known_failures.tsv`` is a strict xfail that names its open issue.

The change that repairs a reading makes the run red, and moves the row to a test of its own.
"""
import csv
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans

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


TUESDAY, JUNE = datetime(2017, 6, 27, 13, 4), datetime(2026, 6, 10, 9)


@pytest.mark.parametrize("lang, now, text, start", [
    pytest.param(lang, now, text, start, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=f"{URL}{issue}"))
    for issue, lang, now, text, start in [
        (2715, "da", JUNE, "hver nat klokken 23 indtil december",
         JUNE.replace(hour=23)),
        (2715, "de", JUNE, "jede nacht um 23 uhr bis dezember",
         JUNE.replace(hour=23)),
        (2715, "fy", JUNE, "elke nacht om 23 oere oant desimber",
         JUNE.replace(hour=23)),
        (2715, "nb", JUNE, "hver natt klokka 23 til desember",
         JUNE.replace(hour=23)),
        (2715, "nl", JUNE, "elke nacht om 23 uur tot december",
         JUNE.replace(hour=23)),
        (2715, "nn", JUNE, "kvar natt klokka 23 til desember",
         JUNE.replace(hour=23)),
        (2715, "sv", JUNE, "varje natt klockan 23 till december",
         JUNE.replace(hour=23)),
        (2684, "az", TUESDAY, "Bu gün günorta saat üçdə müdirlə görüşü təyin etdim, unutma.",
         TUESDAY.replace(hour=15, minute=0)),
        (2684, "az", TUESDAY, "Həkimlə görüşü bu gün günorta saat üçə təyin etdim, gecikməsən yaxşı olar.",
         TUESDAY.replace(hour=15, minute=0)),
        (2684, "az", TUESDAY, "Kitabxanadakı şeir axşamı bu gün günorta saat üçdən altıya qədər davam edəcək.",
         TUESDAY.replace(hour=15, minute=0)),
    ]])
def test_the_list_has_one_time(lang, now, text, start):
    assert [found.span.start.datetime() for found in extract_timespans(text, lang, now)] == [start]


def test_every_day_before_friday_is_a_rule():
    """``extract_timespan`` reads one wrong day here (#2675), and the rule is right."""
    found = extract_recurrence("every day before friday", "en", datetime(2026, 6, 1, 9))
    assert str(found.recurrence) == "FREQ=DAILY;UNTIL=20260605T000000"


def test_each_row_names_an_issue():
    assert all(row["issue"].isdigit() for row in ROWS)
    assert len({(row["lang"], row["now"], row["text"]) for row in ROWS}) == len(ROWS)
