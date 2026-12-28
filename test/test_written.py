"""The written form of a date, a clock time and a length of time.

Each expected string is worked out by hand from the patterns and names of
Unicode CLDR 47 (cldr-json 47.0.0, ca-gregorian.json and units.json of
the tag), with a four-digit year and U+0020 for each space.
"""
import os
import sys
from datetime import timedelta

import pytest

from chronologia.langtag import locales
from chronologia.spoken import UnsupportedForm
from chronologia.written import (_language_data, written_date, written_day_period, written_duration,
                                 written_time)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RLM = "\u200f"
#: 24 December 2026 is a Thursday, 4 March 2026 a Wednesday.
XMAS = dict(day=24, month=12, year=2026)


@pytest.mark.parametrize("tag,expected", [
    ("en-US", ["12:05 AM", "9:07 AM", "6:30 PM"]),
    ("en-GB", ["00:05", "09:07", "18:30"]),
    ("pt-PT", ["00:05", "09:07", "18:30"]),
    ("pt-BR", ["00:05", "09:07", "18:30"]),
    ("de-DE", ["00:05", "09:07", "18:30"]),
    ("fr-FR", ["00:05", "09:07", "18:30"]),
    ("fr-CA", ["00 h 05", "09 h 07", "18 h 30"]),
    ("es-ES", ["0:05", "9:07", "18:30"]),
    ("es-MX", ["12:05 a.m.", "9:07 a.m.", "6:30 p.m."]),
    ("ar-SA", ["12:05 ص", "9:07 ص", "6:30 م"]),
    ("hi-IN", ["12:05 am", "9:07 am", "6:30 pm"]),
    ("hu-HU", ["0:05", "9:07", "18:30"]),
    ("kab", ["12:05 n tufat", "9:07 n tufat", "6:30 n tmeddit"]),
    ("fi-FI", ["0.05", "9.07", "18.30"]),
    ("da-DK", ["00.05", "09.07", "18.30"]),
    ("zh-CN", ["00:05", "09:07", "18:30"]),
    # CLDR dayPeriods of zh: night1 00-05, morning2 08-12, afternoon2 13-19
    ("zh-TW", ["凌晨12:05", "上午9:07", "下午6:30"]),
])
def test_clock_of_the_locale(tag, expected):
    assert [written_time(tag, 0, 5), written_time(tag, 9, 7),
            written_time(tag, 18, 30)] == expected


@pytest.mark.parametrize("tag,clock,expected", [
    ("en-US", "24h", ["00:05", "09:07", "18:30"]),
    ("pt-PT", "12h", ["12:05 a.m.", "9:07 a.m.", "6:30 p.m."]),
    ("nl-NL", "12h", ["12:05 a.m.", "9:07 a.m.", "6:30 p.m."]),
    # The 12-hour pattern of fr-CM has no part of the day in CLDR.
    ("fr-CM", "12h", ["12:05 mat.", "9:07 mat.", "6:30 soir"]),
    ("hu", "12h", ["de. 12:05", "de. 9:07", "du. 6:30"]),
    ("ja", "12h", ["午前0:05", "午前9:07", "午後6:30"]),
    ("kab", "24h", ["00:05", "09:07", "18:30"]),
    # The short format of bg is H:mm, and the clock of the locale is 24h.
    ("bg", "24h", ["0:05", "9:07", "18:30"]),
])
def test_given_clock(tag, clock, expected):
    assert [written_time(tag, h, m, clock=clock)
            for h, m in ((0, 5), (9, 7), (18, 30))] == expected


