"""The spoken form of a Bosnian date, clock time, year and length of time.

The expected values are written by hand from the sources that
chronologia/locale/bs/spoken.json quotes: 'petog maja', 'dvije hiljade dvadeset i
četvrte godine', 'jedan i petnaest', 'pola dva', 'petnaest do dva'.
"""
from datetime import date

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)


@pytest.mark.parametrize("tag", ["bs", "bs-BA"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (1984, "hiljadu devetsto osamdeset četvrta"),
    (1985, "hiljadu devetsto osamdeset peta"),
    (1990, "hiljadu devetsto devedeseta"),
    (2000, "dvije hiljadita"),
    (2026, "dvije hiljade dvadeset šesta"),
])
def test_year(year, expected):
    assert spoken_year("bs", year) == expected


def test_year_before_the_era():
    assert spoken_year("bs", 44, era="bc") == "četrdeset četvrta prije nove ere"


@pytest.mark.parametrize("day,month,expected", [
    (14, 1, "četrnaestog januara"),
    (27, 2, "dvadeset sedmog februara"),
    (2, 3, "drugog marta"),
    (3, 4, "trećeg aprila"),
    (5, 5, "petog maja"),
    (1, 6, "prvog juna"),
    (11, 7, "jedanaestog jula"),
    (31, 8, "trideset prvog augusta"),
    (1, 9, "prvog septembra"),
    (23, 10, "dvadeset trećeg oktobra"),
    (25, 11, "dvadeset petog novembra"),
    (4, 12, "četvrtog decembra"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("bs", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=8), "august"),
    (dict(weekday=2), "srijeda"),
    (dict(day=1, month=1, year=1990),
     "prvog januara hiljadu devetsto devedesete godine"),
    (dict(day=15, month=3, year=2024, weekday=4),
     "petak petnaestog marta dvije hiljade dvadeset četvrte godine"),
    (dict(month=3, year=2024), "mart dvije hiljade dvadeset četvrte godine"),
])
def test_date(fields, expected):
    assert spoken_date("bs", **fields) == expected


def test_the_comma_after_the_weekday_of_a_standalone_date():
    assert spoken_date("bs", day=1, month=5, weekday=4, standalone=True) == "petak, prvog maja"


@pytest.mark.parametrize("hour,minute,expected", [
    (1, 0, "jedan sat"),
    (2, 0, "dva sata"),
    (4, 0, "četiri sata"),
    (5, 0, "pet sati"),
    (18, 0, "osamnaest sati"),
    (21, 0, "dvadeset jedan sat"),
    (22, 0, "dvadeset dva sata"),
    (0, 0, "nula sati"),
    (0, 5, "nula i pet"),
    (1, 15, "jedan i petnaest"),
    (14, 30, "četrnaest i trideset"),
    (10, 5, "deset i pet"),
])
def test_digits(hour, minute, expected):
    assert spoken_time("bs", hour, minute) == expected


@pytest.mark.parametrize("hour,quarter,half,to", [
    (1, "jedan i petnaest", "pola dva", "petnaest do dva"),
    (2, "dva i petnaest", "pola tri", "petnaest do tri"),
    (3, "tri i petnaest", "pola četiri", "petnaest do četiri"),
    (4, "četiri i petnaest", "pola pet", "petnaest do pet"),
    (5, "pet i petnaest", "pola šest", "petnaest do šest"),
    (6, "šest i petnaest", "pola sedam", "petnaest do sedam"),
    (7, "sedam i petnaest", "pola osam", "petnaest do osam"),
    (8, "osam i petnaest", "pola devet", "petnaest do devet"),
    (9, "devet i petnaest", "pola deset", "petnaest do deset"),
    (10, "deset i petnaest", "pola jedanaest", "petnaest do jedanaest"),
    (11, "jedanaest i petnaest", "pola dvanaest", "petnaest do dvanaest"),
    (12, "dvanaest i petnaest", "pola jedan", "petnaest do jedan"),
])
def test_phrase_quarters(hour, quarter, half, to):
    assert [spoken_time("bs", hour, m, clock="12h", style="phrase")
            for m in (15, 30, 45)] == [quarter, half, to]


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "ponoć"),
    (12, 0, "podne"),
    (2, 0, "dva sata noću"),
    (7, 0, "sedam sati ujutro"),
    (15, 0, "tri sata poslijepodne"),
    (20, 0, "osam sati navečer"),
    (23, 0, "jedanaest sati navečer"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("bs", hour, minute, clock="12h", period=True) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 1, "nula i jedna minuta"),
    (9, 21, "devet i dvadeset jedna minuta"),
    (14, 1, "četrnaest i jedna minuta"),
    (14, 22, "četrnaest i dvadeset dvije minute"),
    (14, 11, "četrnaest i jedanaest"),
    (14, 12, "četrnaest i dvanaest"),
])
def test_a_minute_with_a_gender_keeps_its_noun(hour, minute, expected):
    assert spoken_time("bs", hour, minute) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (14, 41, "dva i četrdeset jedna minuta"),
    (12, 52, "dvanaest i pedeset dvije minute"),
])
def test_a_phrase_minute_with_a_gender_keeps_its_noun(hour, minute, expected):
    assert spoken_time("bs", hour, minute, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("hour,minute,options", [
    (8, 5, dict(style="units")),
])
def test_a_time_with_no_source_is_refused(hour, minute, options):
    with pytest.raises(UnsupportedForm):
        spoken_time("bs", hour, minute, **options)


@pytest.mark.parametrize("seconds,expected", [
    (300, "pet minuta"),
    (5400, "jedan sat trideset minuta"),
    (60, "jedna minuta"),
    (163, "dvije minute četrdeset tri sekunde"),
    (24 * 3600, "jedan dan"),
    (3 * 24 * 3600 + 21 * 3600, "tri dana dvadeset jedan sat"),
    (1000 * 24 * 3600, "hiljadu dana"),
])
def test_duration(seconds, expected):
    assert spoken_duration("bs", seconds) == expected


@pytest.mark.parametrize("day,expected", [(27, "jučer"), (28, "danas"), (29, "sutra")])
def test_the_days_around_now(day, expected):
    assert spoken_date("bs", day=day, month=12, year=2026, now=date(2026, 12, 28)) == expected
