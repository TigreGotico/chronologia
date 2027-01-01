"""Spoken clock times with a day period in es, ca, gl, an, ast and it.

Each expected value is clock arithmetic on the words.
"""
from datetime import datetime

import pytest

from chronologia import extract_candidates, extract_timespan

ANCHOR = datetime(2026, 6, 1)

READINGS = [
    # #1773: the zero before a one-digit minute
    ("es", "a las tres cero cinco de la tarde", (1, 15, 5)),
    ("es", "la una cero cinco de la madrugada", (1, 1, 5)),
    # RAE/ASALE, DPD "hora" 2.1: twelve "de la mañana" or "del mediodía" is noon
    ("es", "las doce de la mañana", (1, 12, 0)),
    ("es", "las doce menos cuarto de la mañana", (1, 11, 45)),
    ("es", "las doce menos cuarto de la noche", (1, 23, 45)),
    # the midnight that ends the anchor's day (ruling 40)
    ("es", "las doce de la noche", (2, 0, 0)),
    ("es", "las doce de la madrugada", (1, 0, 0)),
    ("es", "las doce y media del mediodía", (1, 12, 30)),
    ("es", "la una del mediodía", (1, 13, 0)),
    ("es", "a las nueve del mediodía", (1, 9, 0)),
    # #1774 and the quarter hours of "migdia"
    ("ca", "a les una i deu del migdia", (1, 13, 10)),
    ("ca", "les dotze del migdia", (1, 12, 0)),
    ("ca", "les onze del migdia", (1, 11, 0)),
    ("ca", "un quart d'una del migdia", (1, 12, 15)),
    ("ca", "un quart d'una de la tarda", (1, 12, 15)),
    ("ca", "un quart d'una de la nit", (1, 0, 15)),
    ("ca", "dos quarts de dues del migdia", (1, 13, 30)),
    # #1422: a masculine day part after "aquest"
    ("ca", "a les 8 aquest vespre", (1, 20, 0)),
    ("ca", "a les 12 aquest matí", (1, 12, 0)),
    ("gl", "oito vinte da mañá", (1, 8, 20)),
    ("gl", "dez trinta da mañá", (1, 10, 30)),
    ("gl", "catro corenta e cinco da tarde", (1, 16, 45)),
    ("gl", "oito cero cinco da noite", (1, 20, 5)),
    ("an", "tres vinte d'a tarde", (1, 15, 20)),
    ("an", "dos oradas d'a tarde", (1, 14, 0)),
    ("an", "siet oradas d'o maitín", (1, 7, 0)),
    ("ast", "cuatro quince de la tarde", (1, 16, 15)),
    ("ast", "tres cero cinco de la madrugada", (1, 3, 5)),
    ("ast", "seis y cuartu de la tarde", (1, 18, 15)),
    # #1406: the minutes after the past word follow the hour
    ("es", "tres y diez", (1, 3, 10)),
    ("it", "tre e dieci", (1, 3, 10)),
    ("ro", "trei și zece", (1, 3, 10)),
    ("ast", "tres y diez", (1, 3, 10)),
    ("ast", "a les 13 y 30", (1, 13, 30)),
    # Treccani, "notte"
    ("it", "le undici e venti di notte", (1, 23, 20)),
    ("it", "le nove di notte", (1, 21, 0)),
]


@pytest.mark.parametrize("lang,text,want", READINGS)
def test_clock_reading(lang, text, want):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None, text
    start = found.span.start_datetime
    assert (start.day, start.hour, start.minute) == want


@pytest.mark.parametrize("lang,text", [
    ("es", "tres y diez"), ("it", "tre e dieci"), ("ro", "trei și zece"),
    ("es", "las tres y diez"),
])
def test_no_minute_three_of_hour_ten(lang, text):
    times = [(c.span.start.hour, c.span.start.minute)
             for c in extract_candidates(text, lang, ANCHOR)]
    assert (10, 3) not in times


# #1300: the "del" of a date after a clock does not stop the fraction
@pytest.mark.parametrize("lang,text", [
    ("ca", "a les deu i quart del dia 14 de març"),
    ("ast", "a les diez y cuartu del día 14 de marzu"),
])
def test_fraction_before_a_date(lang, text):
    found = extract_timespan(text, lang, datetime(2026, 11, 22, 9))
    assert found.span.start_datetime == datetime(2027, 3, 14, 10, 15)


