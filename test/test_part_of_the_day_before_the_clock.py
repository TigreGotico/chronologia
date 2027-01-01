"""The part of the day before the clock of a rule places its hour, as it does for one
date: "every monday evening at 8" is 20:00, because "next monday evening at 8" is
(ruling 40 in ``docs/rulings.md``).
"""
from datetime import datetime

import pytest
from dateutil.rrule import rrulestr

from chronologia import extract_recurrence

ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got[0].to_string().removeprefix("RRULE:"), got[1]


@pytest.mark.parametrize("text, lang", [
    ("every monday evening at 8", "en"),
    ("jeden Montag Abend um 8 Uhr", "de"),
    ("elke maandagavond om 8 uur", "nl"),
    ("chaque lundi soir à 8 heures", "fr"),
    ("todos los lunes por la noche a las 8", "es"),
    ("todas as segundas à noite às 8", "pt"),
    ("ogni lunedì sera alle 8", "it"),
    ("varje måndag kväll klockan 8", "sv"),
    ("hver mandag kveld klokken 8", "nb"),
    ("hver mandag aften kl. 8", "da"),
    ("каждый понедельник вечером в 8", "ru"),
    ("cada dilluns al vespre a les 8", "ca"),
    ("her pazartesi akşamı saat 8", "tr"),
])
def test_monday_evening_at_8(text, lang):
    assert rule(text, lang) == ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=20", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("every friday afternoon at 3", "en", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=15"),
    ("cada viernes por la tarde a las 4", "es", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=16"),
    ("every weekday evening at 8:30", "en",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=20;BYMINUTE=30"),
    ("tous les lundis soirs à 8 heures", "fr", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=20"),
    ("evening at 8 every day", "en", "FREQ=DAILY;BYHOUR=20"),
    ("every day evening at 8", "en", "FREQ=DAILY;BYHOUR=20"),
    ("jeden Tag abends um 8", "de", "FREQ=DAILY;BYHOUR=20"),
    ("le soir à 8 heures tous les jours", "fr", "FREQ=DAILY;BYHOUR=20"),
    ("every monday evening at 8 and at 10", "en", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=20,22"),
    # the reader of one date gives these hours too
    ("every monday morning at 8", "en", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=8"),
    ("every monday evening at 3", "en", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=15"),
    ("jeden Montag Abend um 20 Uhr", "de", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=20"),
    ("every monday night at 10", "en", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=22"),
    ("jeden Montag Nacht um 10 Uhr", "de", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=22"),
    ("elke maandag 's nachts om 11 uur", "nl", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=23"),
    ("chaque lundi après-midi à 3 heures", "fr", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=15"),
    ("varje måndag på kvällen klockan 8", "sv", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=20"),
    ("every other monday evening at 8", "en", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;BYHOUR=20"),
    ("the last friday of every month at night at 8", "en",
     "FREQ=MONTHLY;BYDAY=-1FR;BYHOUR=20"),
    ("every day at night at 2", "en", "FREQ=DAILY;BYHOUR=2"),
])
def test_the_hour_is_in_the_part_of_the_day(text, lang, expected):
    assert rule(text, lang) == (expected, "")


@pytest.mark.parametrize("text, lang, day, hour", [
    # "monday night at 2" is Tuesday 02:00
    ("every monday night at 2", "en", "TU", 2),
    ("every monday night at 12", "en", "TU", 0),
    ("every sunday night at 12", "en", "MO", 0),
    ("every monday at night at 2", "en", "TU", 2),
    ("every monday at night at 12", "en", "TU", 0),
    ("every monday in the evening at 12", "en", "TU", 0),
    ("jeden Montag in der Nacht um 2 Uhr", "de", "TU", 2),
    ("jeden Montag in der Nacht um 12 Uhr", "de", "TU", 0),
    ("chaque lundi dans la nuit à 2 heures", "fr", "TU", 2),
    ("cada dilluns al vespre a les 12", "ca", "TU", 0),
    ("cada dilluns a la nit a les 12", "ca", "TU", 0),
    ("varje måndag på natten klockan 2", "sv", "TU", 2),
    ("elke maandag 's avonds om 12 uur", "nl", "TU", 0),
    ("každé pondělí v noci v 2", "cs", "TU", 2),
    # the early morning is on the named day
    ("every monday morning at 2", "en", "MO", 2),
    ("toda segunda de madrugada às 2", "pt", "MO", 2),
    ("todas as segundas de madrugada às 5", "pt", "MO", 5),
    ("cada luns de madrugada ás 2", "gl", "MO", 2),
    ("cada lunes en la madrugada a las 2", "es", "MO", 2),
    ("elke maandag 's nachts om 2 uur", "nl", "MO", 2),
])
def test_the_small_hours_are_on_the_day_of_the_one_date(text, lang, day, hour):
    assert rule(text, lang) == (f"FREQ=WEEKLY;BYDAY={day};BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("every other friday night at 12", "en",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=FR;BYHOUR=12", "night")),
    ("every other monday at night at 2", "en",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;BYHOUR=2", "at night")),
    ("the last friday of every month at night at 2", "en",
     ("FREQ=MONTHLY;BYDAY=-1FR;BYHOUR=2", "at night")),
    ("every monday evening, at 8 i swim", "en",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=8", "evening i swim")),
    ("good morning, wake me at 8 every day", "en",
     ("FREQ=DAILY;BYHOUR=8", "good morning, wake me")),
    ("good evening at 8 every day", "en", ("FREQ=DAILY;BYHOUR=8", "good evening")),
    ("every tuesday evening at noon", "en",
     ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=12", "evening")),
    ("every monday morning at 7 pm", "en",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=19", "morning")),
])
def test_an_unread_part_of_the_day_stays(text, lang, expected):
    assert rule(text, lang) == expected


# 27 June 2017 is a Tuesday
@pytest.mark.parametrize("text, lang, hour", [
    ("every day until tonight at 8", "en", 20),
    ("every day until this evening at 7", "en", 19),
    ("todos los días hasta esta noche a las 8", "es", 20),
    ("ogni giorno fino a stasera alle 8", "it", 20),
])
def test_an_evening_that_ends_the_rule(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;UNTIL=20170627T{hour}0000", "")


# ruling 40: the small hours of a night are on the next day
@pytest.mark.parametrize("text, lang, day", [
    ("cada dilluns a la nit a les 2", "ca", "TU"),
    ("todos los viernes por la noche a las 2", "es", "SA"),
    ("toda sexta à noite às 2", "pt", "SA"),
    ("cada venres pola noite ás 2", "gl", "SA"),
])
def test_the_small_hours_of_a_weekly_night(text, lang, day):
    assert rule(text, lang) == (f"FREQ=WEEKLY;BYDAY={day};BYHOUR=2", "")


# Monday 1 June 2026; 5, 12, 19 and 26 June are Fridays, and 22 June is a Monday.
@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text, lang, last", [
    ("every friday night at 2 until friday", "en", (6, 6, 2)),
    ("every friday night at 12 until june 26", "en", (6, 27, 0)),
    ("every monday night at 12 until june 22", "en", (6, 23, 0)),
    ("jeden Montag Nacht um 2 Uhr bis 22. Juni", "de", (6, 23, 2)),
    ("chaque lundi dans la nuit à 2 heures jusqu'au 22 juin", "fr",
     (6, 23, 2)),
    # a night before midnight is on its day, and "before" leaves the day out
    ("every friday night at 11 until june 26", "en", (6, 26, 23)),
    ("every monday night at 2 until before june 22", "en", (6, 16, 2)),
    ("every monday night at 12 until before june 23", "en", (6, 23, 0)),
    pytest.param("every monday night at 2 from june 8 to june 22", "en",
                 (6, 23, 2),
                 marks=pytest.mark.xfail(strict=True, reason="#2332")),
])
def test_the_night_of_the_last_day_is_in_the_rule(text, lang, last, hour):
    anchor = datetime(2026, 6, 1, hour)
    got = extract_recurrence(text, lang, anchor)
    dates = list(rrulestr(got[0].to_string().removeprefix("RRULE:"),
                          dtstart=anchor.replace(minute=0)))
    assert dates[-1] == datetime(2026, *last)
