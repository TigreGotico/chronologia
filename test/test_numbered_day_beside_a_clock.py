# -*- coding: utf-8 -*-
"""A day that is its article and number alone, beside a clock: "le 24 à 23h".

The expected dates come from a calendar.  1 June 2026 is a Monday.
"""
from datetime import datetime

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)
from chronologia.astrodate import AstroDate

HOURS = (9, 14, 22)


def _wrong(issue):
    return pytest.mark.xfail(strict=True, reason=f"#{issue}")


def _start(got):
    return got and got.span.start


def _at(*parts):
    return AstroDate(*parts)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,day,clock", [
    ("fr", "le 24 à 23h", 24, (23, 0)),
    ("fr", "à 23h le 24", 24, (23, 0)),
    ("fr", "rendez-vous le 24 à 10h30", 24, (10, 30)),
    ("fr", "le 24 à midi", 24, (12, 0)),
    ("fr", "le 10 à 12h", 10, (12, 0)),
    ("fr", "le 24 vers 10h", 24, (10, 0)),
    ("es", "el 24 a las 23", 24, (23, 0)),
    ("es", "a las 23 el 24", 24, (23, 0)),
    ("es", "quedamos el 24 a las 9 y media", 24, (9, 30)),
    ("es", "el 24 sobre las 10", 24, (10, 0)),
    ("it", "il 24 alle 23", 24, (23, 0)),
    ("it", "il 24 alle ore 23", 24, (23, 0)),
    ("it", "il giorno 24 alle 23", 24, (23, 0)),
    ("it", "l'11 alle 20 con Anna", 11, (20, 0)),
    ("it", "svegliami il 5 alle 6:30", 5, (6, 30)),
    ("ca", "el 24 a les 23", 24, (23, 0)),
    ("ca", "el dia 24 a les 23", 24, (23, 0)),
    ("ca", "la reunió és el 24 a les 10", 24, (10, 0)),
    ("ro", "pe data de 24 la ora 23", 24, (23, 0)),
    ("ro", "la ora 23 pe data de 24", 24, (23, 0)),
    ("ro", "ședința este pe data de 24 la ora 10", 24, (10, 0)),
])
def test_the_clock_is_on_the_numbered_day(lang, text, day, clock, hour):
    anchor = datetime(2026, 6, 1, hour)
    want = _at(2026, 6, day, *clock)
    assert _start(extract_timespan(text, lang, anchor)) == want
    assert [s.span.start for s in extract_timespans(text, lang, anchor)] \
        == [want]
    assert _start(extract_event(text, lang, anchor)) == want
    assert extract_recurrence(text, lang, anchor) is None


#: the anchor, the day in the text and the day that is meant
NEXT = [
    ((2026, 6, 24, 9), 24, (2026, 6, 24)),
    ((2026, 6, 24, 22), 24, (2026, 6, 24)),
    ((2026, 6, 24, 22), 23, (2026, 7, 23)),
    # past, and the same as English "on the 24th at 23:00"
    ((2026, 6, 24, 23, 30), 24, (2026, 6, 24)),
    ((2026, 6, 30, 14), 24, (2026, 7, 24)),
    # June has 30 days
    ((2026, 6, 1, 9), 31, (2026, 7, 31)),
    # February has 28 days in 2027 and 29 in 2028
    ((2027, 2, 1, 9), 28, (2027, 2, 28)),
    ((2027, 2, 1, 9), 29, (2027, 3, 29)),
    ((2027, 2, 1, 9), 30, (2027, 3, 30)),
    ((2027, 2, 1, 9), 31, (2027, 3, 31)),
    ((2028, 2, 1, 9), 29, (2028, 2, 29)),
    ((2027, 1, 31, 22), 29, (2027, 3, 29)),
    ((2027, 1, 31, 22), 31, (2027, 1, 31)),
]


