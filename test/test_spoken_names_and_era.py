"""The names and day words, the names of a language with no writer, and the era of a year."""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan
from chronologia.langtag import locales
from chronologia.spoken import UnsupportedForm, spoken_date, spoken_year, writes

NOW = date(2026, 12, 31)


# CLDR 47: ca-gregorian.json, stand-alone wide names of March, December, Monday and Sunday;
# dateFields.json, day.relative-type -1, 0 and 1. CLDR prints the Dutch day words for fy; the
# Frisian words are those of the Wikivoyage West Frisian phrasebook (Papers:
# Languages/Germanic/Frisian/wikivoyage_phrasebook.md).
@pytest.mark.parametrize("tag,names,days", [
    ("az-AZ", ("mart", "dekabr", "bazar ertəsi", "bazar"), ("dünən", "bu gün", "sabah")),
    ("bg-BG", ("март", "декември", "понеделник", "неделя"), ("вчера", "днес", "утре")),
    ("el-GR", ("Μάρτιος", "Δεκέμβριος", "Δευτέρα", "Κυριακή"), ("χθες", "σήμερα", "αύριο")),
    ("et-EE", ("märts", "detsember", "esmaspäev", "pühapäev"), ("eile", "täna", "homme")),
    ("fa-IR", ("مارس", "دسامبر", "دوشنبه", "یکشنبه"), ("دیروز", "امروز", "فردا")),
    ("fi-FI", ("maaliskuu", "joulukuu", "maanantai", "sunnuntai"), ("eilen", "tänään", "huomenna")),
    ("fy-NL", ("Maart", "Desimber", "moandei", "snein"), ("juster", "hjoed", "moarn")),
    ("he-IL", ("מרץ", "דצמבר", "יום שני", "יום ראשון"), ("אתמול", "היום", "מחר")),
    ("hr-HR", ("ožujak", "prosinac", "ponedjeljak", "nedjelja"), ("jučer", "danas", "sutra")),
    ("hu-HU", ("március", "december", "hétfő", "vasárnap"), ("tegnap", "ma", "holnap")),
    ("sk-SK", ("marec", "december", "pondelok", "nedeľa"), ("včera", "dnes", "zajtra")),
    ("sl-SI", ("marec", "december", "ponedeljek", "nedelja"), ("včeraj", "danes", "jutri")),
])
def test_names_and_day_words(tag, names, days):
    assert (spoken_date(tag, month=3), spoken_date(tag, month=12),
            spoken_date(tag, weekday=0), spoken_date(tag, weekday=6)) == names
    around = (date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1))
    assert tuple(spoken_date(tag, day=d.day, month=d.month, year=d.year,
                             weekday=d.weekday(), now=NOW) for d in around) == days
    assert writes(tag) != (tag[:2] in locales("names.json"))


@pytest.mark.parametrize("fields", [
    dict(day=5), dict(year=2026), dict(day=5, month=3), dict(day=5, month=3, year=2026),
    dict(day=2, month=1, year=2027, now=NOW), dict(month=3, case="genitive"),
    dict(day=31, month=12, year=2026, now=NOW, declension="zzz"),
])
def test_the_rest_of_a_date_needs_a_writer(fields):
    with pytest.raises(UnsupportedForm):
        spoken_date("az", **fields)


def test_a_language_has_names_or_a_writer():
    assert not locales("names.json") & locales("spoken.json")


@pytest.mark.parametrize("tag", ["sr", "bs", "mk", "cs", "tr"])
def test_the_names_serve_no_near_language(tag):
    if writes(tag):
        assert spoken_date(tag, month=3) != spoken_date("hr", month=3)
    else:
        with pytest.raises(UnsupportedForm):
            spoken_date(tag, month=3)


def test_a_language_with_neither_is_refused():
    for fields in (dict(month=3), dict(day=31, month=12, year=2026, now=NOW)):
        with pytest.raises(UnsupportedForm):
            spoken_date("hi", **fields)


