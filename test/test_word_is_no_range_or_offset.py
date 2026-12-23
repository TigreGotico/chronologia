# -*- coding: utf-8 -*-
"""Words that were read as a date or a range, and forms that read nothing.

Every expected instant is worked out by hand from the anchor of its row.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans
from chronologia.extract import extract_recurrence

# Tuesday 2017-06-27
A13 = datetime(2017, 6, 27, 13, 4)


def dt(*parts):
    return datetime(*parts)


ROWS = [
    # #1714: a number past 12 before "to" counts minutes
    ("en", "twenty to nine in the evening", A13, dt(2017, 6, 27, 20, 40),
     dt(2017, 6, 27, 20, 41), ""),
    # #1013: the infinitive "to" opens no range
    ("en", "remind me to call the bank tomorrow morning", A13,
     dt(2017, 6, 28, 6, 0), dt(2017, 6, 28, 12, 0),
     "remind me to call the bank"),
    # a "to" beside a bound still joins a range
    ("en", "5 to 9 am", A13, dt(2017, 6, 28, 5, 0), dt(2017, 6, 28, 9, 1), ""),
    ("en", "monday to friday", A13, dt(2017, 7, 3), dt(2017, 7, 8), ""),
    # #1789: Wednesday 2026-06-10, the next Friday is the 12th
    ("en", "since january until friday", dt(2026, 6, 10, 9, 0),
     dt(2026, 1, 1), dt(2026, 6, 13), ""),
    # #1743
    ("en", "meet me at 12 noon", dt(2026, 12, 4, 10, 0),
     dt(2026, 12, 4, 12, 0), dt(2026, 12, 4, 12, 1), "meet me"),
    ("en", "meet me at 12 noon", A13, dt(2017, 6, 28, 12, 0),
     dt(2017, 6, 28, 12, 1), "meet me"),
    ("en", "at 12 midnight", A13, dt(2017, 6, 28, 0, 0),
     dt(2017, 6, 28, 0, 1), ""),
    # #1396, es
    ("es", "cuarto para las tres de la tarde", dt(2026, 11, 25, 10, 0),
     dt(2026, 11, 25, 14, 45), dt(2026, 11, 25, 14, 46), ""),
]


@pytest.mark.parametrize("lang, text, anchor, start, end, rest", ROWS)
def test_reading(lang, text, anchor, start, end, rest):
    got = extract_timespan(text, lang, anchor)
    assert got is not None
    assert (got.span.start.datetime(), got.span.end.datetime()) == (start, end)
    assert got.remainder == rest


@pytest.mark.parametrize("lang, text", [
    # #1778, #1679: "in" takes its count after it
    ("en", "i spent a third of the month in paris"),
])
def test_in_after_its_count_is_no_offset(lang, text):
    assert extract_timespan(text, lang, A13) is None


@pytest.mark.parametrize("lang, text", [("en", "a day in may")])
def test_a_day_in_a_month_is_no_day_offset(lang, text):
    got = extract_timespan(text, lang, A13)
    assert got.span.start.datetime() == dt(2018, 5, 1)


@pytest.mark.parametrize("lang, text", [
    ("de", "jeden Montag 10 mal"),
    ("es", "cada lunes 10 veces"),
    ("fr", "toutes les lundis 10 fois"),
    ("it", "ogni lunedì 10 volte"),
    ("nl", "elke maandag 10 keer"),
    ("pt", "toda segunda 10 vezes"),
    ("ca", "cada dilluns 10 vegades"),
    ("gl", "cada luns 10 veces"),
])
def test_repeat_count(lang, text):
    # #1322
    got = extract_recurrence(text, lang, dt(2026, 11, 22, 9, 0))
    assert str(got.recurrence) == "FREQ=WEEKLY;COUNT=10;BYDAY=MO"
    assert got.remainder == ""


def test_a_count_word_is_no_minute():
    got = extract_recurrence("jeden Montag um 9 Uhr 10 mal", "de",
                             dt(2026, 11, 22, 9, 0))
    assert str(got.recurrence) == "FREQ=WEEKLY;COUNT=10;BYDAY=MO;BYHOUR=9"
    assert got.remainder == ""


def _read(lang, text):
    got = extract_timespan(text, lang, A13)
    return got.span.start.datetime(), got.span.end.datetime()


@pytest.mark.parametrize("lang, text, start, end", [
    ("de", "heute arbeite ich bis etwa 17 Uhr", dt(2017, 6, 27), dt(2017, 6, 27, 17, 1)),
    ("nl", "we zijn vandaag open tot ongeveer 18 uur", dt(2017, 6, 27), dt(2017, 6, 27, 18, 1)),
    ("en", "tomorrow we are closed until about noon", dt(2017, 6, 28), dt(2017, 6, 28, 12, 1)),
    ("en", "9am sharp to around 5pm", dt(2017, 6, 28, 9), dt(2017, 6, 28, 17, 1)),
    ("es", "hoy abierto hasta aproximadamente las 9 de la noche", dt(2017, 6, 27), dt(2017, 6, 27, 21, 1)),
    ("fr", "aujourd'hui ouvert jusqu'à environ 18 heures", dt(2017, 6, 27), dt(2017, 6, 27, 18, 1)),
    ("fr", "demain fermé jusqu'à environ midi", dt(2017, 6, 28), dt(2017, 6, 28, 12, 1)),
    ("pt", "amanhã fechado até cerca do meio-dia", dt(2017, 6, 28), dt(2017, 6, 28, 12, 1)),
    ("it", "domani chiuso fino a circa mezzogiorno", dt(2017, 6, 28), dt(2017, 6, 28, 12, 1)),
    ("ru", "сегодня открыто примерно до 18 часов", dt(2017, 6, 27), dt(2017, 6, 27, 18, 1)),
])
def test_words_beside_until_keep_the_range(lang, text, start, end):
    assert _read(lang, text) == (start, end)


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1934")
@pytest.mark.parametrize("text, day, hours", [
    ("tomorrow we go to the beach at 10", 28, (10,)),
    ("today i need to talk to anna at 5", 27, (5, 17)),
])
def test_a_to_beside_words_is_no_range(text, day, hours):
    start, _ = _read("en", text)
    assert start.day == day and start.hour in hours


# Tuesday 2017-06-27: twelve in an evening is the midnight that ends the day
TODAY, TOMORROW, FRIDAY = dt(2017, 6, 28), dt(2017, 6, 29), dt(2017, 7, 1)


@pytest.mark.parametrize("lang, text, start", [
    ("de", "heute Abend um 12 Uhr", TODAY),
    ("de", "heute Abend um 12:30", dt(2017, 6, 28, 0, 30)),
    ("de", "morgen Abend um 12 Uhr", TOMORROW),
    ("de", "Freitag Abend um 12 Uhr", FRIDAY),
    ("de", "um 12 Uhr heute Abend", TODAY),
    ("de", "um 12 Uhr abends", TODAY),
    ("en", "tomorrow evening at 12", TOMORROW),
    ("en", "friday evening at 12", FRIDAY),
    ("nl", "morgenavond om 12", TOMORROW),
    ("nl", "vrijdagavond om 12 uur", FRIDAY),
    ("nl", "vanavond om 12 uur", TODAY),
    ("nl", "'s avonds om 12 uur", TODAY),
    ("nl", "om 12 uur 's avonds", TODAY),
    ("es", "mañana por la noche a las 12", TOMORROW),
    ("pt", "hoje à noite às 12", TODAY),
    ("gl", "mañá pola noite ás 12", TOMORROW),
    ("ca", "demà a la nit a les 12", TOMORROW),
    ("it", "domani sera alle 12", TOMORROW),
    ("fr", "demain soir à 12h", TOMORROW),
    ("ru", "завтра вечером в 12", TOMORROW),
    ("ru", "в 12 вечера", TODAY),
    ("uk", "завтра ввечері о 12", TOMORROW),
    ("uk", "о 12 вечора", TODAY),
    ("da", "i morgen aften klokken 12", TOMORROW),
    ("sv", "i morgon kväll klockan 12", TOMORROW),
    ("nb", "i morgen kveld klokken 12", TOMORROW),
])
def test_twelve_in_an_evening_ends_the_day(lang, text, start):
    assert _read(lang, text)[0] == start


def test_every_span_reader_ends_the_named_day():
    found = extract_timespans("morgen Abend um 12 Uhr", "de", A13)
    assert [m.span.start.datetime() for m in found] == [TOMORROW]


@pytest.mark.parametrize("lang, text, rest", [
    ("es", "una vez cada 3 días", "una vez"),
    ("es", "una vez cada semana", "una vez"),
    ("nl", "een keer elke week", "een keer"),
    ("ca", "una vegada cada 3 dies", "una vegada"),
    ("gl", "unha vez cada semana", "unha vez"),
    ("pt", "uma vez cada semana", "uma vez"),
    ("de", "3 mal jede Woche", "3 mal"),
    ("fr", "deux fois chaque mois", "deux fois"),
    ("it", "due volte ogni settimana", "due volte"),
    ("en", "3 times every week", "3 times"),
])
def test_a_count_before_every_is_no_total(lang, text, rest):
    got = extract_recurrence(text, lang, dt(2026, 11, 22, 9, 0))
    assert "COUNT" not in str(got.recurrence)
    assert got.remainder == rest


@pytest.mark.parametrize("lang, text, start, end", [
    # an end past 12 makes a bare 12 noon, whatever the left side spells
    ("de", "von 12 Uhr bis 14 Uhr", dt(2017, 6, 28, 12), dt(2017, 6, 28, 14, 1)),
    ("de", "von zwölf bis vierzehn Uhr", dt(2017, 6, 27, 12), dt(2017, 6, 27, 14, 1)),
    ("de", "morgen von 12 bis 14 Uhr", dt(2017, 6, 28, 12), dt(2017, 6, 28, 14, 1)),
    ("de", "morgen von 13 bis 14 Uhr", dt(2017, 6, 28, 13), dt(2017, 6, 28, 14, 1)),
    ("en", "from 12 o'clock to 14:00", dt(2017, 6, 28, 12), dt(2017, 6, 28, 14, 1)),
    ("nb", "fra klokken 12 til klokken 14", dt(2017, 6, 28, 12), dt(2017, 6, 28, 14, 1)),
    # a number past 12 counts minutes only before an hour of 1 to 12
    ("en", "13 to 15 in the afternoon", dt(2017, 6, 28, 13), dt(2017, 6, 28, 15, 1)),
    ("en", "13 to 5 pm", dt(2017, 6, 28, 13), dt(2017, 6, 28, 17, 1)),
    ("en", "at 17 30 hours", dt(2017, 6, 27, 17, 30), dt(2017, 6, 27, 17, 31)),
    # an ordinal before a count word is no hour
    ("es", "la primera vez el lunes", dt(2017, 7, 3), dt(2017, 7, 4)),
    ("ca", "la primera vegada dilluns", dt(2017, 7, 3), dt(2017, 7, 4)),
    ("gl", "a primeira vez o luns", dt(2017, 7, 3), dt(2017, 7, 4)),
])
def test_neighbour_readings(lang, text, start, end):
    assert _read(lang, text) == (start, end)


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1580")
@pytest.mark.parametrize("text, hour, minute", [
    ("tien minuten over drie uur", 15, 10),
    ("vijf minuten over half drie", 14, 35),
])
def test_nl_minutes_after_the_hour(text, hour, minute):
    start, _ = _read("nl", text)
    assert (start.hour, start.minute) == (hour, minute)


def test_a_24_hour_end_is_not_moved_by_the_evening():
    got = extract_timespan("von 12 bis 14 Euro am Abend", "de", A13)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        dt(2017, 6, 27, 18), dt(2017, 6, 28))
    assert got.remainder == "12 14 Euro"


def test_a_range_in_an_evening_keeps_the_title():
    got = extract_timespan("Treffen von 10 bis 12 Uhr abends", "de", A13)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        dt(2017, 6, 27, 22), dt(2017, 6, 28, 0, 1))
    assert got.remainder == "Treffen"


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1943")
def test_nl_a_day_before_a_range_that_ends_at_midnight():
    got = extract_timespan("vrijdag van 10 tot 12 uur 's avonds", "nl", A13)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        dt(2017, 6, 30, 22), dt(2017, 7, 1, 0, 1))


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1946")
@pytest.mark.parametrize("text, start", [
    ("am Freitagabend um 12", dt(2017, 7, 1)),
    ("am Freitagabend um 8", dt(2017, 6, 30, 20)),
])
def test_de_weekday_and_day_part_compound(text, start):
    assert _read("de", text)[0] == start


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1947")
@pytest.mark.parametrize("lang, text", [
    ("de", "Seite 12 heute Abend lesen"),
    ("en", "read page 12 this evening"),
])
def test_a_label_number_is_no_clock(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 27, 18), dt(2017, 6, 28))
