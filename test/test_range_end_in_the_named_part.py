"""A range that starts in a named part of the day ends at the next time that its
end clock shows: "friday evening 6:30 to 8:00" ends at 20:00 of the same day.
Behind only a "pm" the end can also be on the next morning.

An end with its own half of the day keeps it, and an end that lies before the
start on the dial is past midnight.  A clock end lasts until the next minute."""
from datetime import datetime, timedelta

import pytest

from chronologia import (
    extract_candidates, extract_event, extract_timespan, extract_timespans)

# Wednesday; the 6th is a friday
DAY = datetime(2026, 3, 4)
MINUTE = timedelta(minutes=1)

SAME_DAY = [
    ("en", "friday evening 6:30 to 8:00", (6, 18, 30), (6, 20, 0)),
    ("en", "6:30 to 8:00 friday evening", (6, 18, 30), (6, 20, 0)),
    ("en", "friday 6:30 in the evening to 8:00", (6, 18, 30), (6, 20, 0)),
    ("en", "friday evening 7:00 to half past eight", (6, 19, 0), (6, 20, 30)),
    ("en", "friday afternoon 2:30 to 3:30", (6, 14, 30), (6, 15, 30)),
    ("en", "friday night 9:30 to 11:00", (6, 21, 30), (6, 23, 0)),
    ("en", "friday morning 9:30 to 1:00", (6, 9, 30), (6, 13, 0)),
    ("en", "friday from 6:30 in the evening to 8:00", (6, 18, 30), (6, 20, 0)),
    ("en", "friday from 9 am to 5:30", (6, 9, 0), (6, 17, 30)),
    ("de", "Freitag Abend 6:30 bis 8:00", (6, 18, 30), (6, 20, 0)),
    ("de", "Freitag Abend 7 bis 9 Uhr", (6, 19, 0), (6, 21, 0)),
    ("nl", "vrijdagavond 6:30 tot 8:00", (6, 18, 30), (6, 20, 0)),
    ("nl", "vrijdagavond 7 tot 9 uur", (6, 19, 0), (6, 21, 0)),
    ("nl", "vrijdag van 8 uur 's avonds tot 9:00", (6, 20, 0), (6, 21, 0)),
    ("sv", "fredag kväll 6:30 till 8:00", (6, 18, 30), (6, 20, 0)),
    ("da", "fredag aften 6:30 til 8:00", (6, 18, 30), (6, 20, 0)),
    ("pl", "w piątek wieczorem 6:30 do 8:00", (6, 18, 30), (6, 20, 0)),
    ("es", "el viernes de 6:30 de la tarde a 8:00", (6, 18, 30), (6, 20, 0)),
    ("fr", "vendredi de 6:30 du soir à 8:00", (6, 18, 30), (6, 20, 0)),
    ("it", "venerdì dalle 6:30 di sera alle 8:00", (6, 18, 30), (6, 20, 0)),
    ("pt", "sexta das 6:30 da tarde às 8:00", (6, 18, 30), (6, 20, 0)),
    ("hi", "शुक्रवार शाम 6:30 से 8:00 तक", (6, 18, 30), (6, 20, 0)),
]
OWN_END = [
    ("en", "friday morning from 6:30 to 8 pm", (6, 6, 30), (6, 20, 0)),
    ("en", "friday morning from 6 to 8 pm", (6, 6, 0), (6, 20, 0)),
    ("en", "friday evening from 7 pm to 9 am", (6, 19, 0), (7, 9, 0)),
    ("en", "friday morning from 6:30 to 8 in the evening", (6, 6, 30), (6, 20, 0)),
    ("de", "Freitag Vormittag von 9:30 bis 8 Uhr abends", (6, 9, 30), (6, 20, 0)),
    ("nl", "vrijdagochtend van 6:30 tot 8 uur 's avonds", (6, 6, 30), (6, 20, 0)),
    ("fr", "vendredi matin de 6:30 à 8 heures du soir", (6, 6, 30), (6, 20, 0)),
    ("es", "el viernes por la mañana de 6:30 a 8 de la tarde", (6, 6, 30), (6, 20, 0)),
    ("it", "venerdì mattina dalle 6:30 alle 8 di sera", (6, 6, 30), (6, 20, 0)),
    ("pt", "sexta de manhã das 6:30 às 8 da noite", (6, 6, 30), (6, 20, 0)),
]
#: extract_timespans has the day and the clocks apart
CUT = [
    ("en", "friday evening 7 to 9 o'clock", (6, 19, 0), (6, 21, 0)),
    ("sv", "fredag morgon från 6:30 till 8 på kvällen", (6, 6, 30), (6, 20, 0)),
    ("da", "fredag morgen fra 6:30 til 8 om aftenen", (6, 6, 30), (6, 20, 0)),
    ("pl", "w piątek rano od 6:30 do 8 wieczorem", (6, 6, 30), (6, 20, 0)),
]
PAST_MIDNIGHT = [
    ("en", "friday evening from 10 to 2", (6, 22, 0), (7, 2, 0)),
    ("en", "friday evening from 10 to 7", (6, 22, 0), (7, 7, 0)),
    ("en", "friday evening 10:00 to 2:00", (6, 22, 0), (7, 2, 0)),
    ("en", "friday 11:30 pm to 12:15", (6, 23, 30), (7, 0, 15)),
    ("en", "friday from 11 pm to 12:30", (6, 23, 0), (7, 0, 30)),
    ("en", "friday evening 8:00 to 12:00", (6, 20, 0), (7, 0, 0)),
    ("en", "friday night 11:30 to 6:00", (6, 23, 30), (7, 6, 0)),
    ("en", "friday night from 11:30 to 6:00", (6, 23, 30), (7, 6, 0)),
    ("en", "from friday evening 8 to 9 in the morning", (6, 20, 0), (7, 9, 0)),
    ("en", "friday evening from 7 to 9 am", (6, 19, 0), (7, 9, 0)),
    ("en", "friday evening 18:30 to 8:00", (6, 18, 30), (7, 8, 0)),
    ("en", "friday evening 6:30 to noon", (6, 18, 30), (7, 12, 0)),
    ("en", "friday evening 7:00 to 09:00", (6, 19, 0), (7, 9, 0)),
    ("en", "friday evening 8:00 to saturday 9:00", (6, 20, 0), (7, 9, 0)),
    ("en", "from friday evening 8:00 to 9:00 on saturday", (6, 20, 0), (7, 9, 0)),
    ("de", "Freitag Abend 11:30 bis 6:00", (6, 23, 30), (7, 6, 0)),
    ("nl", "vrijdagavond 10 tot 2 uur", (6, 22, 0), (7, 2, 0)),
    ("es", "el viernes por la noche de 10 a 2", (6, 22, 0), (7, 2, 0)),
    ("fr", "vendredi soir de 10h à 2h", (6, 22, 0), (7, 2, 0)),
]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, start, end", SAME_DAY + OWN_END + CUT + PAST_MIDNIGHT)
def test_the_end_of_a_range_in_a_part_of_the_day(lang, text, start, end, hour):
    anchor = DAY.replace(hour=hour)
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE
    found = extract_timespan(text, lang, anchor)
    spans = [found.span, extract_event(text, lang, anchor).span,
             extract_candidates(text, lang, anchor)[0].span]
    assert {(s.start_datetime, s.end_datetime) for s in spans} == {expected}
    assert found.remainder == ""


