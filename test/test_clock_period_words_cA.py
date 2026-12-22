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
    ("es", "las doce de la noche", (1, 0, 0)),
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
     datetime(2026, 11, 26, 6)),
])
def test_already_fixed_reading(lang, text, anchor, want):
    assert extract_timespan(text, lang, anchor).span.start_datetime == want


# Aragonese "ta" is also "to" and "until": it makes no clock
@pytest.mark.parametrize("text", ["tres ta cuatro personas"])
def test_ta_is_no_clock_word(text):
    assert extract_timespan(text, "an", ANCHOR) is None
