"""A number from one to nine behind the hour is its minutes where the clock phrase ends
with it, and counts the word behind it elsewhere: "um 10 Uhr zwei Tabletten nehmen".
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)  # Tuesday


def clock(text, lang):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    start = got[0].start
    return (start.month, start.day, start.hour, start.minute), got[1]


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got[0].to_string().removeprefix("RRULE:"), got[1]


@pytest.mark.parametrize("text, lang, expected", [
    ("um 10 Uhr zwei Tabletten nehmen", "de", ((6, 28, 10, 0), "zwei Tabletten nehmen")),
    ("morgen um 10 Uhr zwei Tabletten nehmen", "de",
     ((6, 28, 10, 0), "zwei Tabletten nehmen")),
    ("um 8 Uhr 2 Tabletten nehmen", "de", ((6, 28, 8, 0), "2 Tabletten nehmen")),
    ("à 10 heures 2 comprimés", "fr", ((6, 28, 10, 0), "2 comprimés")),
    ("demain à dix heures deux comprimés", "fr", ((6, 28, 10, 0), "deux comprimés")),
    ("tomorrow at 8 am 2 pills", "en", ((6, 28, 8, 0), "2 pills")),
    ("at 10 two pills", "en", ((6, 27, 22, 0), "two pills")),
    ("morgaŭ je la oka 5 tablojdoj", "eo", ((6, 28, 8, 0), "5 tablojdoj")),
])
def test_a_count_is_no_minute(text, lang, expected):
    assert clock(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("jeden Tag um 10 Uhr zwei Tabletten nehmen", "de",
     ("FREQ=DAILY;BYHOUR=10", "zwei Tabletten nehmen")),
    ("tous les jours à 10 heures 2 comprimés", "fr",
     ("FREQ=DAILY;BYHOUR=10", "2 comprimés")),
    ("every day at 8 2 pills", "en", ("FREQ=DAILY;BYHOUR=8", "2 pills")),
    ("every day at eight thirty call mom", "en",
     ("FREQ=DAILY;BYHOUR=8;BYMINUTE=30", "call mom")),
    ("um 8 Uhr 5 jeden Tag", "de", ("FREQ=DAILY;BYHOUR=8;BYMINUTE=5", "")),
])
def test_the_count_of_a_rule_stays(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    # Duden, "Uhr": "der Zug fährt [um] elf Uhr sieben"
    ("der Zug fährt um elf Uhr sieben", "de", ((6, 28, 11, 7), "der Zug fährt")),
    ("der Zug um elf Uhr sieben nach Bonn", "de", ((6, 28, 11, 7), "der Zug nach Bonn")),
    ("um elf Uhr sieben geht's los", "de", ((6, 28, 11, 0), "sieben geht's los")),
    ("um 8 Uhr 05 aufstehen", "de", ((6, 28, 8, 5), "aufstehen")),
    ("um 10 Uhr zwei am Montag", "de", ((7, 3, 10, 2), "")),
    ("um zehn Uhr dreißig am Montag", "de", ((7, 3, 10, 30), "")),
    # Tatoeba
    ("Um acht Uhr dreißig fängt mein Dienst an.", "de",
     ((6, 28, 8, 30), "fängt mein Dienst an")),
    ("à 10 heures 15 demain", "fr", ((6, 28, 10, 15), "")),
    ("à sept heures cinq du matin", "fr", ((6, 28, 7, 5), "")),
    ("tomorrow at eight thirty call mom", "en", ((6, 28, 8, 30), "call mom")),
    ("tomorrow at eight oh five", "en", ((6, 28, 8, 5), "")),
])
def test_minutes_stay_minutes(text, lang, expected):
    assert clock(text, lang) == expected


def test_a_number_with_the_word_minutes():
    # Tatoeba
    assert clock("Il est cinq heures deux minutes.", "fr")[0] == (6, 28, 5, 2)
