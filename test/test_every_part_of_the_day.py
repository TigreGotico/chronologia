"""A part of every day with a clock is a daily rule: "every morning at 7" is "every day at
7 in the morning".  With no clock there is no hour to give, and no rule.
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_recurrence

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
    ("cada mañá ás 7", "gl", 7),
    ("každé ráno v 7", "cs", 7),
    ("minden reggel 7-kor", "hu", 7),
    ("κάθε πρωί στις 7", "el", 7),
])
def test_a_part_of_every_day(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, expected", [
    ("wake me up every morning at 7:30",
     ("FREQ=DAILY;BYHOUR=7;BYMINUTE=30", "wake me up")),
    ("every morning at 7 until friday",
     ("FREQ=DAILY;UNTIL=20170630T000000;BYHOUR=7", "")),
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
    # one date
    ("abends um 8", "de"),
    ("'s avonds om 8 uur", "nl"),
])
def test_no_rule(text, lang):
    assert rule(text, lang) is None


def test_the_event_starts_at_the_hour():
    start = extract_event("yoga every evening at 8", "en", ANCHOR).span.start
    assert (start.month, start.day, start.hour) == (6, 27, 20)
