"""A number behind "after" is an hour or a count, unless it is a day of the month.

The anchor is Monday 2026-06-01: the Fridays after it are 5, 12 and 19 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def day(n):
    return datetime(2026, 6, n), datetime(2026, 6, n + 1)


def bounds(found):
    return found.span.start.datetime(), found.span.end.datetime()


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,n", [
    ("en", "see you friday after 5", 5),
    ("en", "dinner on saturday after 8", 6),
    ("en", "friday after 10 minutes", 5),
    ("en", "monday after 3 beers", 1),
    ("en", "june 5 friday after 8", 5),
    ("pt", "sexta-feira depois das 18 horas", 5),
    ("gl", "o venres despois das 5", 5),
    ("it", "venerdì dopo le 17", 5),
    ("fr", "vendredi après 5", 5),
    ("nl", "vrijdag na 5", 5),
    ("ro", "vineri după 17", 5),
    ("pl", "w piątek po 18 zadzwoń", 5),
    ("cs", "v pátek po 17", 5),
    ("ru", "в пятницу после 17", 5),
    # an ordinal of the hour
    ("pl", "w piątek po piątej", 5),
    ("cs", "v pátek po páté", 5),
    ("sk", "v piatok po piatej", 5),
    ("sl", "v petek po peti", 5),
    ("ru", "в пятницу после пятой", 5),
    ("uk", "у п'ятницю після п'ятої", 5),
    ("ar", "يوم الجمعة بعد الخامسة", 5),
    ("en", "friday after five", 5),
    ("lt", "penktadienį po 10 dienų", 5),
    ("be", "у пятніцу пасля пятай", 5),
    ("he", "יום שישי אחרי חמש", 5),
    ("pl", "w piątek po 5 tego typu spotkaniach", 5),
])
def test_an_hour_or_a_count_moves_no_day(lang, text, n, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert bounds(extract_timespan(text, lang, anchor)) == day(n)
    assert day(n) in [bounds(m) for m in extract_timespans(text, lang, anchor)]


def test_a_range_of_days_keeps_its_end():
    found = extract_timespan("open monday to friday after 5", "en",
                             datetime(2026, 6, 1, 9))
    assert bounds(found) == (day(1)[0], day(5)[1])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("en", "friday after 5 pm"),
    ("de", "am freitag nach 17 uhr"),
    ("es", "el viernes después de las 5 de la tarde"),
    ("it", "venerdì dopo le 5 del pomeriggio"),
])
def test_a_clock_behind_after_joins_the_day(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    clock = datetime(2026, 6, 5, 17), datetime(2026, 6, 5, 17, 1)
    assert bounds(extract_timespan(text, lang, anchor)) == clock
    assert [bounds(m) for m in extract_timespans(text, lang, anchor)] == [clock]


@pytest.mark.parametrize("lang,text,n", [
    ("en", "the monday after the 5th", 8),
    ("en", "friday after the 15th", 19),
    ("en", "the first friday after the 15th", 19),
    ("en", "two fridays after the 5th", 19),
    ("en", "friday after 5 june", 12),
    ("fr", "le vendredi après le 15", 19),
    ("de", "der erste freitag nach dem 15.", 19),
    ("es", "el primer viernes después del 15", 19),
    ("pt", "a sexta-feira depois do dia 15", 19),
    ("pt", "a sexta-feira depois do 15", 19),
    ("it", "il venerdì dopo il 15", 19),
    ("ru", "в пятницу после 15-го", 19),
    # the weekday is counted
    ("en", "the first friday after 15", 19),
    ("en", "two fridays after 15", 26),
    ("es", "el primer viernes después de 15", 19),
    ("pl", "pierwszy piątek po trzynastym", 19),
    ("pl", "drugi piątek po 15", 26),
    ("ro", "a doua vineri după 15", 26),
    ("ro", "prima vineri după 13", 19),
    ("ru", "первая пятница после 13", 19),
    # an ordinal in words
    ("en", "friday after fifteenth", 19),
    ("pl", "w piątek po piętnastym", 19),
    ("ru", "в пятницу после пятнадцатого", 19),
    ("uk", "у п'ятницю після п'ятнадцятого", 19),
    ("cs", "v pátek po patnáctém", 19),
    ("sk", "v piatok po pätnástom", 19),
    ("sl", "v petek po petnajstem", 19),
    ("hr", "u petak nakon petnaestog", 19),
    ("sr", "у петак после петнаестог", 19),
    ("bg", "в петък след петнадесети", 19),
    ("et", "reedel pärast viieteistkümnendat", 19),
    ("ar", "يوم الجمعة بعد الخامس عشر", 19),
    ("fa", "جمعه بعد از پانزدهم", 19),
    # a word for the day of the month
    ("ru", "в пятницу после 15 числа", 19),
    ("uk", "у п'ятницю після 15 числа", 19),
    ("bg", "в петък след 15 число", 19),
    ("lt", "penktadienį po 15 dienos", 19),
    ("pl", "w piątek po 13 bm.", 19),
    ("be", "у пятніцу пасля 15 чысла", 19),
    ("pl", "w piątek po 15 tego miesiąca", 19),
    ("lt", "penktadienį po 15 d.", 19),
    ("he", "יום שישי אחרי 15 בחודש", 19),
    ("he", "יום שישי אחרי 15 לחודש", 19),
    ("ms", "Jumaat selepas 15hb", 19),
    ("ms", "Jumaat selepas 15 hb", 19),
    ("fa", "جمعه بعد از ۱۵ام", 19),
    ("ar", "يوم الجمعة بعد 15 من الشهر", 19),
    ("be", "у пятніцу пасля пятнаццатага", 19),
    ("be", "у пятніцу пасля дзясятага", 12),
    ("be", "у пятніцу пасля дваццаць пятага", 26),
    ("be", "у панядзелак пасля дзясятага", 15),
    ("he", "ביום שישי אחרי החמישה עשר", 19),
    ("he", "יום שישי אחרי העשרים וחמישה", 26),
    ("he", "יום ראשון אחרי האחד עשר", 14),
])
def test_a_day_of_the_month_counts_the_weekday(lang, text, n):
    found = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert bounds(found) == day(n)
