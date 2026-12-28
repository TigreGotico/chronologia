"""A part of every day with a clock is a daily rule: "every morning at 7" is "every day at
7 in the morning".  With no clock there is no hour to give, and no rule.
"""
from datetime import datetime

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got if got is None else (
        got[0].to_string().removeprefix("RRULE:"), got[1])


@pytest.mark.parametrize("text, lang, hour", [
    ("every morning at seven", "en", 7),
    ("at seven every morning", "en", 7),
    ("every evening at 8", "en", 20),
    ("at 8 every evening", "en", 20),
    ("every night at 10", "en", 22),
    ("every night at 2", "en", 2),
    ("every night at 12", "en", 0),
    ("jeden Morgen um 7 Uhr", "de", 7),
    ("um 7 Uhr jeden Morgen", "de", 7),
    ("jeden Abend um 8 Uhr", "de", 20),
    ("elke ochtend om zeven uur", "nl", 7),
    ("elke avond om 8 uur", "nl", 20),
    ("tous les matins à 7 heures", "fr", 7),
    ("tous les soirs à 8 heures", "fr", 20),
    ("chaque matin à sept heures", "fr", 7),
    ("todas las mañanas a las siete", "es", 7),
    ("todas las noches a las 10", "es", 22),
    ("cada mañana a las 7", "es", 7),
    ("todas as manhãs às 8", "pt", 8),
    ("todas as noites às 10", "pt", 22),
    ("ogni mattina alle 7", "it", 7),
    ("ogni sera alle 8", "it", 20),
    ("каждое утро в 7", "ru", 7),
    ("varje morgon klockan sju", "sv", 7),
    ("hver morgen klokken syv", "nb", 7),
    ("hver morgen klokken syv", "da", 7),
    ("cada matí a les 7", "ca", 7),
    ("cada nit a les 10", "ca", 22),
    ("cada mañá ás 7", "gl", 7),
    ("každé ráno v 7", "cs", 7),
    ("minden reggel 7-kor", "hu", 7),
    ("minden reggel hétkor", "hu", 7),
    ("minden reggel hét órakor", "hu", 7),
    ("her sabah saat yedi", "tr", 7),
    ("her sabah yedide", "tr", 7),
    ("her akşam 8", "tr", 20),
    ("every morning seven o'clock", "en", 7),
    ("jeden Morgen sieben Uhr", "de", 7),
    ("elke avond om 8 uur", "nl", 20),
    ("tous les soirs à 8h", "fr", 20),
    # nobody sleeps 20 hours each evening
    ("tous les soirs 20h", "fr", 20),
    ("her akşam 8", "tr", 20),
    ("her sabah 7", "tr", 7),
    ("todas las noches 22h", "es", 22),
    ("elke avond 20 uur", "nl", 20),
    # "kl." has a full stop
    ("hver aften kl. 22", "da", 22),
    ("varje kväll kl. 8", "sv", 20),
    ("hver kveld kl. 8", "nb", 20),
    ("κάθε πρωί στις 7", "el", 7),
])
def test_a_part_of_every_day(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang", [
    ("every night at {}", "en"),
    ("ogni notte alle {}", "it"),
    ("elke nacht om {} uur", "nl"),
    ("varje natt klockan {}", "sv"),
    ("hver nat klokken {}", "da"),
    ("hver natt klokken {}", "nb"),
])
@pytest.mark.parametrize("said, hour", [(9, 21), (10, 22), (11, 23), (3, 3)])
def test_nine_to_eleven_of_the_night_is_the_evening(text, lang, said, hour):
    assert rule(text.format(said), lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, hour", [
    ("every morning at 7 am", "en", 7),
    ("every morning at 7am", "en", 7),
    ("every evening at 8 pm", "en", 20),
    ("tous les matins à 7 heures du matin", "fr", 7),
    ("cada mañana a las 7 de la mañana", "es", 7),
])
@pytest.mark.xfail(strict=True, reason="#2333: a clock with its own half of the day "
                                       "behind the part of the day gives no rule")