# CLDR Bhm and Bh patterns, dayPeriodRules and abbreviated dayPeriods. The
# Russian evening ends at midnight, as in spoken.json; CLDR ends it at 22:00.
@pytest.mark.parametrize("tag,expected", [
    ("de-DE", ["12:05 nachts", "3:00 nachts", "6:30 morgens", "9:07 morgens",
               "12:05 mittags", "6:30 abends", "10:30 abends"]),
    ("ru-RU", ["12:05 ночи", "3:00 ночи", "6:30 утра", "9:07 утра",
               "12:05 дня", "6:30 вечера", "10:30 вечера"]),
    ("uk-UA", ["12:05 ночі", "3:00 ночі", "6:30 ранку", "9:07 ранку",
               "12:05 дня", "6:30 вечора", "10:30 вечора"]),
    ("az", ["gecə 12:05", "gecə 3:00", "səhər 6:30", "səhər 9:07",
            "gündüz 12:05", "axşamüstü 6:30", "axşam 10:30"]),
    ("az-Cyrl", ["12:05 ҝеҹә", "3:00 ҝеҹә", "6:30 сәһәр", "9:07 сәһәр",
                 "12:05 ҝүндүз", "6:30 ахшамүстү", "10:30 ахшам"]),
])
def test_part_of_the_day(tag, expected):
    times = ((0, 5), (3, 0), (6, 30), (9, 7), (12, 5), (18, 30),
             (22, 30))
    assert [written_time(tag, h, m, clock="12h") for h, m in times] == expected
    for (h, m), text in zip(times, expected):
        assert written_day_period(tag, h, m) in text


def test_each_minute_of_a_day_has_its_own_12_hour_text():
    tags = []
    for language in locales("written.json"):
        data = _language_data(language)
        tags.append(language)
        tags += [f"{language}-{key}" if key[1].islower() else
                 f"{language}-{data['script']}-{key}"
                 for key in data["regions"]]
    assert len(tags) > 250
    for tag in tags:
        texts = {written_time(tag, h, m, clock="12h")
                 for h in range(24) for m in range(60)}
        assert len(texts) == 1440, tag


def test_noon_and_midnight():
    assert written_time("en-US", 0, 0) == "12:00 AM"
    assert written_time("en-US", 12, 0) == "12:00 PM"
    assert written_time("ja", 12, 0, clock="12h") == "午後0:00"


@pytest.mark.parametrize("tag,clock,expected", [
    ("en-US", None, "9 AM"), ("en-US", "24h", "09"),
    ("de-DE", None, "09 Uhr"), ("de-DE", "12h", "9 morgens"),
    ("fr-FR", None, "09 h"), ("hu", None, "9"), ("ja", None, "9時"),
    ("zh-TW", None, "上午9時"),
])
def test_hour_alone(tag, clock, expected):
    assert written_time(tag, 9, clock=clock) == expected


def test_no_period():
    assert written_time("en-US", 18, 30, period=False) == "6:30"
    assert written_time("hu", 18, 30, clock="12h", period=False) == "6:30"
    assert written_time("de", 18, clock="12h", period=False) == "6"
    assert written_time("de", 18, 30, period=False) == "18:30"


def test_seconds():
    assert written_time("en-US", 18, 30, 5) == "6:30:05 PM"
    assert written_time("fi", 9, 7, 5) == "9.07.05"
    assert written_time("fr-CA", 9, 7, 5) == "09 h 07 min 05 s"


@pytest.mark.parametrize("tag,morning,evening", [
    ("en-US", "AM", "PM"), ("en-GB", "am", "pm"), ("pt-PT", "a.m.", "p.m."),
    ("ar-SA", "ص", "م"), ("kab", "n tufat", "n tmeddit"),
    ("zh-TW", "上午", "下午"), ("ca", "a. m.", "p. m."),
])
def test_day_period(tag, morning, evening):
    assert written_day_period(tag, 9, 7) == morning
    assert written_day_period(tag, 18, 30) == evening