@pytest.mark.parametrize("lang,text,anchor,want", [
    ("es", "a las 2 esta noche", datetime(2017, 6, 27, 5, 59),
     datetime(2017, 6, 28, 2)),
    ("pt", "às 5 esta noite", datetime(2017, 6, 27, 5, 59),
     datetime(2017, 6, 28, 5)),
    ("it", "stasera dieci meno un quarto", datetime(2026, 10, 17, 12),
     datetime(2026, 10, 17, 21, 45)),
    ("it", "il campo da tennis per questa sera alle nove",
     datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27, 21)),
    ("es", "salió de mañana", datetime(2026, 11, 26, 12),
     datetime(2026, 11, 27, 6)),
])
def test_already_fixed_reading(lang, text, anchor, want):
    assert extract_timespan(text, lang, anchor).span.start_datetime == want


# Aragonese "ta" is also "to" and "until": it makes no clock
@pytest.mark.parametrize("text", ["tres ta cuatro personas"])
def test_ta_is_no_clock_word(text):
    assert extract_timespan(text, "an", ANCHOR) is None


# notte holds 6 and 7 in the morning (CLDR night1, 00:00-06:00); 10 and 11 are
# the evening side of the night
@pytest.mark.parametrize("text,hour", [
    ("alle 6 di notte", 6), ("alle sei della notte", 6),
    ("alle 7 di notte", 7), ("alle 2 di notte", 2),
    ("alle 10 di notte", 22), ("alle 11 di notte", 23),
])
def test_italian_night_hour(text, hour):
    found = extract_timespan(text, "it", ANCHOR)
    assert found.span.start_datetime.hour == hour


def test_italian_night_shift_is_eight_hours():
    found = extract_timespan("lavoro dalle 22 alle 6 di notte", "it", ANCHOR)
    length = found.span.end_datetime - found.span.start_datetime
    assert length.total_seconds() // 3600 == 8


@pytest.mark.parametrize("lang,text", [
    ("it", "hotel 5 notte"), ("it", "camera 6 notte"),
    ("it", "1 notte in hotel"), ("it", "erano in 10 di notte"),
    ("es", "el menú 3 del mediodía"), ("es", "turno 2 del mediodía"),
    ("es", "el tren 4 del mediodía"), ("ca", "vam ser 5 aquest vespre"),
    ("ast", "13 y 30 euros"), ("ast", "los años 20 y 30"),
    ("ast", "13 y 30 persones"),
    ("ca", "hem venut 20 aquest matí"), ("ca", "capítol 3 aquest matí"),
    ("ca", "quedem 1 i 10 del migdia"), ("it", "siamo in 20 di notte"),
])
def test_a_count_before_a_day_part_is_no_clock(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is None or (found.span.end_datetime
                             - found.span.start_datetime).total_seconds() > 60


@pytest.mark.parametrize("text,day", [
    ("el 3 y el 10 de marzu", 10), ("el 3 y 10 de marzu vamos a Uviéu", 10),
    ("el 5 y 10 de marzu", 10), ("el cinco y quince de marzu", 15),
])
def test_asturian_days_in_a_list_are_no_clock(text, day):
    found = extract_timespan(text, "ast", ANCHOR)
    start = found.span.start_datetime
    assert (start.month, start.day, start.hour) == (3, day, 0)


JUNE = datetime(2026, 6, 1)


@pytest.mark.parametrize("lang,text,start", [
    # the hour word "ore" leads a lone hour before "di notte"
    ("it", "ore 3 di notte", datetime(2026, 6, 1, 3)),
    ("it", "alle ore 3 di notte", datetime(2026, 6, 1, 3)),
    ("it", "domani ore 3 di notte", datetime(2026, 6, 2, 3)),
    ("it", "ore 23 di notte", datetime(2026, 6, 1, 23)),
    ("ca", "a les 3 aquest matí", datetime(2026, 6, 1, 3)),
    ("ca", "les 3 aquest matí", datetime(2026, 6, 1, 3)),
    ("es", "las 2 del mediodía", datetime(2026, 6, 1, 14)),
    ("es", "la 1 del mediodía", datetime(2026, 6, 1, 13)),
    ("ast", "a les tres y diez", datetime(2026, 6, 1, 3, 10)),
    ("ast", "les tres y diez", datetime(2026, 6, 1, 3, 10)),
    ("ast", "a la una y diez", datetime(2026, 6, 1, 1, 10)),
    ("ast", "a les tres y diez del día 14", datetime(2026, 6, 14, 3, 10)),
    ("an", "a las tres e diez", datetime(2026, 6, 1, 3, 10)),
    ("an", "a las 3 e 10", datetime(2026, 6, 1, 3, 10)),
])
def test_clock_start(lang, text, start):
    assert extract_timespan(text, lang, JUNE).span.start_datetime == start


@pytest.mark.parametrize("text", [
    "dalle dieci alle due di notte", "dalle 10 alle 2 di notte",
])
def test_italian_range_borrows_the_night(text):
    span = extract_timespan(text, "it", JUNE).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 6, 1, 22), datetime(2026, 6, 2, 2, 1))


