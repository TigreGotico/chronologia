"""A part of the day that a language writes as "after noon", "before noon" or "this
evening" sets the half of the day of the clock beside it."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

ANCHOR = datetime(2027, 9, 15, 9)   # a Wednesday


def read(lang, text, anchor=ANCHOR):
    span, rest = extract_timespan(text, lang, anchor)
    return span.start_datetime, span.end_datetime, rest


@pytest.mark.parametrize("lang, text", [
    ("fa", "فردا ساعت ۳ بعد از ظهر"),
    ("hr", "sutra u 3 poslije podne"),
    ("sr", "sutra u 3 posle podne"),
    ("sr", "сутра у 3 после подне"),
    ("bg", "утре в 3 след обяд"),
    ("el", "αύριο στις 3 μετά το μεσημέρι"),
    ("az", "sabah günortadan sonra saat üçdə"),
    ("sq", "nesër në orën 3 pas dite"),
    ("mt", "għada fit-tlieta ta' wara nofsinhar"),
    ("mt", "għada fit-tlieta waranofsinhar"),
    ("hy", "վաղը կեսօրից հետո ժամը 3"),
    ("he", "מחר בשעה 3 אחרי הצהריים"),
    ("cy", "yfory am 3 y prynhawn"),
    ("ru", "завтра в 3 часа пополудни"),
    ("ru", "завтра в 3 часа после полудня"),
    ("uk", "завтра о 3 годині пополудні"),
    ("uk", "завтра о 3 після обіду"),
    ("be", "заўтра а 3 папаўдні"),
    ("et", "homme kell 3 pärast lõunat"),
    ("is", "á morgun klukkan 3 eftir hádegi"),
    ("eo", "morgaŭ posttagmeze je la tria"),
])
def test_three_after_noon_tomorrow(lang, text):
    three = datetime(2027, 9, 16, 15)
    assert read(lang, text) == (three, three + timedelta(minutes=1), "")


@pytest.mark.parametrize("lang, text", [
    ("fa", "فردا ساعت ۹ قبل از ظهر"),
    ("hr", "sutra u 9 prije podne"),
    ("sr", "sutra u 9 pre podne"),
    ("bg", "утре в 9 преди обяд"),
    ("az", "sabah günortadan əvvəl saat doqquzda"),
    ("sq", "nesër në orën 9 para dite"),
    ("he", "מחר בשעה 9 לפני הצהריים"),
    ("ar", "غدا الساعة 9 قبل الظهر"),
    ("cy", "yfory am 9 y bore"),
    ("pl", "jutro o 9 przed południem"),
    ("ru", "завтра в 9 часов до полудня"),
    ("et", "homme kell 9 enne lõunat"),
    ("is", "á morgun klukkan 9 fyrir hádegi"),
    ("tr", "yarın öğleden önce saat 9'da"),
])
def test_nine_before_noon_tomorrow(lang, text):
    nine = datetime(2027, 9, 16, 9)
    assert read(lang, text) == (nine, nine + timedelta(minutes=1), "")


def test_irish_afternoon():
    assert read("ga", "amárach ag a 3 a chlog tráthnóna")[0] == datetime(2027, 9, 16, 15)


def test_finnish_essive_behind_a_weekday():
    start, end, rest = read("fi", "perjantai-iltana kello 19-21")
    assert (start, end, rest) == (datetime(2027, 9, 17, 19), datetime(2027, 9, 17, 21, 1), "")


def test_finnish_small_hours():
    assert read("fi", "tänään varttia vaille neljä aamuyöllä") == (
        datetime(2027, 9, 15, 3, 45), datetime(2027, 9, 15, 3, 46), "")


def test_basque_ten_at_night():
    assert read("eu", "gaur gaueko hamarretan")[0] == datetime(2027, 9, 15, 22)


def test_malay_this_afternoon_is_today_when_it_has_ended():
    assert read("ms", "petang ini", datetime(2027, 9, 15, 22)) == (
        datetime(2027, 9, 15, 14), datetime(2027, 9, 15, 19), "")


@pytest.mark.parametrize("lang, text, day, first, last", [
    ("cy", "yfory yn y bore", 16, 0, 12),
    ("cy", "dydd Llun nesaf yn y bore", 20, 0, 12),
    ("is", "á morgun að nóttu", 16, 0, 6),
    ("bg", "утре след обяд", 16, 14, 18),
    ("el", "αύριο μετά το μεσημέρι", 16, 12, 17),
    ("fa", "فردا بعد از ظهر", 16, 12, 19),
    ("hr", "sutra poslije podne", 16, 12, 18),
])
def test_two_words_without_a_clock_name_the_band(lang, text, day, first, last):
    """The bands are the CLDR 47 day periods of the language."""
    assert read(lang, text) == (datetime(2027, 9, day, first), datetime(2027, 9, day, last), "")


@pytest.mark.parametrize("lang, text", [
    ("ru", "три часа дня"),
    ("ru", "восемь часов утра"),
    ("uk", "вісім годин ранку"),
])
def test_hour_with_a_part_of_the_day_is_no_length(lang, text):
    """The genitive behind the hour makes a clock: "три часа дня" is 15:00."""
    assert extract_duration(text, lang) is None


@pytest.mark.parametrize("text, hour, rest", [
    ("शुक्रवार दोपहर से पहले 10 बजे बैठक", 10, "बैठक"),
    ("शुक्रवार दोपहर 1 बजे बैठक", 13, "बैठक"),
])
def test_hindi_before_midday(text, hour, rest):
    start = datetime(2027, 9, 17, hour)
    assert read("hi", text) == (start, start + timedelta(minutes=1), rest)