@pytest.mark.parametrize("anchor,number,day", NEXT)
@pytest.mark.parametrize("lang,text", [
    ("en", "on the {}th at 23:00"), ("es", "el día {} a las 23"),
    ("fr", "le {} à 23h"), ("es", "el {} a las 23"), ("it", "il {} alle 23"),
    ("ca", "el {} a les 23"), ("ro", "pe data de {} la ora 23"),
])
def test_the_day_is_the_next_one_with_that_number(lang, text, anchor, number,
                                                  day):
    said = text.format(number)
    if lang == "en":
        said = said.replace("31th", "31st").replace("23th", "23rd")
    assert _start(extract_timespan(said, lang, datetime(*anchor))) \
        == _at(*day, 23, 0)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,starts", [
    ("fr", "le 24 à 10h et le 25 à 11h", [(24, 10), (25, 11)]),
    ("fr", "le 24 à 9h, le 25 à 10h et le 26 à 11h",
     [(24, 9), (25, 10), (26, 11)]),
    ("es", "el 24 a las 10 y el 25 a las 11", [(24, 10), (25, 11)]),
    ("ca", "el 24 a les 23 i el 25 a les 8", [(24, 23), (25, 8)]),
    ("ro", "pe data de 24 la ora 23 și pe data de 25 la ora 8",
     [(24, 23), (25, 8)]),
])
def test_a_list_of_numbered_days(lang, text, starts, hour):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, hour))
    assert [s.span.start for s in got] == [_at(2026, 6, d, h, 0)
                                           for d, h in starts]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("fr", "le 24"), ("es", "el 24"), ("it", "il giorno 24"), ("ca", "el 24"),
    ("ro", "pe data de 24"),
    # a score, a time of day and a dose
    ("fr", "le 8 à 9"), ("fr", "le 5 à 7"), ("es", "el 3 a 2"),
    ("it", "il 3 a 2"),
    # "the second one"
    ("it", "il quinto alle 9"), ("fr", "le 5e à 9h"),
    # a count behind the hour
    ("es", "le di el 5 a las 3 chicas"), pytest.param("es", "sube el 5 a las 12 plantas", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2679")),
    ("ca", "dona el 5 a les 3 noies"),
])
def test_a_number_that_is_no_day(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    # the next 9:00, 3:00 or 14:00 is today or tomorrow
    assert got is None or got.span.start.day in (1, 2)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,month", [
    ("ro", "luna viitoare pe data de 24 la ora 9", 7),
    ("fr", "l'année prochaine le 24 à 20h", 1),
])
def test_a_day_of_another_month_is_not_in_this_one(lang, text, month, hour):
    anchor = datetime(2026, 6, 1, hour)
    year = 2027 if month == 1 else 2026
    assert extract_timespan(text, lang, anchor).span.start == _at(year, month, 1)
    for found in extract_timespans(text, lang, anchor):
        assert found.span.start.day != 24 or found.span.start.month == month


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,month,clock", [
    ("fr", "le mois prochain le 24 à 20h", 7, 20),
    ("fr", "le 24 à 20h le mois prochain", 7, 20),
    ("fr", "le mois dernier le 24 à 20h", 5, 20),
    ("es", "el mes pasado el 24 a las 9", 5, 9),
    ("it", "il mese prossimo il 24 alle 9", 7, 9),
    ("it", "il mese scorso il 24 alle 9", 5, 9),
    ("ca", "el mes que ve el 24 a les 9", 7, 9),
    ("fr", "en juillet le 24 à 20h", 7, 20),
    ("es", "el mes que viene tengo dentista el 24 a las 9", 7, 9),
    ("es", "en julio tengo dentista el 24 a las 9", 7, 9),
])
def test_the_numbered_day_of_a_named_month(lang, text, month, clock, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert got.span.start == _at(2026, month, 24, clock)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,when", [
    ("fr", "demain soir le 2 à 20h", (2026, 6, 2, 20)),
    ("es", "mañana por la noche el 2 a las 21", (2026, 6, 2, 21)),
    ("es", "mañana por la tarde, el 2 a las 5", (2026, 6, 2, 17)),
    ("it", "domani sera il 2 alle 21", (2026, 6, 2, 21)),
    ("ca", "demà al vespre el 2 a les 21", (2026, 6, 2, 21)),
    ("ro", "mâine seară pe data de 2 la ora 21", (2026, 6, 2, 21)),
    ("fr", "dans trois jours, le 4 à 9h", (2026, 6, 4, 9)),
    ("es", "dentro de tres días el 4 a las 9", (2026, 6, 4, 9)),
    ("fr", "noël le 25 à 20h", (2026, 12, 25, 20)),
    ("es", "en navidad el 25 a las 20", (2026, 12, 25, 20)),
    # a feast counts on both sides, with words between
    ("fr", "le 25 à 20h pour noël", (2026, 12, 25, 20)),
    ("fr", "à noël on se voit le 25 à 20h", (2026, 12, 25, 20)),
    ("fr", "réveille-moi le 1er à 7h pour le nouvel an", (2027, 1, 1, 7)),
    ("fr", "le 14 à 22h pour la fête nationale", (2026, 7, 14, 22)),
    ("es", "el 24 a las 21 para nochebuena", (2026, 12, 24, 21)),
    ("es", "el 31 a las 22 para nochevieja", (2026, 12, 31, 22)),
    ("it", "svegliami il 25 alle 7 per natale", (2026, 12, 25, 7)),
    ("it", "il 15 alle 13 per ferragosto", (2026, 8, 15, 13)),
    ("ca", "el 25 a les 14 per nadal", (2026, 12, 25, 14)),
    # another weekday or part of the day leaves the number a day
    ("fr", "vendredi soir le 12 à 20h", (2026, 6, 12, 20)),
    ("fr", "le week-end prochain le 13 à 20h", (2026, 6, 13, 20)),
    ("es", "por la noche el 24 a las 21", (2026, 6, 24, 21)),
])
def test_a_number_that_repeats_the_day_in_front(lang, text, when, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert got.span.start == _at(*when)


@pytest.mark.parametrize("lang,text", [
    ("fr", "la semaine prochaine le 9 à 20h"),
    ("es", "la semana que viene el 9 a las 20"),
    ("it", "la settimana prossima il 9 alle 20"),
])
def test_a_day_that_is_not_in_the_week_beside_it(lang, text):
    """The week after 10 June 2026 is 15 to 21 June, and 9 July is not in it."""
    got = extract_timespan(text, lang, datetime(2026, 6, 10, 14))
    assert got.span.start == _at(2026, 6, 15)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,clock", [
    ("fr", "ce mois-ci le 24 à 20h", (20, 0)),
    ("es", "no olvides la cita el 24 a las 9", (9, 0)),
    ("fr", "tous les mois le 24 à 23h", (23, 0)),
    ("es", "este mes el 24 a las 9", (9, 0)),
    ("fr", "le mois prochain je déménage. rendez-vous le 24 à 20h", (20, 0)),
])
def test_a_day_of_this_month(lang, text, clock, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _start(got) == _at(2026, 6, 24, *clock)


@_wrong(2553)
@pytest.mark.parametrize("lang,text", [
    ("es", "no me despiertes el 24 a las 7"), ("it", "non svegliarmi il 24 alle 7"),
    ("ca", "no em despertis el 24 a les 7"),
    ("ro", "nu mă trezi pe data de 24 la ora 7"),
])
def test_a_not_before_the_verb(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got is None or got.span.start.day != 24


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("ca", "cada dia menys el 24 a les 9"), ("it", "tutti i giorni meno il 24 alle 9"),
    ("ro", "în fiecare zi mai puțin pe data de 24 la ora 7"),
    ("ca", "no el 24 a les 9"), ("ro", "nu pe data de 24 la ora 9"),
    ("it", "non il 24 alle 9"), ("it", "mai il 24 alle 9"),
    ("es", "no el 24 a las 9"), ("fr", "pas le 24 à 9h"),
    ("ca", "excepte el 24 a les 9"), ("es", "excepto el 24 a las 9"),
    ("it", "tutti i giorni fuorché il 24 alle 9"),
    ("it", "tutti i giorni escluso il 24 alle 9"),
    ("ro", "în fiecare zi exceptând pe data de 24 la ora 9"),
])
def test_a_day_that_is_left_out(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert got is None or got.span.start.day != 24


@pytest.mark.parametrize("lang,text", [
    ("ca", "no, el 24 a les 9"), ("ro", "nu, pe data de 24 la ora 9"),
    ("it", "oggi non posso, il 24 alle 9"),
])
def test_a_not_in_the_clause_before(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert _at(2026, 6, 24, 9, 0) in [s.span.start for s in got]


@pytest.mark.parametrize("lang,text,read", [
    ("fr", "le 1er à 9h", True), ("ca", "l'1 a les 9", True),
    ("es", "el 1 a las 9", True), ("it", "il 1 alle 9", True),
    ("fr", "deux trains, le premier à 9h et le second à 10h", False),
    ("es", "tengo dos trenes, el primero a las 9 y el segundo a las 10", False),
    ("ca", "tinc dos trens, el primer a les 9 i el segon a les 10", False),
    ("it", "due treni, il primo alle 9 e il secondo alle 10", False),
])
def test_only_a_written_one_is_the_first_of_the_month(lang, text, read):
    got = extract_timespans(text, lang, datetime(2026, 6, 10, 14))
    assert (_at(2026, 7, 1, 9, 0) in [s.span.start for s in got]) is read
    assert read or all(s.span.start.month == 6 for s in got)


def test_a_clock_in_the_next_sentence():
    got = extract_timespan("on part le 24. à 23h j'appelle", "fr",
                           datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, 1, 23, 0)


def test_a_labelled_day_with_minutes():
    got = extract_timespan("el día 14 a las 10:30", "es", datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, 14, 10, 30)


@pytest.mark.parametrize("lang,text,rule", [
    ("fr", "chaque mois le 24 à 9h", "FREQ=MONTHLY;BYMONTHDAY=24;BYHOUR=9"),
    ("es", "cada mes el 24 a las 9", "FREQ=MONTHLY;BYMONTHDAY=24;BYHOUR=9"),
    ("fr", "tous les jours sauf le 24 à 9h", "FREQ=DAILY;BYHOUR=9"),
    ("es", "todos los días menos el 24 a las 9", "FREQ=DAILY;BYHOUR=9"),
])
def test_a_rule_keeps_its_day(lang, text, rule):
    got = extract_recurrence(text, lang, datetime(2026, 6, 1, 9))
    assert got.recurrence.to_string() == rule


@pytest.mark.parametrize("lang,text,start,end", [
    ("es", "desde el 24 a las 9 hasta el 26 a las 10", (24, 9), (26, 10)),
])
def test_a_range_of_numbered_days(lang, text, start, end):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, *start, 0)
    assert got.span.end == _at(2026, 6, *end, 1)


@_wrong(2553)
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end", [
    ("fr", "le 5 à 9h jusqu'au 8 à 10h", (5, 9), (8, 10)),
    ("it", "il 5 alle 9 fino al 6 alle 10", (5, 9), (6, 10)),
])
def test_a_range_to_a_numbered_day_behind_a_contracted_article(
        lang, text, start, end, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert got.span.start == _at(2026, 6, *start)
    assert got.span.end == _at(2026, 6, *end, 1)


@_wrong(2553)
@pytest.mark.parametrize("hour", HOURS[1:])
def test_a_range_from_a_weekday_to_a_numbered_day(hour):
    got = extract_timespan("desde el lunes a las 9 hasta el 10 a las 18", "es",
                           datetime(2026, 6, 1, hour))
    assert got.span.start == _at(2026, 6, 8, 9)
    assert got.span.end == _at(2026, 6, 10, 18, 1)


@_wrong(2553)
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start", [
    ("le 5 à 9h au 8 à 2 pas de la gare", (5, 9)),
    ("le 5 à 19h au 12 à 5 min du métro", (5, 19)),
])
def test_an_address_behind_a_numbered_day_ends_no_range(text, start, hour):
    got = extract_timespan(text, "fr", datetime(2026, 6, 1, hour))
    assert got.span.start == _at(2026, 6, *start)
    assert got.span.end == _at(2026, 6, *start, 1)