@pytest.mark.parametrize("tag,short,abbreviated,long", [
    ("en-US", "12/24/2026", "Dec 24, 2026", "December 24, 2026"),
    ("en-GB", "24/12/2026", "24 Dec 2026", "24 December 2026"),
    ("pt-PT", "24/12/2026", "24/12/2026", "24 de dezembro de 2026"),
    ("pt-BR", "24/12/2026", "24 de dez. de 2026", "24 de dezembro de 2026"),
    ("de-DE", "24.12.2026", "24. Dez. 2026", "24. Dezember 2026"),
    ("fr-FR", "24/12/2026", "24 déc. 2026", "24 décembre 2026"),
    ("fr-CA", "2026-12-24", "24 déc. 2026", "24 décembre 2026"),
    ("ar-SA", f"24{RLM}/12{RLM}/2026", "24 ديسمبر 2026", "24 ديسمبر 2026"),
    ("hi-IN", "24/12/2026", "24 दिस॰ 2026", "24 दिसंबर 2026"),
    ("hu-HU", "2026. 12. 24.", "2026. dec. 24.", "2026. december 24."),
    ("kab", "24/12/2026", "24 Duǧ 2026", "24 Duǧembeṛ 2026"),
    ("fi-FI", "24.12.2026", "24.12.2026", "24. joulukuuta 2026"),
    ("sv", "2026-12-24", "24 dec. 2026", "24 december 2026"),
    ("ja", "2026/12/24", "2026年12月24日", "2026年12月24日"),
    ("bg", "24.12.2026 г.", "24.12.2026 г.", "24 декември 2026 г."),
    ("th", "24/12/2026", "24 ธ.ค. 2026", "24 ธันวาคม ค.ศ. 2026"),
])
def test_date(tag, short, abbreviated, long):
    assert [written_date(tag, **XMAS, width=width) for width in
            ("short", "abbreviated", "long")] == [short, abbreviated, long]


@pytest.mark.parametrize("tag,expected", [
    ("en-US", "3/4/2026"), ("en-GB", "04/03/2026"), ("de-DE", "04.03.2026"),
    ("pt-PT", "04/03/2026"), ("hi-IN", "4/3/2026"), ("fi", "4.3.2026"),
    ("hu", "2026. 03. 04."), ("nl", "04-03-2026"), ("ja", "2026/03/04"),
])
def test_zero_padding_of_the_locale(tag, expected):
    assert written_date(tag, day=4, month=3, year=2026) == expected


@pytest.mark.parametrize("tag,full,no_year,short", [
    ("en-US", "Thursday, December 24, 2026", "Thursday, December 24",
     "Thu, 12/24/2026"),
    ("en-GB", "Thursday, 24 December 2026", "Thursday 24 December",
     "Thu, 24/12/2026"),
    ("de-DE", "Donnerstag, 24. Dezember 2026", "Donnerstag, 24. Dezember",
     "Do., 24.12.2026"),
    ("pt-PT", "quinta-feira, 24 de dezembro de 2026",
     "quinta-feira, 24 de dezembro", "quinta, 24/12/2026"),
    ("fr-FR", "jeudi 24 décembre 2026", "jeudi 24 décembre",
     "jeu. 24/12/2026"),
    ("hu", "2026. december 24., csütörtök", "december 24., csütörtök",
     "2026. 12. 24., Cs"),
    ("fi", "torstai 24. joulukuuta 2026", "torstai 24. joulukuuta",
     "to 24.12.2026"),
    ("mk", "четврток, 24 декември 2026 г.", "четврток, 24 декември",
     "чет., 24.12.2026 г."),
    ("ja", "2026年12月24日木曜日", "12月24日木曜日", "2026/12/24(木)"),
    ("ca", "dijous, 24 de desembre del 2026", "dijous, 24 de desembre",
     "dj., 24/12/2026"),
])
def test_weekday(tag, full, no_year, short):
    assert written_date(tag, **XMAS, weekday=3, width="long") == full
    assert written_date(tag, day=24, month=12, weekday=3,
                        width="long") == no_year
    assert written_date(tag, **XMAS, weekday=3) == short


def test_parts_alone():
    assert written_date("en-US", weekday=3, width="abbreviated") == "Thu"
    assert written_date("en-US", weekday=3) == "Thu"
    assert written_date("de", weekday=3, width="long") == "Donnerstag"
    assert written_date("en-US", month=12, width="abbreviated") == "Dec"
    # The name that stands alone has its own case.
    assert written_date("fi", month=12, width="long") == "joulukuu"
    assert written_date("ca", month=12, width="long") == "desembre"
    assert written_date("de", month=3) == "3"
    assert written_date("de", day=4) == "4"
    assert written_date("ja", year=2026) == "2026年"
    assert written_date("de", day=4, month=3) == "4.3."
    assert written_date("pt-PT", month=3, year=2026) == "03/2026"
    assert written_date("pt-PT", month=3, year=2026,
                        width="long") == "março de 2026"


