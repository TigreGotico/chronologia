"""The spoken form of a Croatian date, clock time and year.

The expected values are written by hand from the sources that
chronologia/locale/hr/spoken.json quotes: 'prvog svibnja tisuću devet stotina
sedamdeset osme', 'četrnaest i trideset', 'dvadeset dva sata', 'pola tri',
'petnaest do devet'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS_24 = [
    "nula sati", "jedan sat", "dva sata", "tri sata", "četiri sata",
    "pet sati", "šest sati", "sedam sati", "osam sati", "devet sati",
    "deset sati", "jedanaest sati", "dvanaest sati", "trinaest sati",
    "četrnaest sati", "petnaest sati", "šesnaest sati", "sedamnaest sati",
    "osamnaest sati", "devetnaest sati", "dvadeset sati",
    "dvadeset jedan sat", "dvadeset dva sata", "dvadeset tri sata"]


@pytest.mark.parametrize("tag", ["hr", "hr-HR"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (1984, "tisuću devetsto osamdeset četvrta"),
    (2000, "dvijetisućita"),
    (2005, "dvije tisuće peta"),
    (2026, "dvije tisuće dvadeset šesta"),
])
def test_year(year, expected):
    assert spoken_year("hr", year) == expected


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "prvog siječnja"),
    (2, 2, "drugog veljače"),
    (3, 3, "trećeg ožujka"),
    (21, 4, "dvadeset prvog travnja"),
    (31, 5, "trideset prvog svibnja"),
    (1, 6, "prvog lipnja"),
    (2, 7, "drugog srpnja"),
    (3, 8, "trećeg kolovoza"),
    (21, 9, "dvadeset prvog rujna"),
    (31, 10, "trideset prvog listopada"),
    (1, 11, "prvog studenoga"),
    (2, 12, "drugog prosinca"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("hr", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "svibanj"),
    (dict(weekday=6), "nedjelja"),
    (dict(day=1, month=5, year=1978),
     "prvog svibnja tisuću devetsto sedamdeset osme"),
    (dict(day=23, month=3, year=2023),
     "dvadeset trećeg ožujka dvije tisuće dvadeset treće"),
    (dict(day=4, month=12, year=2026, weekday=4),
     "petak četvrtog prosinca dvije tisuće dvadeset šeste"),
])
def test_date(fields, expected):
    assert spoken_date("hr", **fields) == expected


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS_24[hour].rpartition(" ")[0]
    assert [spoken_time("hr", hour, m) for m in (0, 15, 30, 45)] == [
        HOURS_24[hour], word + " i petnaest", word + " i trideset",
        word + " i četrdeset pet"]


@pytest.mark.parametrize("hour,minute,expected", [
    (10, 5, "deset i pet"),
    (6, 22, "šest i dvadeset dvije minute"),
    (13, 1, "trinaest i jedna minuta"),
    (22, 16, "dvadeset dva i šesnaest"),
])
def test_odd_minutes(hour, minute, expected):
    assert spoken_time("hr", hour, minute) == expected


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
    assert [spoken_time("hr", hour, m, clock="12h", style="phrase")
            for m in (15, 30, 45)] == [quarter, half, to]


@pytest.mark.parametrize("hour,minute,expected", [
    (8, 50, "deset do devet"),
    (11, 55, "pet do dvanaest"),
    (3, 42, "tri i četrdeset dvije minute"),
])
def test_phrase_minutes(hour, minute, expected):
    assert spoken_time("hr", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "ponoć"),
    (12, 0, "podne"),
    (2, 0, "dva sata noću"),
    (8, 0, "osam sati ujutro"),
    (15, 15, "tri i petnaest popodne"),
    (22, 16, "deset i šesnaest navečer"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("hr", hour, minute, clock="12h",
                       period=True) == expected


def test_no_units_style():
    with pytest.raises(UnsupportedForm):
        spoken_time("hr", 8, 5, style="units")