def test_a_clock_with_its_own_half_of_the_day(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, expected", [
    ("wake me up every morning at 7:30",
     ("FREQ=DAILY;BYHOUR=7;BYMINUTE=30", "wake me up")),
    ("every morning at 7 until friday",
     ("FREQ=DAILY;UNTIL=20170630T070000;BYHOUR=7", "")),
    ("every morning at 7 until the end of june",
     ("FREQ=DAILY;UNTIL=20170630T070000;BYHOUR=7", "")),
    ("every morning on weekdays at 7",
     ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7", "every morning")),
    ("mornings at 8", ("FREQ=DAILY;BYHOUR=8", "")),
    ("evenings at 8", ("FREQ=DAILY;BYHOUR=20", "")),
    ("weekday mornings at 8", ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=8", "")),
    # the small hours of a night are the next day
    ("monday nights at 2", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
    ("at 2 monday nights", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
    ("weekday nights at 12", ("FREQ=WEEKLY;BYDAY=TU,WE,TH,FR,SA;BYHOUR=0", "")),
    ("monday evenings at 8", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=20", "")),
])
def test_a_rule_with_more_words(text, expected):
    assert rule(text, "en") == expected


@pytest.mark.parametrize("text, lang", [
    ("every morning", "en"),
    ("jeden Morgen", "de"),
    ("tous les matins", "fr"),
    ("every morning i run", "en"),
    ("every morning until friday", "en"),
    ("cada mañana", "es"),
    ("every morning at 7 pm", "en"),
    ("every morning and evening at 8", "en"),
    ("at 8 every morning and evening", "en"),
    ("every night until tonight at 8", "en"),
    ("i swim every morning, at 8 i eat", "en"),
    ("two mornings at 8", "en"),
    # a number word with no "at" and no clock word counts the next word
    ("her akşam bir film izlerim", "tr"),
    ("her sabah iki yumurta yerim", "tr"),
    ("Her akşam, bir bülbül bizim için şarkı söyledi.", "tr"),
    ("minden este egy film", "hu"),
    ("minden reggel két tojás", "hu"),
    # an hour word that is a unit of time, with no "at", can be a length
    ("elke nacht 8 uur slapen", "nl"),
    ("elke avond een uur lezen", "nl"),
    ("elke avond 8 uur", "nl"),
    ("tous les soirs 2 heures de télé", "fr"),
    ("je dors 8 heures toutes les nuits", "fr"),
    ("každý večer 2 hodiny čtení", "cs"),
    ("каждое утро 2 часа спорта", "ru"),
    ("her sabah 2 saat spor", "tr"),
    ("todas as noites 8h de sono", "pt"),
    # a range of hours, and no minutes to the hour
    ("every morning 9 to 11", "en"),
    ("mornings 9 to 11", "en"),
    ("every morning at 9 to 11", "en"),
    ("friday nights 8 to 10", "en"),
    ("tous les soirs 8h - 10h", "fr"),
    ("tous les soirs à 8h - 10h", "fr"),
    ("tous les soirs à 19h-21h", "fr"),
    ("tous les soirs à 19h à 21h", "fr"),
    ("je marche 1h15 tous les matins", "fr"),
    ("tous les soirs 1h30 de sport", "fr"),
    ("toutes les nuits 7h30 de sommeil", "fr"),
    ("durmo 7h30 todas as noites", "pt"),
    ("duermo 7h30 todas las noches", "es"),
    ("tous les matins 7h15", "fr"),
    ("her sabah 2 yumurta yerim", "tr"),
    ("her akşam 1 film izlerim", "tr"),
    ("minden reggel 2 tojást eszem", "hu"),
    ("every evening 19:00 – 21:00", "en"),
    ("every evening 19:00 — 21:00", "en"),
    ("jeden Abend 19:00 – 21:00", "de"),
    ("19:00 – 21:00 jeden Abend", "de"),
    ("tous les soirs 19:00 – 21:00", "fr"),
    ("every evening 19:00-21:00", "en"),
    ("19:00-21:00 every evening", "en"),
    ("friday evenings 19:00-21:00", "en"),
    ("weekday mornings 9:00-11:00", "en"),
    ("todas las noches a las 9-11", "es"),
    ("todas las noches 21:00 a 23:00", "es"),
    ("todas as noites às 21h-23h", "pt"),
    ("ogni sera alle 7-9", "it"),
    # the night of a list of days has its small hours on other days
    ("todas las noches a las 2 de lunes a viernes", "es"),
    ("mornings and evenings at 8", "en"),
    ("mornings or evenings at 8", "en"),
    # the adverb opens the text or stands behind one weekday
    ("tuesday and thursday evenings at 7", "en"),
    ("monday, wednesday and friday evenings at 8", "en"),
    ("weekend mornings at 10", "en"),
    ("christmas mornings at 8", "en"),
    ("june mornings at 7", "en"),
    ("some mornings at 7", "en"),
    ("a few evenings at 8", "en"),
    ("we spent nights at 3 hotels", "en"),
    ("the hotel charges nights at 3 different rates", "en"),
    ("i work nights at 7 eleven", "en"),
    # one date
    ("abends um 8", "de"),
    ("'s avonds om 8 uur", "nl"),
])
def test_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.xfail(strict=True, reason="#2337: a night word before a clock puts the "
                                       "hours 1 to 5 in the afternoon")
def test_the_small_hours_of_a_catalan_night():
    assert rule("cada nit a les 2", "ca") == ("FREQ=DAILY;BYHOUR=2", "")


def test_the_event_starts_at_the_hour():
    start = extract_event("yoga every evening at 8", "en", ANCHOR).span.start
    assert (start.month, start.day, start.hour) == (6, 27, 20)


@pytest.mark.parametrize("text, lang, hour, minute", [
    ("every morning ten to seven", "en", 6, 50),
    ("every evening at 10 past 7", "en", 19, 10),
    ("jeden Abend um 5 vor 8", "de", 19, 55),
    ("elke avond om 10 voor 8", "nl", 19, 50),
    ("tous les soirs 20h30", "fr", 20, 30),
    ("à 7h15 tous les matins", "fr", 7, 15),
])
def test_minutes_before_or_after_the_hour(text, lang, hour, minute):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour};BYMINUTE={minute}", "")


@pytest.mark.parametrize("text, lang, days, hour", [
    ("todas las noches a las 10 de lunes a viernes", "es", "MO,TU,WE,TH,FR", 22),
    ("a las 10 todas las noches de lunes a viernes", "es", "MO,TU,WE,TH,FR", 22),
    ("todas las tardes a las 5 de lunes a jueves", "es", "MO,TU,WE,TH", 17),
    ("todas las mañanas a las 7 de lunes a viernes", "es", "MO,TU,WE,TH,FR", 7),
    ("todas as noites às 10 de segunda a sexta", "pt", "MO,TU,WE,TH,FR", 22),
    ("cada tarde ás 5 de luns a venres", "gl", "MO,TU,WE,TH,FR", 17),
    ("every evening at 8 from monday to friday", "en", "MO,TU,WE,TH,FR", 20),
])
def test_a_part_of_the_day_on_a_range_of_days(text, lang, days, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYDAY={days};BYHOUR={hour}", "")


# the adverbs join no date to a clock
@pytest.mark.parametrize("text, start, rest", [
    ("summer evenings at 8", (2026, 6, 1, 20), "summer evenings"),
    ("june evenings at 8", (2026, 6, 1, 0), "evenings at 8"),
    ("winter evenings at 7", (2026, 12, 1, 0), "evenings at 7"),
    ("friday nights in june", (2026, 6, 5, 0), "nights in june"),
])
def test_the_span_of_an_adverb(text, start, rest):
    got = extract_timespan(text, "en", datetime(2026, 6, 1, 9))
    assert (got.span.start.datetime(), got.remainder) == (datetime(*start), rest)


def test_the_mentions_of_monday_evenings():
    got = extract_timespans("monday evenings at 8", "en", datetime(2026, 6, 1, 9))
    assert datetime(2026, 6, 1, 20) in [m.span.start.datetime() for m in got]


@pytest.mark.parametrize("text, lang, start, end", [
    ("every evening 19:00 to 21:00", "en", 19, 21),
    ("every evening 19:00 until 21:00", "en", 19, 21),
    ("every evening 19:00 - 21:00", "en", 19, 21),
    ("every evening at 7-9", "en", 19, 21),
    ("mornings at 9-11", "en", 9, 11),
    ("every morning 9:00 to 11:00", "en", 9, 11),
    ("jeden Abend 19:00 bis 21:00", "de", 19, 21),
    ("elke avond 19:00 tot 21:00", "nl", 19, 21),
    ("her akşam 19:00 - 21:00", "tr", 19, 21),
    ("varje kväll kl 19-21", "sv", 19, 21),
    ("hver aften kl 19-21", "da", 19, 21),
    ("hver kveld kl 19-21", "nb", 19, 21),
])
def test_a_range_of_hours_is_one_event(text, lang, start, end):
    anchor = datetime(2026, 6, 1, 8)
    assert extract_recurrence(text, lang, anchor) is None
    # a range holds the minute of its last clock
    span = extract_event(text, lang, anchor).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2026, 6, 1, start), datetime(2026, 6, 1, end, 1))


@pytest.mark.parametrize("text, expected", [
    ("every evening at 8 for 2 hours", ("FREQ=DAILY;BYHOUR=20", "for 2 hours")),
    ("every evening at 8 for 90 minutes", ("FREQ=DAILY;BYHOUR=20", "for 90 minutes")),
    ("every evening 19:00 and 21:00", ("FREQ=DAILY;BYHOUR=19,21", "")),
    ("every evening 19:00, 21:00", ("FREQ=DAILY;BYHOUR=19,21", "")),
    ("every evening at 8 until friday",
     ("FREQ=DAILY;UNTIL=20170630T200000;BYHOUR=20", "")),
    ("every evening at 8 until july 5",
     ("FREQ=DAILY;UNTIL=20170705T200000;BYHOUR=20", "")),
    ("every evening at 8 on friday", ("FREQ=DAILY;BYHOUR=20", "on friday")),
])
def test_no_range_of_hours(text, expected):
    assert rule(text, "en") == expected


UNREAD_RANGE = pytest.mark.xfail(strict=True, reason="#2370: a range of hours that starts "
                                                     "with minutes reads only its start")


@UNREAD_RANGE
@pytest.mark.parametrize("text, lang", [
    ("9:30 to 11", "en"),
    ("at 9:30 to 11", "en"),
    ("9:30 bis 11", "de"),
    ("9:30 tot 11", "nl"),
])
def test_the_span_of_a_range_from_half_past(text, lang):
    span = extract_timespan(text, lang, datetime(2026, 6, 1, 9)).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2026, 6, 1, 9, 30), datetime(2026, 6, 1, 11, 1))


@UNREAD_RANGE
@pytest.mark.parametrize("text, lang", [
    ("every morning 9:30 to 11", "en"),
    ("minden este 7-től 9-ig edzés", "hu"),
])
def test_a_range_that_the_reader_does_not_find(text, lang):
    assert rule(text, lang) is None