# Unicode CLDR 48 through ICU 78.3: the month of Intl.DateTimeFormat with a day
# and with no day.
@pytest.mark.parametrize("tag,beside,alone", [
    ("ru", "декабря", "декабрь"),
    ("uk", "грудня", "грудень"),
    ("be", "снежня", "снежань"),
    ("cs", "prosince", "prosinec"),
    ("sk", "decembra", "december"),
    ("pl", "grudnia", "grudzień"),
    ("hr", "prosinca", "prosinac"),
    ("lt", "gruodžio", "gruodis"),
    ("lv", "decembris", "decembris"),
    ("el", "Δεκεμβρίου", "Δεκέμβριος"),
    ("fi", "joulukuuta", "joulukuu"),
    ("hy", "դեկտեմբերի", "դեկտեմբեր"),
    ("ca", "de desembre", "desembre"),
    ("oc", "de decembre", "de decembre"),
    ("az", "dekabr", "dekabr"),
    ("de", "Dezember", "Dezember"),
    ("fa", "دسامبر", "دسامبر"),
])
def test_a_month_name_beside_a_day(tag, beside, alone):
    assert written_date(tag, month=12, width="long", beside_day=True) == beside
    assert written_date(tag, month=12, width="long") == alone


def test_an_abbreviated_month_name_beside_a_day():
    for tag, beside, alone in (("ru", "мая", "май"), ("de", "Mai", "Mai"), ("bg", "май", "май")):
        assert written_date(tag, month=5, width="abbreviated", beside_day=True) == beside
        assert written_date(tag, month=5, width="abbreviated") == alone


@pytest.mark.parametrize("values", [
    {"month": 12},
    {"month": 12, "day": 24, "width": "long"},
    {"month": 12, "year": 2026, "width": "long"},
    {"weekday": 3, "width": "long"},
])
def test_beside_day_takes_the_name_of_a_month_alone(values):
    with pytest.raises(ValueError):
        written_date("ru", **values, beside_day=True)


def test_beside_day_in_a_script_with_no_data():
    with pytest.raises(UnsupportedForm):
        written_date("az-IR", month=12, width="long", beside_day=True)


@pytest.mark.parametrize("tag,dmy,mdy,ymd,ydm", [
    ("en-US", "4/3/2026", "3/4/2026", "2026/3/4", "2026/4/3"),
    ("pt-PT", "04/03/2026", "03/04/2026", "2026/03/04", "2026/04/03"),
    ("de-DE", "04.03.2026", "03.04.2026", "2026.03.04", "2026.04.03"),
    ("hu", "04. 03. 2026.", "03. 04. 2026.", "2026. 03. 04.",
     "2026. 04. 03."),
    ("sv", "04-03-2026", "03-04-2026", "2026-03-04", "2026-04-03"),
    # "г." is the word "year" and stays only behind the year
    ("bg", "4.03.2026 г.", "03.4.2026 г.", "2026.03.4", "2026.4.03"),
])
def test_given_order(tag, dmy, mdy, ymd, ydm):
    date = dict(day=4, month=3, year=2026)
    assert [written_date(tag, **date, order=order)
            for order in ("DMY", "MDY", "YMD", "YDM")] == [dmy, mdy, ymd, ydm]


def test_given_order_of_a_partial_date():
    assert written_date("de", day=4, month=3, order="MDY") == "3.4."
    assert written_date("en-US", day=4, month=3, order="DMY") == "4/3"
    assert written_date("pt-PT", month=3, year=2026, order="YMD") == "2026/03"
    assert written_date("en-US", **XMAS, weekday=3,
                        order="DMY") == "Thu, 24/12/2026"


@pytest.mark.parametrize("tag,order,width,expected", [
    ("en-US", "MDY", "long", "Thursday, December 24"),
    ("en-US", "DMY", "long", "Thursday, 24 December"),
    ("en-US", "DMY", "abbreviated", "Thu, 24 Dec"),
    ("en-GB", "MDY", "long", "Thursday, December 24"),
    ("en-AU", "MDY", "abbreviated", "Thu, Dec 24"),
])
def test_english_has_two_orders_with_a_month_name(tag, order, width, expected):
    assert written_date(tag, day=24, month=12, weekday=3, width=width,
                        order=order) == expected