def _all_spans(lang, text):
    return [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, lang, DAY.replace(hour=9))]


@pytest.mark.parametrize("lang, text, start, end", [
    row for row in SAME_DAY + OWN_END + CUT[1:] + PAST_MIDNIGHT if row[0] != "hi"])
def test_all_readings(lang, text, start, end):
    assert _all_spans(lang, text) == [
        (datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2506")
@pytest.mark.parametrize("lang, text, start, end", CUT[:1])
def test_all_readings_of_a_range_behind_its_day(lang, text, start, end):
    assert _all_spans(lang, text) == [
        (datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)]


@pytest.mark.parametrize("lang, text", [
    ("hi", "शाम 6:30 से 8:00 तक"),
    ("bn", "সন্ধ্যা 6:30 থেকে 8:00 পর্যন্ত"),
    ("mwr", "सांझ 6:30 सूं 8:00 ताई"),
])
def test_a_from_word_behind_the_start(lang, text):
    span = extract_timespan(text, lang, DAY.replace(hour=9)).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 3, 4, 18, 30), datetime(2026, 3, 4, 20, 1))


def _reads(lang, text, hour):
    found = extract_timespan(text, lang, DAY.replace(hour=hour))
    return found.span.start_datetime, found.span.end_datetime, found.remainder


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, start, end, rest", [
    ("en", "friday sleep from 9 pm to 10:00", (6, 21, 0), (7, 10, 0), "sleep"),
    ("en", "lights on friday from 6:30 pm to 7:00", (6, 18, 30), (7, 7, 0), "lights"),
    ("en", "parking friday from 6 pm to 8:00", (6, 18, 0), (7, 8, 0), "parking"),
    ("es", "el viernes de 6 pm a 8:00", (6, 18, 0), (7, 8, 0), ""),
])
def test_an_end_behind_only_pm(lang, text, start, end, rest, hour):
    assert _reads(lang, text, hour) == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE, rest)