@pytest.mark.parametrize("hour", HOURS)
def test_a_telephone_number_ends_no_range(hour):
    got = extract_timespan("le 5 à 18h au 06 12 34 56 78", "fr",
                           datetime(2026, 6, 1, hour))
    assert got.span.start == _at(2026, 6, 5, 18)
    assert got.span.end == _at(2026, 6, 5, 18, 1)
    assert "06 12 34 56 78" in got.remainder


@pytest.mark.parametrize("lang,text", [
    ("es", "desde el 24 a las 9 hasta 26 a las 10"),
    ("fr", "le 24 à 9h jusqu'au 26 à 10h"),
])
def test_a_range_starts_on_its_numbered_day(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, 24, 9)


@pytest.mark.parametrize("lang,text,day", [
    ("fr", "lundi à 9h au 8 à côté de la gare", 1),
    ("it", "venerdì alle 9 al 12 a destra", 5),
])
def test_an_address_ends_no_range(lang, text, day):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, day, 9)
    assert got.span.end == _at(2026, 6, day, 9, 1)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start", [
    ("fr", "demain à 9h au 3 à 10h au 5", (2, 9)),
    ("it", "domani alle 9 al 3 alle 10 al 5", (2, 9)),
    ("fr", "rendez-vous vendredi à 19h au 12 à 5 min du métro", (5, 19)),
    ("fr", "le 5 juin à 9h au 8 à 2 pas de la gare", (5, 9)),
    ("fr", "mardi à 18h au 06 à 12 34 56", (2, 18)),
])
def test_a_number_behind_an_address_ends_no_range(lang, text, start, hour):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, hour))
    assert (_at(2026, 6, *start), _at(2026, 6, *start, 1)) in [
        (s.span.start, s.span.end) for s in got]