def test_an_order_that_the_language_does_not_have():
    assert written_date("de", **XMAS, width="long",
                        order="DMY") == "24. Dezember 2026"
    # ja has digits with words: 2026年12月24日.
    for tag, order in (("de", "MDY"), ("en-US", "YMD"), ("ja", "DMY")):
        with pytest.raises(UnsupportedForm):
            written_date(tag, **XMAS, width="abbreviated", order=order)


# The root patterns "y MMMM" and "y-MM", against a full date with the day first.
@pytest.mark.parametrize("tag,values,expected", [
    ("mt", dict(month=3, year=2026), "03/2026"),
    ("az-Cyrl", dict(month=3, year=2026, width="long"), "март 2026"),
    ("eo", dict(month=3, year=2026, width="long"), "Marto 2026"),
    ("eo", dict(day=24, month=12, width="long"), "la 24-a de Decembro"),
])
def test_month_and_year_have_the_order_of_the_full_date(tag, values, expected):
    assert written_date(tag, **values) == expected


def test_occitan_has_no_date_with_a_month_name():
    assert written_date("oc", **XMAS) == "2026-12-24"
    assert written_date("oc", month=12, width="long") == "de decembre"
    for width in ("abbreviated", "long"):
        for parts in (XMAS, dict(day=24, month=12), dict(month=12, year=2026)):
            with pytest.raises(UnsupportedForm):
                written_date("oc", **parts, width=width)


@pytest.mark.parametrize("tag,values,expected", [
    # CLDR 47 has the root pattern "M/d", "MMM d" or "MM-dd" here, against
    # the full date "d MMMM, y" (ha) and "d 'ta'’ MMMM y" (mt).
    ("ha", dict(day=24, month=12), "24/12"),
    ("ha", dict(day=24, month=12, width="abbreviated"), "24 Dis"),
    ("ha", dict(**XMAS, weekday=3), "Alh 24/12/2026"),
    ("mt", dict(day=24, month=12), "24/12"),
    ("mt", dict(day=24, month=12, width="abbreviated"), "24 ta’ Diċ"),
    ("kab", dict(day=24, month=12, weekday=3), "Sam 24/12"),
])
def test_day_and_month_have_one_order_in_a_language(tag, values, expected):
    assert written_date(tag, **values) == expected


@pytest.mark.parametrize("tag,expected", [
    ("sr", "24. децембар 2026."), ("sr-Latn", "24. decembar 2026."),
    ("sr-ME", "24. decembar 2026."), ("sr-Cyrl-ME", "24. децембар 2026."),
])
def test_script(tag, expected):
    assert written_date(tag, **XMAS, width="long") == expected


def test_a_region_with_no_data_reads_the_language():
    assert written_date("de-BR", **XMAS) == "24.12.2026"
    assert written_date("pt-PT-x-lisbon", **XMAS) == "24/12/2026"
    assert written_time("en_GB", 18, 30) == "18:30"
    assert written_date(" zh-Hant", weekday=3) == "週四"


# The patterns of the CLDR root: HH:mm, h:mm a and "{0} d".
@pytest.mark.parametrize("tag", ["an", "mwl", "mwr", "az-IR"])
def test_root_times_for_a_language_with_no_data(tag):
    assert written_time(tag, 18, 30) == "18:30"
    assert written_time(tag, 18, 30, clock="12h") == "6:30 PM"
    assert written_day_period(tag, 9, 7) == "AM"
    assert written_duration(tag, 26 * 3600) == "1 d 2:00:00"
    with pytest.raises(UnsupportedForm):
        written_date(tag, **XMAS)


def test_bosnian_has_written_forms():
    assert written_time("bs", 18, 30) == "18:30"
    assert written_date("bs", **XMAS, width="long") == "24. decembar 2026."