def test_a_night_shift_behind_only_pm():
    assert _reads("en", "night shift from 7 pm to 7:30", 9) == (
        datetime(2026, 3, 4, 19), datetime(2026, 3, 5, 7, 31), "night shift")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="TigreGotico/chronologia#2513")
@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "friday 6:30 pm to 8:00", (6, 18, 30), (6, 20, 0)),
    ("en", "friday 9:30 pm to 11:00", (6, 21, 30), (6, 23, 0)),
])
def test_an_end_on_the_evening_of_pm(lang, text, start, end):
    assert _reads(lang, text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2488: a day behind the end")
@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "from 9 am to 5:30 on friday", (6, 9, 0), (6, 17, 30)),
    ("en", "from 6:30 in the evening to 8:00 on friday", (6, 18, 30), (6, 20, 0)),
])
def test_an_end_before_the_day_of_the_range(lang, text, start, end):
    assert _reads(lang, text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text, start, end, rest", [
    ("friday evening from 7 to 9 morning run saturday",
     (6, 19, 0), (6, 21, 0), "morning run saturday"),
    ("friday morning from 9 to 10 evening cinema",
     (6, 9, 0), (6, 10, 0), "evening cinema"),
    ("friday morning from 6:30 to 8 pm with anna",
     (6, 6, 30), (6, 20, 0), "with anna"),
    ("friday morning from 6:30 to 8 in the evening with anna",
     (6, 6, 30), (6, 20, 0), "with anna"),
    ("friday morning from 6:30 to 8 evening, with anna",
     (6, 6, 30), (6, 20, 0), "with anna"),
])
def test_a_part_of_the_day_behind_the_end(text, start, end, rest, hour):
    assert _reads("en", text, hour) == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE, rest)


def test_all_readings_of_a_part_of_the_day_behind_the_end():
    assert _all_spans("en", "friday morning from 9 to 10 evening cinema")[0] == (
        datetime(2026, 3, 6, 9), datetime(2026, 3, 6, 10, 1))
    assert _all_spans("en", "friday evening from 7 to 9 morning run saturday")[0] == (
        datetime(2026, 3, 6, 19), datetime(2026, 3, 6, 21, 1))