@pytest.mark.parametrize("hour,day", [(9, 1), (14, 8), (22, 8)])
@pytest.mark.parametrize("lang,text", [
    ("fr", "lundi à 9h au 8 à 2 minutes de la gare"),
    ("it", "lunedì alle 9 al 8 a 2 minuti dalla stazione"),
])
def test_minutes_behind_an_address_end_no_range(lang, text, hour, day):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, hour))
    assert all(s.span.end.day == s.span.start.day for s in got)
    assert _at(2026, 6, day, 9) in [s.span.start for s in got]


@pytest.mark.parametrize("lang,text,start,end", [
    ("es", "desde el 24 a las 9 hasta las 18", (24, 9), (24, 18)),
    ("es", "hasta el 24 a las 22", (1, 9), (24, 22)),
    ("ca", "fins a l'11 a les 9", (1, 9), (11, 9)),
    ("ro", "până pe data de 24 la ora 22", (1, 9), (24, 22)),
])
def test_a_range_with_one_numbered_day(lang, text, start, end):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, *start, 0)
    assert got.span.end == _at(2026, 6, *end, 1)


@pytest.mark.parametrize("lang,text", [
    ("es", "el 24 desde las 10 hasta las 12"), ("fr", "tous les jours sauf le 24 à 9h"),
    ("fr", "pas le 24 à 9h"),
])
def test_a_clock_that_is_not_on_that_day_of_this_month(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert all(s.span.start.day != 24 for s in got)


@pytest.mark.parametrize("lang,text", [
    ("fr", "le 24 à 7h30 du mois prochain"),
    ("es", "el 24 a las 7:30 del mes que viene"),
])
def test_a_clock_on_that_day_of_the_next_month(lang, text):
    got, = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 7, 24, 7, 30)


