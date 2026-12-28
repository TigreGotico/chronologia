"""The spoken form of a Luxembourgish date, clock time, year and length of time.

The expected values are written by hand from the sources that
chronologia/locale/lb/spoken.json quotes: 'den éischten Abrëll', 'Véierel op néng',
'hallwer dräi', 'dräi Stonne laang', and the n rule of the official orthography.
"""
from datetime import date

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)


@pytest.mark.parametrize("tag", ["lb", "lb-LU"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "éischte Januar"),
    (2, 2, "zweete Februar"),
    (3, 3, "drëtte Mäerz"),
    (4, 4, "véierten Abrëll"),
    (1, 5, "éischte Mee"),
    (7, 6, "siwente Juni"),
    (11, 7, "eelefte Juli"),
    (20, 8, "zwanzegsten August"),
    (21, 9, "eenanzwanzegste September"),
    (31, 10, "eenandrëssegsten Oktober"),
    (30, 11, "drëssegsten November"),
    (24, 12, "véieranzwanzegsten Dezember"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("lb", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=3), "Mäerz"),
    (dict(weekday=1), "Dënschdeg"),
    (dict(day=4), "véierten"),
    (dict(day=8, month=1, year=1942, weekday=3),
     "Donneschdeg aachte Januar nonzénghonnertzweeavéierzeg"),
    (dict(day=4, month=4, weekday=1, standalone=True), "Dënschdeg, de véierten Abrëll"),
    (dict(day=7, month=4, weekday=1, standalone=True), "Dënschdeg, de siwenten Abrëll"),
    (dict(day=8, month=1, weekday=3, standalone=True), "Donneschdeg, den aachte Januar"),
    (dict(day=2, month=6, weekday=1, standalone=True), "Dënschdeg, den zweete Juni"),
])
def test_date(fields, expected):
    assert spoken_date("lb", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1935, "nonzénghonnertfënnefandrësseg"),
    (2000, "zweedausend"),
    (2018, "zweedausenduechtzéng"),
])
def test_year(year, expected):
    assert spoken_year("lb", year) == expected


@pytest.mark.parametrize("hour,expected", [
    (1, "eng Auer"), (2, "zwou Auer"), (7, "siwen Auer"), (8, "aacht Auer"),
    (12, "zwielef Auer"), (20, "zwanzeg Auer"),
])
def test_whole_hour(hour, expected):
    assert spoken_time("lb", hour) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (1, 30, "eng Auer drësseg"), (13, 30, "dräizéng Auer drësseg"), (14, 5, "véierzéng Auer fënnef"),
    (1, 13, "eng Auer dräizéng"), (2, 3, "zwou Auer dräi"),
])
def test_hour_and_minutes(hour, minute, expected):
    assert spoken_time("lb", hour, minute) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (2, 0, "zwou Auer"),
    (2, 5, "fënnef op zwou"),
    (3, 8, "aacht Minutten op dräi"),
    (3, 1, "eng Minutt op dräi"),
    (3, 7, "siwe Minutten op dräi"),
    (3, 10, "zéng op dräi"),
    (9, 15, "Véierel op néng"),
    (2, 20, "zwanzeg op zwou"),
    (2, 25, "fënnef vir hallwer dräi"),
    (2, 30, "hallwer dräi"),
    (12, 30, "hallwer eng"),
    (2, 35, "fënnef op hallwer dräi"),
    (2, 40, "zwanzeg vir dräi"),
    (7, 45, "Véierel vir aacht"),
    (2, 50, "zéng vir dräi"),
    (2, 55, "fënnef vir dräi"),
    (2, 52, "aacht Minutte vir dräi"),
    (2, 41, "nonzéng Minutte vir dräi"),
    (12, 59, "eng Minutt vir eng"),
    (1, 5, "fënnef op eng"),
])
def test_phrase(hour, minute, expected):
    assert spoken_time("lb", hour, minute, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("hour,minute,options", [
    (0, 0, {}), (0, 30, {}), (10, 1, {}), (10, 2, {}),
    (1, 3, {}), (1, 12, {}), (13, 5, dict(clock="12h")),
    (2, 28, dict(clock="12h", style="phrase")),
    (2, 39, dict(clock="12h", style="phrase")),
    (8, 0, dict(clock="12h", period=True)),
    (8, 5, dict(style="units")),
])
def test_a_time_with_no_source_is_refused(hour, minute, options):
    with pytest.raises(UnsupportedForm):
        spoken_time("lb", hour, minute, **options)


@pytest.mark.parametrize("seconds,expected", [
    (300, "fënnef Minutten"),
    (3 * 3600 + 300, "dräi Stonne fënnef Minutten"),
    (3600 + 300, "eng Stonn fënnef Minutten"),
    (93900, "een Dag zwou Stonne fënnef Minutten"),
    (7 * 3600, "siwe Stonnen"),
    (7 * 86400, "siwen Deeg"),
    (2 * 60 + 8, "zwou Minutten aacht Sekonnen"),
])
def test_duration(seconds, expected):
    assert spoken_duration("lb", seconds) == expected


@pytest.mark.parametrize("day,expected", [(27, "gëschter"), (28, "haut"), (29, "muer")])
def test_the_days_around_now(day, expected):
    assert spoken_date("lb", day=day, month=12, year=2026, now=date(2026, 12, 28)) == expected
