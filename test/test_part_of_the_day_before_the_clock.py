"""The part of the day before the clock of a rule places its hour, as it does for one
date: "every monday evening at 8" is 20:00, because "next monday evening at 8" is
(ruling 40 in ``docs/rulings.md``).
"""
from datetime import datetime

import pytest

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
    ("every day at night at 2", "en", "FREQ=DAILY;BYHOUR=2"),
])
def test_the_hour_is_in_the_part_of_the_day(text, lang, expected):
    assert rule(text, lang) == (expected, "")


@pytest.mark.parametrize("text, expected", [
    # "monday night at 2" is Tuesday 02:00
    ("every monday night at 2", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=2"),
    ("every monday night at 12", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=0"),
    ("every sunday night at 12", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=0"),
    ("every monday morning at 2", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=2"),
])
def test_the_small_hours_of_a_night_are_the_next_day(text, expected):
    assert rule(text, "en") == (expected, "")


@pytest.mark.parametrize("text, lang, expected", [
    ("jeden Montag Nacht um 10 Uhr", "de", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=10", "Nacht")),
    ("every other friday night at 12", "en",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=FR;BYHOUR=12", "night")),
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
