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


@pytest.mark.parametrize("text, rest", [
    ("demà a mig matí", ""),
    ("quin temps fa demà a mig matí?", "quin temps fa"),
])
def test_catalan_middle_of_the_morning(text, rest):
    assert read("ca", text) == (datetime(2027, 9, 16, 6), datetime(2027, 9, 16, 12), rest)


def test_catalan_middle_of_the_afternoon():
    assert read("ca", "divendres a mitja tarda") == (
        datetime(2027, 9, 17, 13), datetime(2027, 9, 17, 19), "")


def test_catalan_half_past_eight_in_the_evening():
    assert read("ca", "les 8 i mitja de la tarda")[0] == datetime(2027, 9, 15, 20, 30)


@pytest.mark.parametrize("lang", (
    "an ar ast az be bg bn ca cs da el en eo es et eu fa fi fil fr fy gl ha he hi hr hu "
    "hy id is it ja ka ko lt lv mk ms mt mwl mwr nb nl nn oc pl pt ru sk sl sq sr sv sw "
    "ta th tr uk vi zh").split())
@pytest.mark.parametrize("hour", [9, 13, 23])
def test_am_and_pm_behind_a_digit_clock(lang, hour):
    """The next 09:30 and the next 21:30."""
    said = datetime(2027, 9, 15, hour)
    assert read(lang, "9:30 am", said)[::2] == (
        datetime(2027, 9, 15 + (hour > 9), 9, 30), "")
    assert read(lang, "9:30 pm", said)[::2] == (
        datetime(2027, 9, 15 + (hour > 21), 21, 30), "")


@pytest.mark.parametrize("lang", ["cy", "de", "ga", "kab", "ro"])
def test_am_that_is_also_a_word_leaves_the_clock_as_written(lang):
    assert read(lang, "9:30 am", datetime(2027, 9, 15, 13))[0] == datetime(2027, 9, 16, 9, 30)


@pytest.mark.parametrize("lang, text, start", [
    ("de", "um 8 am Abend", datetime(2027, 9, 15, 20)),
    ("de", "um 12 am Montag", datetime(2027, 9, 20, 12)),
    ("ro", "vineri la 12 am prânzul", datetime(2027, 9, 17, 12)),
])
def test_am_that_is_also_a_word_is_no_part_of_the_day(lang, text, start):
    assert read(lang, text)[0] == start


def test_german_am_is_no_part_of_the_day():
    assert read("de", "9:30 am Freitag")[0] == datetime(2027, 9, 17, 9, 30)


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text, start", [
    ("sta mattina", datetime(2027, 9, 15, 6)),
    ("riunione sta mattina alle 9", datetime(2027, 9, 15, 9)),
    ("sta sera", datetime(2027, 9, 15, 18)),
    ("cena sta sera alle 8", datetime(2027, 9, 15, 20)),
    ("sveglia alle 3 sta notte", datetime(2027, 9, 16, 3)),
])
def test_italian_sta_names_the_part_of_today(text, start, hour):
    """"sta" is "questa": a part of today stays today when it is over."""
    assert read("it", text, datetime(2027, 9, 15, hour))[0] == start
    assert read("it", text.replace("sta ", "questa "),
                datetime(2027, 9, 15, hour))[0] == start


def test_italian_sta_as_a_verb_is_no_demonstrative():
    assert read("it", "come sta domani mattina")[::2] == (datetime(2027, 9, 16, 6), "come sta")


@pytest.mark.parametrize("lang, text, start, end", [
    ("hi", "आज दोपहर बाद पाँच बजे से सात बजे तक", 17, 19),
    ("hi", "आज दोपहर बाद तीन बजे", 15, 15),
    ("gl", "hoxe ás 9 en punto da noite", 21, 21),
    ("gl", "hoxe ás 11 en punto da mañá", 11, 11),
    ("fi", "tänä iltapäivänä kello 3", 15, 15),
    ("fi", "tänä iltana kello 8", 20, 20),
])
def test_the_words_around_the_clock_are_read(lang, text, start, end):
    span_start, span_end, rest = read(lang, text)
    assert (span_start, rest) == (datetime(2027, 9, 15, start), "")
    assert span_end == datetime(2027, 9, 15, end, 1)


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text, start", [("tänä aamuna", 5), ("tänä iltapäivänä", 12),
                                         ("tänä iltana", 18)])
def test_finnish_this_part_of_the_day_is_today(text, start, hour):
    """CLDR 47 dayPeriods: fi morning1 05:00, afternoon1 12:00, evening1 18:00."""
    span_start, _, rest = read("fi", text, datetime(2027, 9, 15, hour))
    assert (span_start, rest) == (datetime(2027, 9, 15, start), "")


@pytest.mark.parametrize("lang, text, hour", [
    ("it", "domani alle 9 in punto di sera", 21),
    ("it", "domani alle 9 in punto", 9),
    ("es", "mañana a las 9 en punto de la noche", 21),
    ("es", "mañana a las 9 en punto", 9),
    ("pt", "amanhã às 9 em ponto da noite", 21),
    ("pt", "amanhã às 9 horas em ponto", 9),
])
def test_the_exact_hour_is_part_of_the_clock(lang, text, hour):
    start, end, rest = read(lang, text)
    assert (start, rest) == (datetime(2027, 9, 16, hour), "")
    assert end == datetime(2027, 9, 16, hour, 1)
