"""The spoken form of a Slovak date, clock time and year.

The expected values are written by hand from the sources that
chronologia/locale/sk/spoken.json quotes: 'prvého januára', 'Desať pätnásť',
'Deväť hodín', 'Štvrť na dve', 'pol jednej', 'Trištvrte na dve'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS_24 = [
    "nula hodín", "jedna hodina", "dve hodiny", "tri hodiny",
    "štyri hodiny", "päť hodín", "šesť hodín", "sedem hodín", "osem hodín",
    "deväť hodín", "desať hodín", "jedenásť hodín", "dvanásť hodín",
    "trinásť hodín", "štrnásť hodín", "pätnásť hodín", "šestnásť hodín",
    "sedemnásť hodín", "osemnásť hodín", "devätnásť hodín",
    "dvadsať hodín", "dvadsaťjeden hodín", "dvadsaťdva hodín",
    "dvadsaťtri hodín"]


@pytest.mark.parametrize("tag", ["sk", "sk-SK"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (1984, "tisícdeväťstoosemdesiatštyri"),
    (2000, "dvetisíc"),
    (2005, "dvetisícpäť"),
    (2026, "dvetisícdvadsaťšesť"),
])
def test_year(year, expected):
    assert spoken_year("sk", year) == expected


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "prvého januára"),
    (2, 2, "druhého februára"),
    (3, 3, "tretieho marca"),
    (21, 4, "dvadsiateho prvého apríla"),
    (31, 5, "tridsiateho prvého mája"),
    (1, 6, "prvého júna"),
    (2, 7, "druhého júla"),
    (3, 8, "tretieho augusta"),
    (21, 9, "dvadsiateho prvého septembra"),
    (31, 10, "tridsiateho prvého októbra"),
    (1, 11, "prvého novembra"),
    (2, 12, "druhého decembra"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("sk", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "máj"),
    (dict(weekday=6), "nedeľa"),
    (dict(day=7, month=5), "siedmeho mája"),
    (dict(day=4, month=12, year=2026, weekday=4),
     "piatok štvrtého decembra dvetisícdvadsaťšesť"),
])
def test_date(fields, expected):
    assert spoken_date("sk", **fields) == expected


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS_24[hour].rpartition(" ")[0]
    assert [spoken_time("sk", hour, m) for m in (0, 15, 30, 45)] == [
        HOURS_24[hour], word + " pätnásť", word + " tridsať",
        word + " štyridsaťpäť"]


@pytest.mark.parametrize("hour,minute,expected", [
    (5, 26, "päť dvadsaťšesť"),
    (8, 5, "osem hodín päť minút"),
    (1, 2, "jedna hodina dve minúty"),
    (21, 1, "dvadsaťjeden hodín jedna minúta"),
])
def test_odd_minutes(hour, minute, expected):
    assert spoken_time("sk", hour, minute) == expected


@pytest.mark.parametrize("hour,quarter,half,to", [
    (1, "štvrť na dve", "pol druhej", "trištvrte na dve"),
    (2, "štvrť na tri", "pol tretej", "trištvrte na tri"),
    (3, "štvrť na štyri", "pol štvrtej", "trištvrte na štyri"),
    (4, "štvrť na päť", "pol piatej", "trištvrte na päť"),
    (5, "štvrť na šesť", "pol šiestej", "trištvrte na šesť"),
    (6, "štvrť na sedem", "pol siedmej", "trištvrte na sedem"),
    (7, "štvrť na osem", "pol ôsmej", "trištvrte na osem"),
    (8, "štvrť na deväť", "pol deviatej", "trištvrte na deväť"),
    (9, "štvrť na desať", "pol desiatej", "trištvrte na desať"),
    (10, "štvrť na jedenásť", "pol jedenástej", "trištvrte na jedenásť"),
    (11, "štvrť na dvanásť", "pol dvanástej", "trištvrte na dvanásť"),
    (12, "štvrť na jednu", "pol jednej", "trištvrte na jednu"),
])
def test_phrase_quarters(hour, quarter, half, to):
    assert [spoken_time("sk", hour, m, clock="12h", style="phrase")
            for m in (15, 30, 45)] == [quarter, half, to]


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "polnoc"),
    (12, 0, "poludnie"),
    (2, 0, "dve hodiny v noci"),
    (8, 0, "osem hodín ráno"),
    (10, 15, "desať pätnásť dopoludnia"),
    (15, 0, "tri hodiny popoludní"),
    (21, 0, "deväť hodín večer"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("sk", hour, minute, clock="12h",
                       period=True) == expected


def test_no_units_style():
    with pytest.raises(UnsupportedForm):
        spoken_time("sk", 8, 5, style="units")