def test_luxembourgish_has_written_forms():
    assert written_time("lb-LU", 18, 30) == "18:30"
    assert written_date("lb-LU", **XMAS) == "24.12.2026"
    assert written_date("lb-LU", **XMAS, weekday=3, width="long") \
        == "Donneschdeg, 24. Dezember 2026"


@pytest.mark.xfail(strict=True, reason="#2043: sh reads the script of sr")
@pytest.mark.parametrize("tag", ["sh", "hbs"])
def test_serbo_croatian_has_latin_letters(tag):
    assert written_date(tag, **XMAS, width="long") == "24. decembar 2026."


@pytest.mark.parametrize("tag", ["lb", "ltg", "gsw", "de-Cyrl"])
def test_no_data(tag):
    with pytest.raises(UnsupportedForm):
        written_time(tag, 9, 7)
    with pytest.raises(UnsupportedForm):
        written_date(tag, **XMAS)
    with pytest.raises(UnsupportedForm):
        written_day_period(tag, 9, 7)
    assert written_duration(tag, 90) == "1:30"
    with pytest.raises(UnsupportedForm):
        written_duration(tag, 86400)


@pytest.mark.parametrize("call", [
    lambda: written_time("en", 24, 0),
    lambda: written_time("en", 9, 60),
    lambda: written_time("en", 9, second=5),
    lambda: written_time("en", 9, 7, 5.6),
    lambda: written_time("en", 9, 7, clock="12"),
    lambda: written_date("en"),
    lambda: written_date("en", day=31, month=2),
    lambda: written_date("en", day=4, year=2026),
    lambda: written_date("en", **XMAS, weekday=0),
    lambda: written_date("en", **XMAS, order="DYM"),
    lambda: written_date("en", **XMAS, width="wide"),
])
def test_refused_values(call):
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"), (5, "0:05"), (90, "1:30"), (600, "10:00"),
    (3600, "1:00:00"), (86399, "23:59:59"),
    (5.6, "0:06"), (59.9, "1:00"), (2.4, "0:02"), (2.5, "0:03"),
    (3599.5, "1:00:00"), (-90, "-1:30"), (-0.4, "0:00"),
    (timedelta(minutes=2, seconds=43), "2:43"),
])
@pytest.mark.parametrize("tag", ["en-US", "ru", "fa", "kab", "oc", "mwl"])
def test_duration_below_a_day(tag, seconds, expected):
    assert written_duration(tag, seconds) == expected


# The narrow duration-day unit of CLDR 47.
@pytest.mark.parametrize("tag,one,two", [
    ("en-US", "1d", "2d"), ("de-DE", "1 T", "2 T"),
    ("pt-PT", "1 dia", "2 dias"), ("fr-FR", "1j", "2j"),
    ("ar-SA", "1 ي", "2 ي"), ("fa", "1 روز", "2 روز"), ("kab", "1 d", "2 d"),
    ("oc", "1 d", "2 d"), ("it", "1g", "2gg"), ("es-ES", "1d", "2d"),
    ("es-CO", "1 día", "2 días"), ("ha", "r1", "r2"),
])
def test_duration_of_days(tag, one, two):
    assert written_duration(tag, 26 * 3600) == f"{one} 2:00:00"
    assert written_duration(tag, timedelta(days=2, seconds=5)) \
        == f"{two} 0:00:05"
    assert written_duration(tag, -86400) == f"-{one} 0:00:00"


@pytest.mark.parametrize("days,expected", [
    (1, "1 araw"), (2, "2 araw"), (4, "4 na araw"), (15, "15 araw"),
    (16, "16 na araw"),
])
def test_duration_of_days_in_filipino(days, expected):
    # CLDR plurals of fil: one is a whole number not in 4, 6, 9 (mod 10)
    assert written_duration("fil", days * 86400) == f"{expected} 0:00:00"


def test_refused_durations():
    for seconds in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            written_duration("en", seconds)


def test_data_equals_a_fresh_build():
    """The workflow "Written Data Check" runs this check with a download."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import written_data
    if not all(map(os.path.exists,
                   map(written_data.cache_path, written_data.PACKAGES))):
        pytest.skip("the CLDR packages are not in the cache")
    assert written_data.differences() == [], \
        "run python tools/written_data.py write"
