"""The spoken form of a Hebrew date, clock time, year and length of time.

The expected values are worked out by hand from the clock and date pages, Meir
2013 and the CLDR 47 names that chronologia/locale/he/spoken.json cites.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)

# the feminine cardinals: «שעה» is feminine
HOURS = [None, "אחת", "שתיים", "שלוש", "ארבע", "חמש", "שש", "שבע", "שמונה",
         "תשע", "עשר", "אחת עשרה", "שתים עשרה", "שלוש עשרה", "ארבע עשרה",
         "חמש עשרה", "שש עשרה", "שבע עשרה", "שמונה עשרה", "תשע עשרה",
         "עשרים", "עשרים ואחת", "עשרים ושתיים", "עשרים ושלוש"]
TWELVE = [HOURS[12], *HOURS[1:12]] * 2
PERIODS = ["בלילה"] * 3 + ["לפנות בוקר"] * 3 + ["בבוקר"] * 6 \
    + ["בצהריים"] * 4 + ["אחר הצהריים"] * 2 + ["בערב"] * 4 + ["בלילה"] * 2


@pytest.mark.parametrize("tag", ["he", "he-IL"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("hour", range(1, 24))
def test_digits_every_hour(hour):
    word = HOURS[hour]
    got = [spoken_time("he", hour, m)
           for m in (0, 15, 30, 45, 1, 2, 5, 21, 59)]
    assert got == [word, f"{word} חמש עשרה", f"{word} שלושים",
                   f"{word} ארבעים וחמש", f"{word} ודקה",
                   f"{word} ושתי דקות", f"{word} וחמש דקות",
                   f"{word} עשרים ואחת", f"{word} חמישים ותשע"]


@pytest.mark.parametrize("minute,expected", [
    (0, "אפס"), (5, "אפס וחמש דקות"), (30, "אפס שלושים"),
    (45, "אפס ארבעים וחמש"),
])
def test_hour_zero(minute, expected):
    """«אפס» is the hour of ovos-date-parser; no printed source was found."""
    assert spoken_time("he", 0, minute) == expected


@pytest.mark.parametrize("hour", range(24))
def test_phrase_every_hour(hour):
    word, following = TWELVE[hour], TWELVE[(hour + 1) % 24]
    got = [spoken_time("he", hour, m, clock="12h", style="phrase")
           for m in (0, 15, 30, 45, 1, 2, 10, 40, 55, 58, 59)]
    assert got == [word, f"{word} ורבע", f"{word} וחצי", f"רבע ל{following}",
                   f"{word} ודקה", f"{word} ושתי דקות", f"{word} ועשר דקות",
                   f"עשרים דקות ל{following}", f"חמש דקות ל{following}",
                   f"שתי דקות ל{following}", f"דקה ל{following}"]


@pytest.mark.parametrize("hour", range(24))
def test_day_period(hour):
    assert spoken_time("he", hour, 30, clock="12h", style="phrase",
                       period=True) == f"{TWELVE[hour]} וחצי {PERIODS[hour]}"


def test_midnight_and_noon():
    assert spoken_time("he", 0, 0, clock="12h", period=True) == "חצות"
    assert spoken_time("he", 12, 0, clock="12h", period=True) \
        == "שתים עשרה בצהריים"


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "אחד בינואר"), (2, 2, "שניים בפברואר"), (3, 3, "שלושה במרץ"),
    (1, 4, "אחד באפריל"), (31, 5, "שלושים ואחד במאי"),
    (21, 6, "עשרים ואחד ביוני"), (12, 7, "שנים עשר ביולי"),
    (5, 8, "חמישה באוגוסט"), (3, 9, "שלושה בספטמבר"),
    (31, 10, "שלושים ואחד באוקטובר"), (2, 11, "שניים בנובמבר"),
    (21, 12, "עשרים ואחד בדצמבר"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("he", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    # Elon.io: "esrím ushnáyim be'apríl alpáyim esrím vashésh"
    (dict(day=22, month=4, year=2026),
     "עשרים ושניים באפריל אלפיים עשרים ושש"),
    (dict(month=8, year=2005), "אוגוסט אלפיים וחמש"),
    (dict(month=8), "אוגוסט"),
])
def test_date(fields, expected):
    assert spoken_date("he", **fields) == expected


def test_standalone_weekday_has_a_comma():
    assert spoken_date("he", day=5, month=6, year=2018, weekday=1,
                       standalone=True) \
        == "יום שלישי, חמישה ביוני אלפיים ושמונה עשרה"


@pytest.mark.parametrize("standalone", [
    True,
    pytest.param(False, marks=pytest.mark.xfail(
        strict=True, reason="#2053: «יום שני עשרה» reads as the day 12")),
])
def test_monday_the_tenth_reads_back(standalone):
    text = spoken_date("he", day=10, month=8, weekday=0,
                       standalone=standalone)
    found = extract_timespan(text, "he", datetime(2026, 6, 1))
    assert found.span.start_datetime == datetime(2026, 8, 10)


def test_weekdays():
    assert [spoken_date("he", weekday=n) for n in range(7)] == [
        "יום שני", "יום שלישי", "יום רביעי", "יום חמישי", "יום שישי",
        "יום שבת", "יום ראשון"]


@pytest.mark.parametrize("year,expected", [
    # Elon.io: "élef tsha me'ót arba'ím ushmóne"
    (1948, "אלף תשע מאות ארבעים ושמונה"),
    (1984, "אלף תשע מאות שמונים וארבע"), (2000, "אלפיים"),
    (2005, "אלפיים וחמש"), (2026, "אלפיים עשרים ושש"),
])
def test_year(year, expected):
    assert spoken_year("he", year) == expected


@pytest.mark.parametrize("seconds,expected", [
    (90061, "יום אחד שעה אחת דקה אחת שניה אחת"),
    (2 * (86400 + 3600 + 60 + 1), "יומיים שעתיים שתי דקות שתי שניות"),
    (3 * (86400 + 3600 + 60 + 1),
     "שלושה ימים שלוש שעות שלוש דקות שלוש שניות"),
])
def test_duration(seconds, expected):
    assert spoken_duration("he", seconds) == expected


def test_units_style_refused():
    with pytest.raises(UnsupportedForm):
        spoken_time("he", 8, 30, style="units")
