"""The spoken form of a Danish date, clock time and year.

The gold rows are in test/data/spoken_da_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/da/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_da_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    if kind == "year":
        assert spoken_year(tag, fields["year"]) == expected
    else:
        hour, minute = fields.pop("hour"), fields.pop("minute")
        assert spoken_time(tag, hour, minute, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 13


@pytest.mark.parametrize("tag", ["da", "da-DK", "da-DK-x-jutland"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["da-GL", "is"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "første maj to tusind og seksogtyve"),
    (dict(day=2, month=5), "anden maj"),
    (dict(day=21, month=5), "enogtyvende maj"),
    (dict(day=31, month=12, year=1999),
     "enogtredivte december nitten hundrede og nioghalvfems"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "lørdag niende september to tusind og treogtyve"),
    (dict(day=3), "tredje"),
    (dict(month=3), "marts"),
    (dict(month=2, year=2024), "februar to tusind og fireogtyve"),
    (dict(weekday=6), "søndag"),
])
def test_dates(fields, expected):
    assert spoken_date("da", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "to tusind og seksogtyve"), (2000, "to tusind"),
    (1999, "nitten hundrede og nioghalvfems"),
    (1914, "nitten hundrede og fjorten"), (1900, "nitten hundrede"),
    (1901, "nitten hundrede og et"), (2001, "to tusind og et"), (1100, "elleve hundrede"),
    (1066, "tusind og seksogtres"), (1000, "tusind"), (72, "tooghalvfjerds"),
    (21, "enogtyve"), (1, "et")])
def test_years(year, expected):
    assert spoken_year("da-DK", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "otte"), ((8, 5), "otte nul fem"), ((14, 30), "fjorten tredive"),
    ((14, 4), "fjorten nul fire"), ((1, 0), "et"), ((13, 5), "tretten nul fem")])
def test_digits(clock, expected):
    assert spoken_time("da", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), "otte"), ((13, 0), "et"), ((8, 5), "fem over otte"),
    ((8, 15), "kvart over otte"), ((8, 20), "tyve over otte"),
    ((8, 25), "fem i halv ni"), ((8, 30), "halv ni"),
    ((8, 35), "fem over halv ni"), ((8, 40), "tyve i ni"),
    ((8, 45), "kvart i ni"), ((8, 55), "fem i ni"),
    ((12, 30), "halv et"), ((11, 45), "kvart i tolv"),
    ((8, 4), "otte nul fire"), ((8, 12), "otte tolv"), ((8, 31), "otte enogtredive"),
    ((8, 50), "otte halvtreds"),
])
def test_phrase(clock, expected):
    assert spoken_time("da", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), "halv fem om natten"),
    ((5, 0), "fem om morgenen"),
    ((9, 15), "kvart over ni om morgenen"),
    ((9, 30), "halv ti om formiddagen"),
    ((12, 0), "middag"),
    ((12, 10), "tolv ti om eftermiddagen"),
    ((17, 45), "kvart i seks om eftermiddagen"),
    ((17, 55), "fem i seks om eftermiddagen"),
    ((18, 0), "seks om aftenen"),
    ((0, 0), "tolv om natten"),
])
def test_period(clock, expected):
    assert spoken_time("da", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("da", 14, 30, style="units"),
    lambda: spoken_time("da", 14, 30, 5),
    lambda: spoken_time("da", 14, 30, style="phrase"),
    lambda: spoken_year("da", 2024, ordinal=True),
    lambda: spoken_date("da", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("da", **fields)


# CLDR da full date format: "EEEE 'den' d. MMMM y".
@pytest.mark.parametrize("fields,expected", [
    (dict(day=4, month=3, weekday=2), "onsdag den fjerde marts"),
    (dict(day=4, month=3, year=2026, weekday=2),
     "onsdag den fjerde marts to tusind og seksogtyve"),
    (dict(day=4, month=3), "fjerde marts"),
    (dict(weekday=2), "onsdag"),
])
def test_standalone_date(fields, expected):
    assert spoken_date("da-DK", **fields, standalone=True) == expected


def test_default_date_has_no_den():
    assert spoken_date("da", day=4, month=3, weekday=2) == "onsdag fjerde marts"
