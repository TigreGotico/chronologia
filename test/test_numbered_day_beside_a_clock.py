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
    ("gl", "o 24 ás 23", 24, (23, 0)),
    ("gl", "a reunión é o 24 ás 10", 24, (10, 0)),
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
    ("ca", "el {} a les 23"), ("gl", "o {} ás 23"),
    ("ro", "pe data de {} la ora 23"),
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
    ("gl", "o 24 ás 23 e o 25 ás 8", [(24, 23), (25, 8)]),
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
    ("gl", "o 24"), ("ro", "pe data de 24"),
    # a score, a time of day and a dose
    ("fr", "le 8 à 9"), ("fr", "le 5 à 7"), ("es", "el 3 a 2"),
    ("it", "il 3 a 2"),
    # "the second one"
    ("it", "il quinto alle 9"), ("fr", "le 5e à 9h"),
    # a count behind the hour
    ("es", "le di el 5 a las 3 chicas"), ("es", "sube el 5 a las 12 plantas"),
    ("gl", "dálle o 5 ás 3 rapazas"), ("ca", "dona el 5 a les 3 noies"),
])
def test_a_number_that_is_no_day(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    # the next 9:00, 3:00 or 14:00 is today or tomorrow
    assert got is None or got.span.start.day in (1, 2)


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
    ("gl", "desde o 24 ás 9 ata o 26 ás 10", (24, 9), (26, 10)),
])
def test_a_range_of_numbered_days(lang, text, start, end):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, *start, 0)
    assert got.span.end == _at(2026, 6, *end, 1)


@pytest.mark.parametrize("lang,text,start,end", [
    ("es", "desde el 24 a las 9 hasta las 18", (24, 9), (24, 18)),
    ("es", "hasta el 24 a las 22", (1, 9), (24, 22)),
    ("gl", "ata o 24 ás 22", (1, 9), (24, 22)),
    ("ro", "până pe data de 24 la ora 22", (1, 9), (24, 22)),
])
def test_a_range_with_one_numbered_day(lang, text, start, end):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start == _at(2026, 6, *start, 0)
    assert got.span.end == _at(2026, 6, *end, 1)


@pytest.mark.parametrize("lang,text", [
    ("fr", "le 24 à 7h30 du mois prochain"),
    ("es", "el 24 a las 7:30 del mes que viene"),
    ("es", "el 24 desde las 10 hasta las 12"), ("fr", "tous les jours sauf le 24 à 9h"),
    ("fr", "pas le 24 à 9h"),
])
def test_a_clock_that_is_not_on_that_day_of_this_month(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert all(s.span.start.day != 24 for s in got)


@pytest.mark.parametrize("lang,text,day,clock", [
    ("fr", "le 5 à 23h vendredi", 5, (23, 0)),
    ("fr", "le 2 à 23h demain", 2, (23, 0)),
    ("es", "mañana el 2 a las 23", 2, (23, 0)),
    ("fr", "demain, le 2 à 23h", 2, (23, 0)),
])
def test_a_day_word_that_agrees_with_the_number(lang, text, day, clock):
    """5 June 2026 is a Friday."""
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, day, *clock)


@_wrong(2562)
@pytest.mark.parametrize("lang,text", [
    ("es", "tomo el 22 a las 21"), ("es", "pon el 5 a las 20"),
    ("fr", "je prends le 12 à 20h"), ("fr", "mets le 2 à 20h"),
])
def test_a_bus_line_or_a_channel_is_no_day(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got is None or got.span.start.day == 1


@_wrong(2553)
@pytest.mark.parametrize("lang,text,clock", [
    ("ro", "pe 24 la ora 23", (23, 0)), ("fr", "le lundi 22 à 23h", (23, 0)),
    ("fr", "lundi, le 22 à 23h", (23, 0)),
    ("it", "alle 23 il 24", (23, 0)), ("ca", "a les 23 el 24", (23, 0)),
    ("ca", "el 24 a dos quarts de vuit", (7, 30)),
    ("es", "el 24 a eso de las 10", (10, 0)),
    ("fr", "le 24 de 10h à 12h", (10, 0)),
    ("fr", "du 24 à 8h au 26 à 10h", (8, 0)),
    ("es", "el 24 de 10 a 12", (10, 0)),
    ("es", "desde el 24 a las 9 hasta el 26", (9, 0)),
])
def test_a_numbered_day_that_is_not_read(lang, text, clock):
    day = 22 if "22" in text else 24
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _start(got) == _at(2026, 6, day, *clock)
