"""The spoken form of an Azerbaijani date, clock time, year and length of time.

The expected values are worked out by hand from the ILCAA textbook (pp. 27-29
and 100-101) and the CLDR 47 names that chronologia/locale/az/spoken.json cites.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)

HOURS = [None, "bir", "iki", "üç", "dörd", "beş", "altı", "yeddi", "səkkiz",
         "doqquz", "on", "on bir", "on iki", "on üç", "on dörd", "on beş",
         "on altı", "on yeddi", "on səkkiz", "on doqquz", "iyirmi",
         "iyirmi bir", "iyirmi iki", "iyirmi üç"]
TWELVE = [HOURS[12], *HOURS[1:12]] * 2
GENITIVE = ["on ikinin", "birin", "ikinin", "üçün", "dördün", "beşin",
            "altının", "yeddinin", "səkkizin", "doqquzun", "onun",
            "on birin"] * 2
DATIVE = ["on ikiyə", "birə", "ikiyə", "üçə", "dördə", "beşə", "altıya",
          "yeddiyə", "səkkizə", "doqquza", "ona", "on birə"] * 2
PERIODS = ["gecə"] * 4 + ["sübh"] * 2 + ["səhər"] * 6 + ["gündüz"] * 5 \
    + ["axşamüstü"] * 2 + ["axşam"] * 5


@pytest.mark.parametrize("tag", ["az", "az-AZ"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("hour", range(1, 24))
def test_digits_every_hour(hour):
    word = HOURS[hour]
    got = [spoken_time("az", hour, m) for m in (0, 15, 30, 45, 10, 21, 59)]
    assert got == [word, f"{word} on beş", f"{word} otuz",
                   f"{word} qırx beş", f"{word} on", f"{word} iyirmi bir",
                   f"{word} əlli doqquz"]


@pytest.mark.parametrize("hour,minute,clock,expected", [
    (0, 0, "24h", "sıfır sıfır"), (0, 30, "24h", "sıfır sıfır otuz"),
    (0, 5, "24h", "sıfır sıfır sıfır beş"), (12, 5, "24h", "on iki sıfır beş"),
    (17, 1, "24h", "on yeddi sıfır bir"), (0, 30, "12h", "on iki otuz"),
])
def test_zero(hour, minute, clock, expected):
    """«sıfır» as in ovos-date-parser; no printed source was found."""
    assert spoken_time("az", hour, minute, clock=clock) == expected


@pytest.mark.parametrize("hour", range(24))
def test_phrase_every_hour(hour):
    genitive, dative = GENITIVE[(hour + 1) % 24], DATIVE[(hour + 1) % 24]
    got = [spoken_time("az", hour, m, clock="12h", style="phrase")
           for m in (0, 15, 30, 45, 5, 20, 40, 59)]
    assert got == [TWELVE[hour], f"{dative} on beş dəqiqə işləyib",
                   f"{genitive} yarısı", f"{dative} on beş dəqiqə qalıb",
                   f"{dative} beş dəqiqə işləyib",
                   f"{dative} iyirmi dəqiqə işləyib",
                   f"{dative} iyirmi dəqiqə qalıb",
                   f"{dative} bir dəqiqə qalıb"]


@pytest.mark.parametrize("hour", range(24))
def test_day_period_precedes_the_time(hour):
    """The textbook, p. 101: «Gündüz saat dördə beş dəqiqə işləyib»."""
    got = [spoken_time("az", hour, 30, clock="12h", style=style, period=True)
           for style in ("digits", "phrase")]
    assert got == [f"{PERIODS[hour]} {TWELVE[hour]} otuz",
                   f"{PERIODS[hour]} {GENITIVE[(hour + 1) % 24]} yarısı"]


def test_midnight_and_noon():
    assert spoken_time("az", 0, 0, clock="12h", period=True) == "gecəyarı"
    assert spoken_time("az", 12, 0, clock="12h", period=True) == "günorta"


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "bir yanvar"), (2, 2, "iki fevral"), (3, 3, "üç mart"),
    (21, 4, "iyirmi bir aprel"), (31, 5, "otuz bir may"), (1, 6, "bir iyun"),
    (2, 7, "iki iyul"), (3, 8, "üç avqust"), (25, 9, "iyirmi beş sentyabr"),
    (31, 10, "otuz bir oktyabr"), (21, 11, "iyirmi bir noyabr"),
    (1, 12, "bir dekabr"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("az", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=25, month=9, year=2017), "iyirmi beş sentyabr iki min on yeddi"),
    (dict(day=31, month=1, year=2017, weekday=1),
     "otuz bir yanvar iki min on yeddi çərşənbə axşamı"),
    (dict(month=5, year=2026), "may iki min iyirmi altı"),
])
def test_date(fields, expected):
    assert spoken_date("az", **fields) == expected


def test_weekdays():
    assert [spoken_date("az", weekday=n) for n in range(7)] == [
        "bazar ertəsi", "çərşənbə axşamı", "çərşənbə", "cümə axşamı", "cümə",
        "şənbə", "bazar"]


@pytest.mark.parametrize("year,expected", [
    (1984, "min doqquz yüz səksən dörd"), (2000, "iki min"),
    (2005, "iki min beş"), (2026, "iki min iyirmi altı"),
])
def test_year(year, expected):
    assert spoken_year("az", year) == expected


def test_duration():
    assert spoken_duration("az", 2 * 86400 + 3 * 3600 + 15 * 60 + 1) \
        == "iki gün üç saat on beş dəqiqə bir saniyə"


def test_units_style_refused():
    with pytest.raises(UnsupportedForm):
        spoken_time("az", 8, 30, style="units")