@pytest.mark.parametrize("lang,text,day,clock", [
    ("fr", "le 5 à 23h vendredi", 5, (23, 0)),
    ("fr", "le 2 à 23h demain", 2, (23, 0)),
    ("es", "mañana el 2 a las 23", 2, (23, 0)),
    ("fr", "demain, le 2 à 23h", 2, (23, 0)),
    ("fr", "lundi le 22 à 23h", 22, (23, 0)),
    ("fr", "lundi, le 22 à 23h", 22, (23, 0)),
    ("es", "el lunes el 22 a las 9", 22, (9, 0)),
    ("it", "lunedì il 22 alle 9", 22, (9, 0)),
    ("ca", "dilluns el 22 a les 9", 22, (9, 0)),
    ("ro", "luni pe data de 22 la ora 9", 22, (9, 0)),
])
def test_a_day_word_that_agrees_with_the_number(lang, text, day, clock):
    """5 June 2026 is a Friday and 22 June is a Monday."""
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, day, *clock)


@_wrong(2562)
@pytest.mark.parametrize("lang,text", [
    ("es", "tomo el 22 a las 21"), ("es", "pon el 5 a las 20"),
    ("fr", "je prends le 12 à 20h"), ("fr", "mets le 2 à 20h"),
    # the French emergency numbers
    ("fr", "appelle le 15 à 20h"), ("fr", "appelle le 18 à midi"),
])
def test_a_bus_line_or_a_channel_is_no_day(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got is None or got.span.start.day == 1


@_wrong(2562)
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("fr", "lundi je prends le 12 à 8h"), ("es", "el lunes tomo el 12 a las 8"),
    ("it", "lunedì prendo il 12 alle 8"), ("ca", "dilluns agafo el 12 a les 8"),
])
def test_a_bus_line_on_a_weekday(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _start(got) == _at(2026, 6, 8, 8)


@pytest.mark.parametrize("hour", HOURS)
def test_a_weekday_morning_and_a_number_of_another_weekday(hour):
    """12 June 2026 is a Friday, so no day is right, and the text names no
    Tuesday."""
    got = extract_timespan("lundi matin le 12 à 8h", "fr",
                           datetime(2026, 6, 1, hour))
    assert got is None or got.span.start.day != 2


@pytest.mark.parametrize("hour", HOURS)
def test_a_weekday_that_agrees_with_the_number_in_the_next_month(hour):
    """2 June 2026 is a Tuesday and 2 July is a Thursday."""
    got = extract_timespan("jeudi le 2 à 23h", "fr", datetime(2026, 6, 1, hour))
    assert _start(got) == _at(2026, 7, 2, 23)


@pytest.mark.parametrize("lang,text,clock", [
    ("ro", "pe 24 la ora 23", (23, 0)),
    ("ca", "el 24 a dos quarts de vuit", (7, 30)),
    ("fr", "le 24 aux environs de 9h", (9, 0)),
    ("fr", "le 24 de 10h à 12h", (10, 0)),
    *(pytest.param(*row, marks=_wrong(2553)) for row in [
 ("fr", "le lundi 22 à 23h", (23, 0)),
    ("it", "alle 23 il 24", (23, 0)), ("ca", "a les 23 el 24", (23, 0)),
    ("es", "el 24 a eso de las 10", (10, 0)),
    ("fr", "du 24 à 8h au 26 à 10h", (8, 0)),
    ("es", "el 24 de 10 a 12", (10, 0)),
    ("es", "desde el 24 a las 9 hasta el 26", (9, 0)),
])])
def test_a_numbered_day_that_is_not_read(lang, text, clock):
    day = 22 if "22" in text else 24
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, day, *clock)


