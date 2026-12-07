"""The spoken form of a Swedish date, clock time and year.

The expected values are worked out by hand. Sources are in
chronologia/locale/sv/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["sv", "sv-SE", "sv-SE-x-stockholm"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ['sv-FI', 'no'])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), 'första maj tjugohundratjugosex'),
    (dict(day=2, month=5), 'andra maj'),
    (dict(day=21, month=5), 'tjugoförsta maj'),
    (dict(day=31, month=12, year=1999), 'trettioförsta december nittonhundranittionio'),
    (dict(day=9, month=9, year=2023, weekday=5), 'lördag nionde september tjugohundratjugotre'),
    (dict(day=3), 'tredje'),
    (dict(month=3), 'mars'),
    (dict(month=2, year=2024), 'februari tjugohundratjugofyra'),
    (dict(weekday=6), 'söndag'),
])
def test_dates(fields, expected):
    assert spoken_date("sv", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, 'tjugohundratjugosex'),
    (2023, 'tjugohundratjugotre'),
    (2099, 'tjugohundranittionio'),
    (2001, 'tjugohundraett'),
    (2000, 'tjugohundra'),
    (2100, 'tjugoetthundra'),
    (9999, 'nittioniohundranittionio'),
    (5000, 'femtiohundra'),
    (2999, 'tjugoniohundranittionio'),
    (1099, 'ettusennittionio'),
    (1002, 'ettusentvå'),
    (1999, 'nittonhundranittionio'),
    (1914, 'nittonhundrafjorton'),
    (1900, 'nittonhundra'),
    (1901, 'nittonhundraett'),
    (1100, 'elvahundra'),
    (1066, 'ettusensextiosex'),
    (1000, 'ettusen'),
    (1001, 'ettusenett'),
    (100, 'etthundra'),
    (101, 'etthundraett'),
    (999, 'niohundranittionio'),
    (99, 'nittionio'),
    (72, 'sjuttiotvå'),
    (1, 'ett'),
])
def test_years(year, expected):
    assert spoken_year("sv-SE", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtta'),
    ((8, 5), 'åtta noll fem'),
    ((14, 30), 'fjorton trettio'),
    ((14, 4), 'fjorton noll fyra'),
    ((1, 0), 'ett'),
    ((13, 5), 'tretton noll fem'),
])
def test_digits(clock, expected):
    assert spoken_time("sv", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((8, 0), 'åtta'),
    ((13, 0), 'ett'),
    ((8, 15), 'kvart över åtta'),
    ((8, 30), 'halv nio'),
    ((8, 45), 'kvart i nio'),
    ((12, 30), 'halv ett'),
    ((11, 45), 'kvart i tolv'),
    ((8, 25), 'fem i halv nio'),
    ((8, 35), 'fem över halv nio'),
    ((8, 40), 'tjugo i nio'),
    ((11, 40), 'tjugo i tolv'),
    ((12, 35), 'fem över halv ett'),
    ((4, 5), 'fem över fyra'),
    ((4, 10), 'tio över fyra'),
    ((4, 20), 'tjugo över fyra'),
    ((4, 50), 'tio i fem'),
    ((5, 55), 'fem i sex'),
    ((8, 18), 'arton minuter över åtta'),
    ((8, 12), 'tolv minuter över åtta'),
    ((1, 22), 'tjugotvå minuter över ett'),
    ((8, 21), 'tjugoen minuter över åtta'),
    ((8, 41), 'nitton minuter i nio'),
    ((8, 57), 'tre minuter i nio'),
    ((5, 57), 'tre minuter i sex'),
    ((11, 58), 'två minuter i tolv'),
    ((8, 2), 'två minuter över åtta'),
    ((7, 25), 'fem i halv åtta'),
    ((7, 35), 'fem över halv åtta'),
    # no source prints one minute or the minutes 31-34 and 36-39
    ((8, 1), 'åtta noll ett'),
    ((8, 59), 'åtta femtionio'),
    ((8, 33), 'åtta trettiotre'),
])
def test_phrase(clock, expected):
    assert spoken_time("sv", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((4, 30), 'halv fem på natten'),
    ((5, 0), 'fem på morgonen'),
    ((9, 15), 'kvart över nio på morgonen'),
    ((10, 0), 'tio på förmiddagen'),
    ((12, 10), 'tio över tolv på eftermiddagen'),
    ((17, 45), 'kvart i sex på eftermiddagen'),
    ((18, 0), 'sex på kvällen'),
    ((0, 0), 'midnatt'),
])
def test_period(clock, expected):
    assert spoken_time("sv", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("sv", 14, 30, style="units"),
    lambda: spoken_time("sv", 14, 30, 5),
    lambda: spoken_time("sv", 14, 30, style="phrase"),
    lambda: spoken_year("sv", 2024, ordinal=True),
    lambda: spoken_date("sv", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("sv", **fields)


def test_standalone_without_data_is_default():
    assert spoken_date("sv", day=7, month=3, year=2024, weekday=3,
                       standalone=True) \
        == spoken_date("sv", day=7, month=3, year=2024, weekday=3)
    assert spoken_time("sv", 7, 5, standalone=True) \
        == spoken_time("sv", 7, 5)
