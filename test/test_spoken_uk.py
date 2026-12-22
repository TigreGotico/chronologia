"""The spoken form of a Ukrainian date, clock time and year.

The expected values are worked out by hand from Batiuk, 'Уживання числівників
для позначення часу і дат' (zno.if.ua, saved in the papers library), whose
examples are quoted in chronologia/locale/uk/spoken.json: 'друге лютого дві
тисячі двадцять шостого року', 'сьома п'ятнадцять', 'сьома година п'ять
хвилин', 'дванадцята година дня'. The apostrophe is U+02BC, as in CLDR and
numtag.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["uk", "uk-UA"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("fields,expected", [
    (dict(day=2, month=2, year=2026),
     "друге лютого дві тисячі двадцять шостого року"),
    (dict(day=8, month=3), "восьме березня"),
    (dict(day=1, month=9), "перше вересня"),
    (dict(day=31, month=12), "тридцять перше грудня"),
    (dict(day=3, month=7), "третє липня"),
    (dict(day=22, month=1, year=1945, weekday=0),
     "понеділок двадцять друге січня тисяча девʼятсот сорок пʼятого року"),
    (dict(month=5), "травень"),
    (dict(weekday=4), "пʼятниця"),
])
def test_date(fields, expected):
    assert spoken_date("uk", **fields) == expected


def test_a_day_in_the_genitive_is_refused():
    with pytest.raises(UnsupportedForm):
        spoken_date("uk", day=2, month=2, case="genitive")


@pytest.mark.parametrize("year,expected", [
    (2026, "дві тисячі двадцять шостого року"),
    (2023, "дві тисячі двадцять третього року"),
    (2020, "дві тисячі двадцятого року"),
    (1945, "тисяча девʼятсот сорок пʼятого року"),
])
def test_year(year, expected):
    assert spoken_year("uk", year) == expected


def test_year_in_the_locative():
    assert spoken_year("uk", 2026, case="locative") == \
        "дві тисячі двадцять шостому році"


@pytest.mark.parametrize("hour,minute,expected", [
    (7, 15, "сьома пʼятнадцять"),
    (7, 30, "сьома тридцять"),
    (7, 45, "сьома сорок пʼять"),
    (7, 55, "сьома пʼятдесят пʼять"),
    (19, 30, "девʼятнадцята тридцять"),
    (17, 30, "сімнадцята тридцять"),
    (13, 30, "тринадцята тридцять"),
    (21, 40, "двадцять перша сорок"),
    (7, 0, "сьома година"),
    (12, 0, "дванадцята година"),
    (7, 5, "сьома година пʼять хвилин"),
    (7, 1, "сьома година одна хвилина"),
    (7, 3, "сьома година три хвилини"),
])
def test_digits(hour, minute, expected):
    assert spoken_time("uk", hour, minute) == expected


def test_hour_zero_on_the_24_hour_clock_is_refused():
    with pytest.raises(UnsupportedForm):
        spoken_time("uk", 0, 0)


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "дванадцята година ночі"),
    (12, 0, "дванадцята година дня"),
    (7, 30, "сьома тридцять ранку"),
    (14, 0, "друга година дня"),
    (21, 0, "девʼята година вечора"),
    (3, 0, "третя година ночі"),
    (1, 0, "перша година ночі"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("uk", hour, minute, clock="12h", period=True) == \
        expected


@pytest.mark.parametrize("style", ["phrase", "units"])
def test_unwritten_styles_are_refused(style):
    with pytest.raises(UnsupportedForm):
        spoken_time("uk", 7, 30, clock="12h", style=style)
