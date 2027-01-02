"""``spoken_date(now=)`` and the style refusals of ``spoken_time``."""
from datetime import date, datetime

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans
from chronologia.spoken import UnsupportedForm, spoken_date, spoken_time

NOW = datetime(2026, 12, 31, 23, 0)


# CLDR 47, dateFields.json, day.relative-type -1, 0 and 1.
@pytest.mark.parametrize("tag,words", [
    ("ar", ("أمس", "اليوم", "غدًا")),
    ("ast", ("ayeri", "güei", "mañana")),
    ("ca", ("ahir", "avui", "demà")),
    ("cs", ("včera", "dnes", "zítra")),
    ("da", ("i går", "i dag", "i morgen")),
    ("de", ("gestern", "heute", "morgen")),
    ("el", ("χθες", "σήμερα", "αύριο")),
    ("en", ("yesterday", "today", "tomorrow")),
    ("es-ES", ("ayer", "hoy", "mañana")),
    ("et", ("eile", "täna", "homme")),
    ("eu", ("atzo", "gaur", "bihar")),
    ("fi", ("eilen", "tänään", "huomenna")),
    ("fr", ("hier", "aujourd'hui", "demain")),
    ("gl", ("onte", "hoxe", "mañá")),
    ("hu", ("tegnap", "ma", "holnap")),
    ("id", ("kemarin", "hari ini", "besok")),
    ("it", ("ieri", "oggi", "domani")),
    ("ms", ("semalam", "hari ini", "esok")),
    ("nb", ("i går", "i dag", "i morgen")),
    ("nl", ("gisteren", "vandaag", "morgen")),
    ("nn", ("i går", "i dag", "i morgon")),
    ("pt-PT", ("ontem", "hoje", "amanhã")),
    ("ro", ("ieri", "azi", "mâine")),
    ("ru", ("вчера", "сегодня", "завтра")),
    ("sv", ("i går", "i dag", "i morgon")),
    ("tr", ("dün", "bugün", "yarın")),
])
def test_day_words_around_now_1886(tag, words):
    days = (date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1))
    assert tuple(spoken_date(tag, day=d.day, month=d.month, year=d.year,
                             now=NOW) for d in days) == words


@pytest.mark.parametrize("fields", [
    dict(day=29, month=12, year=2026), dict(day=2, month=1, year=2027),
    dict(day=31, month=12, year=2025), dict(day=31, month=12),
])
def test_other_dates_read_in_full(fields):
    assert spoken_date("en", now=NOW, **fields) == spoken_date("en", **fields)


@pytest.mark.parametrize("tag,hour,style", [
    ("nl", 0, "units"), ("en", 12, "units"),
    ("tr", 0, "units"), ("tr", 12, "units"),
])
def test_an_exact_period_keeps_the_style_refusal_1842(tag, hour, style):
    with pytest.raises(UnsupportedForm):
        spoken_time(tag, hour, 0, clock="12h", style=style, period=True)


@pytest.mark.parametrize("wrong", [dict(case="zzz"), dict(declension="zzz")])
def test_a_day_word_keeps_the_case_refusal(wrong):
    with pytest.raises(UnsupportedForm):
        spoken_date("en", day=1, month=1, year=2027, now=NOW, **wrong)


def test_a_year_above_9999_in_a_range_does_not_raise_1759():
    text = "vint dos mil fins a l'onze de les i mitja any dos mil deu"
    span = extract_timespan(text, "ca", datetime(2026, 12, 5, 10, 30)).span
    # "any dos mil deu" is the year 2010
    assert (str(span.start), str(span.end)) == ("2010-01-01T00:00:00", "2011-01-01T00:00:00")


# The range is not read: its end is centuries before the monthly day it starts on.
@pytest.mark.parametrize("lang,text", [
    ("en", "from the first day of the month to 44 bc"),
    ("en", "from the 3rd of the month to the year 1 ad"),
    ("en", "last monday of the month to 5 march 44 bc"),
    ("pt", "do dia 3 até 44 a.C."),
    ("fr", "du 3 du mois à l'an 44 av. J.-C."),
    ("it", "dal 3 del mese al 44 a.C."),
    ("de", "vom ersten Tag des Monats bis 44 v. Chr."),
])
@pytest.mark.parametrize("read", [extract_timespan, extract_timespans, extract_event])
def test_a_monthly_day_to_an_ancient_year_does_not_raise_1759(read, lang, text):
    read(text, lang, datetime(2026, 12, 5, 10, 30))