@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "le soir du 22 à 20h", (4, 20, 0), (4, 20, 0)),
    ("fr", "l'après-midi du 18 à 14h", (4, 14, 0), (4, 14, 0)),
    ("es", "la noche del 22 a las 21", (4, 21, 0), (4, 21, 0)),
    ("es", "la mañana del 9 a las 9", (4, 9, 0), (4, 9, 0)),
    ("pt", "a noite do 9 às 9", (4, 21, 0), (4, 21, 0)),
    ("pt", "a manhã do 9 às 9", (4, 9, 0), (4, 9, 0)),
    ("ca", "el vespre del 22 a les 20", (4, 20, 0), (4, 20, 0)),
    ("gl", "a mañá do 9 ás 9", (4, 9, 0), (4, 9, 0)),
    ("ast", "la mañana del 9 a les 9", (4, 9, 0), (4, 9, 0)),
    ("ro", "seara din 22 la ora 20", (4, 20, 0), (4, 20, 0)),
    ("de", "am abend vom 22 bis 20 uhr", (4, 18, 0), (4, 20, 0)),
    # the clocks behind the two days
    ("pt", "na noite de 24 para 25 desde as 22h até às 23h", (4, 22, 0), (4, 23, 0)),
])
def test_a_day_of_the_month_is_no_start_clock(lang, text, start, end):
    assert _reads(lang, text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.parametrize("lang, text", [
    ("fr", "la nuit du 24 à 23h"),
    ("fr", "la nuit du 24 à 23h30"),
    pytest.param("fr", "la nuit du 3 à 22h",
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True,
                                         reason="https://github.com/TigreGotico/chronologia/issues/2552")),
])
def test_a_night_of_a_day_of_the_month_has_no_reading(lang, text):
    assert extract_timespan(text, lang, DAY.replace(hour=9)) is None


@pytest.mark.parametrize("text, start, end", [
    ("na noite de 24 para 25 às 23h", (4, 23, 0), (4, 23, 1)),
    ("na noite de 9 para 10 às 22h", (4, 22, 0), (4, 22, 1)),
    ("na noite de nove para dez às 23h", (4, 23, 0), (4, 23, 1)),
    # with articles the reading is the whole evening
    pytest.param("na noite do 9 para o 10 às 22h", (4, 19, 0), (5, 0, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2541")),
])
def test_two_days_are_no_minutes_to_an_hour(text, start, end):
    assert _reads("pt", text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end))


@pytest.mark.parametrize("text, start, end", [
    ("subiu de 10 para 11 em 2005", datetime(2005, 1, 1), datetime(2006, 1, 1)),
    ("o preço passou de 10 para 11 euros na sexta",
     datetime(2026, 3, 6), datetime(2026, 3, 7)),
    ("a reunião mudou de 10 para 11 amanhã",
     datetime(2026, 3, 5), datetime(2026, 3, 6)),
])
def test_two_bare_numbers_are_no_minutes_to_an_hour(text, start, end):
    assert _reads("pt", text, 9)[:2] == (start, end)


@pytest.mark.parametrize("text, start, end", [
    ("na noite de sábado das dez para as onze às onze", (7, 22, 50), (7, 23, 0)),
    ("sexta à noite das dez para as onze às seis da manhã", (6, 22, 50), (7, 6, 0)),
])
def test_minutes_to_an_hour_in_a_part_of_the_day(text, start, end):
    assert _reads("pt", text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "la nuit de 0h à 23h", (4, 0, 0), (4, 23, 0)),
    ("fr", "le matin de 8 à 20h", (4, 8, 0), (4, 20, 0)),
    ("es", "la noche de 10 a 7 de la mañana", (4, 22, 0), (5, 7, 0)),
    ("pt", "de manhã das 8 às 20", (4, 8, 0), (4, 20, 0)),
    ("it", "la mattina dalle 8 alle 20", (4, 8, 0), (4, 20, 0)),
    ("de", "abends von 10 bis 7 Uhr", (4, 22, 0), (5, 7, 0)),
    ("ro", "dimineața de la 8 la 20", (4, 8, 0), (4, 20, 0)),
])
def test_a_start_clock_behind_a_part_of_the_day(lang, text, start, end):
    assert _reads(lang, text, 9)[:2] == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)
