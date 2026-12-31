"""The spoken form of a West Frisian date, clock time, year and length of time.

The expected values are worked out by hand from the Wurdboek fan de Fryske
taal, the clock page and the CLDR 47 names that
chronologia/locale/fy/spoken.json cites.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)

HOURS = [None, "ien", "twa", "trije", "fjouwer", "fiif", "seis", "sân",
         "acht", "njoggen", "tsien", "alve", "tolve", "trettjin", "fjirtjin",
         "fyftjin", "sechstjin", "santjin", "achttjin", "njoggentjin",
         "tweintich", "ienentweintich", "twaentweintich", "trijeentweintich"]
TWELVE = [HOURS[12], *HOURS[1:12]] * 2
# the list of the clock page: "ienen, twaen, trijen ... tolven"
INFLECTED = ["tolven", "ienen", "twaen", "trijen", "fjouweren", "fiven",
             "seizen", "sânen", "achten", "njoggenen", "tsienen", "alven"] * 2
PERIODS = ["nachts"] * 6 + ["moarns"] * 6 + ["middeis"] * 6 + ["jûns"] * 6


@pytest.mark.parametrize("tag", ["fy", "fy-NL"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("hour", range(1, 24))
def test_digits_every_hour(hour):
    word = HOURS[hour] + " oere"
    got = [spoken_time("fy", hour, m) for m in (0, 15, 30, 45, 5, 21, 59)]
    assert got == [word, f"{word} fyftjin", f"{word} tritich",
                   f"{word} fiifenfjirtich", f"{word} fiif",
                   f"{word} ienentweintich", f"{word} njoggenenfyftich"]


@pytest.mark.parametrize("minute,expected", [
    (0, "nul oere"), (5, "nul oere fiif"), (30, "nul oere tritich"),
])
def test_hour_zero(minute, expected):
    """The reading of ovos-date-parser; no printed source was found."""
    assert spoken_time("fy", 0, minute) == expected


@pytest.mark.parametrize("hour", range(24))
def test_phrase_every_hour(hour):
    word, this = TWELVE[hour] + " oere", INFLECTED[hour]
    following = INFLECTED[(hour + 1) % 24]
    got = [spoken_time("fy", hour, m, clock="12h", style="phrase")
           for m in (0, 15, 30, 45, 1, 20, 22, 25, 35, 40, 59)]
    assert got == [word, f"kertier oer {this}", f"healwei {following}",
                   f"kertier foar {following}", f"ien oer {this}",
                   f"tweintich oer {this}", f"{word} twaentweintich",
                   f"fiif foar healwei {following}",
                   f"fiif oer healwei {following}",
                   f"tweintich foar {following}", f"ien foar {following}"]


@pytest.mark.parametrize("hour", range(24))
def test_day_period(hour):
    got = [spoken_time("fy", hour, m, clock="12h", style="phrase", period=True)
           for m in (0, 30)]
    assert got == [
        f"{TWELVE[hour]} oere {PERIODS[hour]}",
        f"healwei {INFLECTED[(hour + 1) % 24]} {PERIODS[hour]}"]


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "earste Jannewaris"), (2, 2, "twadde Febrewaris"),
    (3, 3, "tredde Maart"), (21, 4, "ienentweintichste April"),
    (31, 5, "ienentritichste Maaie"), (1, 6, "earste Juny"),
    (19, 7, "njoggentjinde July"), (2, 8, "twadde Augustus"),
    (3, 9, "tredde Septimber"), (21, 10, "ienentweintichste Oktober"),
    (10, 11, "tsiende Novimber"), (13, 12, "trettjinde Desimber"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("fy", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=10, month=12, year=2005, weekday=5),
     "sneon tsiende Desimber twatûzen fiif"),
    (dict(month=5, year=2000), "Maaie twatûzen"),
])
def test_date(fields, expected):
    assert spoken_date("fy", **fields) == expected


def test_weekdays():
    assert [spoken_date("fy", weekday=n) for n in range(7)] == [
        "moandei", "tiisdei", "woansdei", "tongersdei", "freed", "sneon",
        "snein"]


@pytest.mark.parametrize("year,expected", [
    (1984, "tûzen njoggenhûndertfjouwerentachtich"), (2000, "twatûzen"),
    (2005, "twatûzen fiif"), (2026, "twatûzen seisentweintich"),
])
def test_year(year, expected):
    assert spoken_year("fy", year) == expected


@pytest.mark.parametrize("seconds,expected", [
    (90061, "ien dei ien oere ien minút ien sekonde"),
    (2 * 90061, "twa deien twa oere twa minuten twa sekonden"),
])
def test_duration(seconds, expected):
    assert spoken_duration("fy", seconds) == expected


def test_units_style_refused():
    with pytest.raises(UnsupportedForm):
        spoken_time("fy", 8, 30, style="units")