@pytest.mark.parametrize("lang,text,clock", [
    # a bare hour before a noun or a verb
    ("es", "el 24 a las 21 cena con Ana", (21, 0)),
    ("es", "recuérdame el 24 a las 21 llamar a mamá", (21, 0)),
    ("it", "il 24 alle 21 cena da Marco", (21, 0)),
    ("ca", "recorda'm el 24 a les 21 trucar la mare", (21, 0)),
    pytest.param("ro", "pe data de 24 la ora 21 să o sun pe mama", (21, 0), marks=_wrong(2553)),
])
def test_a_reminder_on_a_numbered_day(lang, text, clock):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, 24, *clock)


@_wrong(2553)
@pytest.mark.parametrize("lang,text,end", [
    ("fr", "jusqu'au 24 à 23h", (24, 23)), ("es", "antes del 24 a las 9", (24, 9)),
    ("it", "fino al 24 alle 9", (24, 9)),
])
def test_a_numbered_day_behind_a_contracted_article(lang, text, end):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, 1, 9, 0)
    assert (got.span.end.month, got.span.end.day, got.span.end.hour) == (6, *end)


@_wrong(2553)
def test_two_numbered_days_with_one_clock():
    got = extract_timespans("le 24 et le 25 à 23h", "fr", datetime(2026, 6, 1, 9))
    assert [s.span.start for s in got] == [_at(2026, 6, 24, 23, 0),
                                           _at(2026, 6, 25, 23, 0)]