# The era names and their side are CLDR 47 eraNames 0 and the pattern Gy; de, oc and ru name
# their source in spoken.json. The year words are the plain reading of 44.
ERA = [
    ("ar", "أربعة وأربعون قبل الميلاد"),
    ("ast", "cuarenta y cuatro enantes de Cristu"),
    ("bg", "четиресет и четвърта година преди Христа"),
    ("ca", "quaranta-quatre abans de Crist"),
    ("cs", "čtyřicet čtyři před naším letopočtem"),
    ("da", "fireogfyrre før Kristus"),
    ("de", "vierundvierzig vor Christus"),
    ("el", "σαράντα τέσσερα προ Χριστού"),
    ("en", "forty-four before Christ"),
    ("es-CO", "cuarenta y cuatro antes de Cristo"),
    ("et", "nelikümmend neli enne Kristust"),
    ("eu", "Kristo aurretik berrogeita lau"),
    ("fi", "neljäkymmentäneljä ennen Kristuksen syntymää"),
    ("fr", "quarante-quatre avant Jésus-Christ"),
    ("gl", "corenta e catro antes de Cristo"),
    ("hr", "četrdeset četvrta prije Krista"),
    ("hu", "Krisztus előtt negyvennégy"),
    ("id", "empat puluh empat sebelum Masehi"),
    ("it", "quarantaquattro avanti Cristo"),
    ("nb", "førtifire før Kristus"),
    ("nl", "vierenveertig voor Christus"),
    ("nn", "førtifire før Kristus"),
    ("oc", "quaranta quatre abans Jèsus-Crist"),
    ("pl", "czterdziesty czwarty przed naszą erą"),
    ("pt-BR", "quarenta e quatro antes de Cristo"),
    ("ro", "patruzeci și patru înainte de Hristos"),
    ("ru", "сорок четвёртый год до нашей эры"),
    ("sk", "štyridsaťštyri pred Kristom"),
    ("sl", "štiriinštirideset pred Kristusom"),
    ("sv", "fyrtiofyra före Kristus"),
    ("tr", "milattan önce kırk dört"),
    ("uk", "сорок четвертого року до нашої ери"),
]


@pytest.mark.parametrize("tag,words", ERA)
def test_the_era_stands_on_its_side_of_the_year(tag, words):
    assert spoken_year(tag, 44, era="bc") == words


NOT_READ = {"bg", "ca", "el", "en", "es-CO", "eu", "fi", "gl", "hu", "id", "pt-BR", "ru", "sl", "tr", "uk"}


@pytest.mark.parametrize("tag", [
    pytest.param(tag, marks=pytest.mark.xfail(strict=True, reason="#1989: the reader has no full era name"))
    if tag in NOT_READ else tag
    for tag, _ in ERA
])
def test_the_reader_reads_the_era_back(tag):
    found = extract_timespan(spoken_year(tag, 44, era="bc"), tag, datetime(2026, 12, 31, 12))
    assert found is not None and found.span.start.year == -43


@pytest.mark.parametrize("tag", ["an", "kab", "ms", "mwl"])
def test_a_language_with_no_era_name_is_refused(tag):
    assert spoken_year(tag, 44)
    with pytest.raises(UnsupportedForm):
        spoken_year(tag, 44, era="bc")


def test_an_unknown_era_is_an_error():
    with pytest.raises(ValueError, match="unknown era"):
        spoken_year("en", 44, era="ad")


# The mark after the weekday is that of dateFormats full in CLDR 47. CLDR has none for el: the
# comma is that of elon.io, which locale/el/spoken.json quotes.
@pytest.mark.parametrize("tag,mark", [
    ("ar", "،"), ("ast", ","), ("bg", ","), ("ca", ","), ("de", ","), ("el", ","), ("en", ","), ("es", ","), ("et", ","), ("gl", ","),
    ("hr", ","), ("id", ","), ("ms", ","), ("pl", ","), ("pt", ","), ("ro", ","), ("ru", ","), ("sl", ","), ("uk", ","),
    ("cs", ""), ("fi", ""), ("fr", ""), ("kab", ""), ("nb", ""), ("nn", ""), ("sk", ""), ("sv", ""),
])
def test_the_mark_after_the_weekday_of_a_standalone_date(tag, mark):
    fields = dict(day=10, month=4, year=2025, weekday=3)
    weekday = spoken_date(tag, weekday=3)
    text = spoken_date(tag, **fields, standalone=True)
    assert text.startswith(weekday + mark + " ")
    assert spoken_date(tag, **fields).startswith(weekday + " ")


def test_a_standalone_date_with_its_weekday():
    fields = dict(day=10, month=4, weekday=3, standalone=True)
    assert spoken_date("gl", **fields) == "xoves, dez de abril"
    assert spoken_date("en", **fields) == "Thursday, April tenth"