@pytest.mark.parametrize("text,day", [
    ("les fiestes del 3 y 10 de marzu", datetime(2027, 3, 10)),
    ("al 5 y 10 de marzu", datetime(2027, 3, 10)),
    ("la reunión del 5 y 12 de xunu", datetime(2026, 6, 12)),
    ("xuntes del 5 y del 12 de xunu", datetime(2026, 6, 12)),
])
def test_asturian_day_list_is_a_date(text, day):
    span = extract_timespan(text, "ast", JUNE).span
    assert span.start_datetime == day
    assert (span.end_datetime - span.start_datetime).days == 1


def test_asturian_article_opens_no_minute():
    found = extract_timespan("a les 3 y les 10", "ast", JUNE)
    assert found.span.start_datetime == datetime(2026, 6, 1, 3)
    assert found.remainder == "y les 10"


@pytest.mark.parametrize("lang,text", [
    ("ast", "ente les tres y les cinco"),
    ("ast", "temperatura de 13 y 30 graos"),
    ("ast", "más de 20 y 30 euros"),
    ("an", "13 e 30 euros"), ("an", "tres e diez euros"),
    ("an", "billets de 10 e 20 euros"), ("an", "capitols 3 e 10"),
    ("an", "ganoron 3 e 2"), ("an", "dos e dos son quatro"),
    ("an", "entre 3 e 10 personas"), ("an", "5 menos 3 euros"),
    ("an", "as páxinas tres menos diez"), ("an", "tres e diez"),
    ("es", "los 2 del mediodía"),
])
def test_no_clock(lang, text):
    assert extract_timespan(text, lang, JUNE) is None


def test_noon_of_a_numbered_day():
    found = extract_timespan("el 3 del mediodía", "es", JUNE)
    assert found.span.start_datetime == datetime(2026, 6, 3, 12)


def test_catalan_masculine_article_is_no_clock():
    span = extract_timespan("els 3 aquest matí", "ca", JUNE).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 6, 1, 6), datetime(2026, 6, 1, 12))


# a range with a part of the day leaves no joining words behind
@pytest.mark.parametrize("text,first,last,left", [
    ("de les 2 a les 4 de la tarda", 14, 16, ""),
    ("entre les 2 i les 4 de la tarda", 14, 16, ""),
    ("des de les 2 fins a les 4 de la tarda", 14, 16, ""),
    ("de les 9 a les 11 de la nit", 21, 23, ""),
    ("de les 9 a les 11 del vespre", 21, 23, ""),
    ("de les 2 hores a les 4 hores de la tarda", 14, 16, ""),
    ("reunió de les 2 a les 4 de la tarda", 14, 16, "reunió"),
    ("dilluns de les 9 a les 11 del matí", 9, 11, ""),
])
def test_catalan_range_span_and_remainder(text, first, last, left):
    found = extract_timespan(text, "ca", JUNE)
    assert (found.span.start_datetime, found.span.end_datetime,
            found.remainder) == (datetime(2026, 6, 1, first),
                                 datetime(2026, 6, 1, last, 1), left)


def test_catalan_range_after_a_day_word_is_on_that_day():
    found = extract_timespan("demà de les 2 a les 4 de la tarda", "ca", JUNE)
    assert (found.span.start_datetime, found.span.end_datetime,
            found.remainder) == (datetime(2026, 6, 2, 14),
                                 datetime(2026, 6, 2, 16, 1), "")