def test_a_full_date_leaves_the_numbered_day():
    got = extract_timespans("el 24 a las 9 y el 3 de julio a las 10", "es",
                            datetime(2026, 6, 1, 9))
    assert [s.span.start for s in got] == [_at(2026, 6, 24, 9), _at(2026, 7, 3, 10)]


@pytest.mark.parametrize("lang,text", [
    ("es", "el 24 a las 9 y a las 21"),
    ("fr", "le 24 à 9h et à 21h"),
    *(pytest.param(*row, marks=_wrong(2553)) for row in [
    ("fr", "non, le 24 à 9h"), ("es", "no, el 24 a las 9"),
 
    ("fr", "le 24 à 9h, le 3 juillet à 10h"),
])])
def test_a_correction_and_two_clocks(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, 24, 9)


@pytest.mark.parametrize("lang,text,when", [
    ("fr", "le 24 à 9h acheter les cadeaux de noël", (6, 24, 9)),
    ("fr", "demain, rendez-vous le 2 à 20h", (6, 2, 20)),
    ("es", "mañana tengo dentista el 2 a las 9", (6, 2, 9)),
    *(pytest.param(*row, marks=_wrong(2553)) for row in [
    ("it", "il mese che viene il 24 alle 9", (7, 24, 9)),
])])
def test_a_numbered_day_beside_another_date(lang, text, when):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, *when)


@_wrong(2560)
@pytest.mark.parametrize("lang,text", [
    ("fr", "dans trois jours, le 4 à 9h"),
    ("es", "en tres días, el 4 a las 9"),
    ("ca", "d'aquí a tres dies, el 4 a les 9"),
    ("ro", "peste trei zile, pe data de 4 la ora 9"),
])
def test_a_count_of_days_is_no_length(lang, text):
    got = extract_event(text, lang, datetime(2026, 6, 1, 9))
    assert got.duration is None


@pytest.mark.parametrize("lang,text", [
    ("es", "trabajo mañana, el 24 a las 9 médico"),
    ("fr", "je pars demain, le 24 à 20h je rentre"),
])
def test_a_numbered_day_behind_a_named_day(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert (6, 24) in [(s.span.start.month, s.span.start.day) for s in got]


@_wrong(2562)
def test_a_thermostat_is_no_day():
    got = extract_timespan("mets le chauffage sur le 19 à 22h", "fr",
                           datetime(2026, 6, 1, 9))
    assert got is None or got.span.start.day == 1


@_wrong(2001)
@pytest.mark.parametrize("lang,text", [
    ("es", "todos los días hasta el 24 a las 9"),
    ("ca", "cada dia fins el 24 a les 9"),
])
def test_a_rule_until_a_numbered_day_keeps_its_hour(lang, text):
    rule = extract_recurrence(text, lang, datetime(2026, 6, 1, 9)).recurrence
    assert "BYHOUR=9" in rule.to_string()
