"""A number from one to nine behind an hour is its minutes, except before a noun that is
known to be counted: "um 10 Uhr zwei Tabletten nehmen" is 10:00.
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
    ("um 8 Uhr 1 Tablette", "de", ((6, 28, 8, 0), "1 Tablette")),
    ("um 8 Uhr 2 oder 3 Tabletten", "de", ((6, 28, 8, 0), "2 oder 3 Tabletten")),
    ("um 8 Uhr 2 bis 3 Tabletten", "de", ((6, 28, 8, 0), "2 bis 3 Tabletten")),
    ("um 8 Uhr 5 mg Aspirin", "de", ((6, 28, 8, 0), "5 mg Aspirin")),
    ("um 10 Uhr zwei Freunde treffen", "de", ((6, 28, 10, 0), "zwei Freunde treffen")),
    ("um 8 Uhr 5 Mai", "de", ((5, 5, 8, 0), "")),
    ("à 10 heures 2 comprimés", "fr", ((6, 28, 10, 0), "2 comprimés")),
    ("demain à dix heures deux comprimés", "fr", ((6, 28, 10, 0), "deux comprimés")),
    ("à 8 heures 2 ou 3 gouttes", "fr", ((6, 28, 8, 0), "2 ou 3 gouttes")),
    ("à 8 h 1 comprimé", "fr", ((6, 28, 8, 0), "1 comprimé")),
    ("tomorrow at eight one injection", "en", ((6, 28, 8, 0), "one injection")),
    ("um 8 Uhr 5 Tropfen", "de", ((6, 28, 8, 0), "5 Tropfen")),
    ("à 8 h 2 comprimés", "fr", ((6, 28, 8, 0), "2 comprimés")),
    ("tomorrow at 8 2 pills", "en", ((6, 28, 8, 0), "2 pills")),
    ("at 10 two pills", "en", ((6, 27, 22, 0), "two pills")),
    ("morgaŭ je la oka 5 tablojdoj", "eo", ((6, 28, 8, 0), "5 tablojdoj")),
])
def test_a_count_is_no_minute(text, lang, expected):
    assert clock(text, lang) == expected


@pytest.mark.parametrize("text, lang, start", [
    ("um 10 Uhr 5 % Rabatt", "de", (6, 28, 10, 0)),
    ("um 10 Uhr 5 € zahlen", "de", (6, 28, 10, 0)),
    ("um 10 Uhr 5 Euro zahlen", "de", (6, 28, 10, 0)),
])
def test_a_percentage_or_a_price_is_no_minute(text, lang, start):
    assert clock(text, lang)[0] == start


@pytest.mark.parametrize("text, lang, expected", [
    ("jeden Tag um 10 Uhr zwei Tabletten nehmen", "de",
     ("FREQ=DAILY;BYHOUR=10", "zwei Tabletten nehmen")),
    ("tous les jours à 10 heures 2 comprimés", "fr",
     ("FREQ=DAILY;BYHOUR=10", "2 comprimés")),
    ("every day at 8 2 pills", "en", ("FREQ=DAILY;BYHOUR=8", "2 pills")),
    ("every day at eight thirty call mom", "en",
     ("FREQ=DAILY;BYHOUR=8;BYMINUTE=30", "call mom")),
    ("um 8 Uhr 5 jeden Tag", "de", ("FREQ=DAILY;BYHOUR=8;BYMINUTE=5", "")),
    ("um 8 Uhr 5 montags", "de", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=8;BYMINUTE=5", "")),
])
def test_the_count_of_a_rule_stays(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    # Duden, "Uhr": "der Zug fährt [um] elf Uhr sieben"
    ("der Zug fährt um elf Uhr sieben", "de", ((6, 28, 11, 7), "der Zug fährt")),
    ("der Zug um elf Uhr sieben nach Bonn", "de", ((6, 28, 11, 7), "der Zug nach Bonn")),
    ("um elf Uhr sieben geht's los", "de", ((6, 28, 11, 7), "geht's los")),
    ("um 8 Uhr 05 aufstehen", "de", ((6, 28, 8, 5), "aufstehen")),
    ("um 8 Uhr 30 Tabletten nehmen", "de", ((6, 28, 8, 30), "Tabletten nehmen")),
    ("um 8 Uhr 5 die Tabletten nehmen", "de", ((6, 28, 8, 5), "die Tabletten nehmen")),
    ("um 8 Tabletten nehmen", "de", ((6, 27, 20, 0), "Tabletten nehmen")),
    ("um 10 Uhr zwei am Montag", "de", ((7, 3, 10, 2), "")),
    ("um 8 Uhr 5 nächsten Montag", "de", ((7, 3, 8, 5), "")),
    ("um 8 Uhr 5 diesen Freitag", "de", ((6, 30, 8, 5), "")),
    ("um acht Uhr fünf bin ich am Bahnhof", "de", ((6, 28, 8, 5), "bin ich am Bahnhof")),
    ("weck mich um 8 Uhr 5 bitte", "de", ((6, 28, 8, 5), "weck mich bitte")),
    # Tatoeba
    ("Um acht Uhr dreißig fängt mein Dienst an.", "de",
     ((6, 28, 8, 30), "fängt mein Dienst an")),
    ("à 10 heures 15 demain", "fr", ((6, 28, 10, 15), "")),
    ("à sept heures cinq du matin", "fr", ((6, 28, 7, 5), "")),
    ("à sept heures cinq prochain lundi", "fr", ((7, 3, 7, 5), "")),
    ("à sept heures cinq il est parti", "fr", ((6, 28, 7, 5), "il est parti")),
    ("le train de sept heures cinq arrive", "fr", ((6, 28, 7, 5), "le train de arrive")),
    ("tomorrow at eight thirty call mom", "en", ((6, 28, 8, 30), "call mom")),
    ("at eight five on monday", "en", ((7, 3, 8, 5), "")),
    ("at 8 5 on july 3", "en", ((7, 3, 8, 5), "")),
    ("tomorrow at eight five drop the kids off", "en",
     ((6, 28, 8, 5), "drop the kids off")),
    ("je la sepa kvin mi vekiĝas", "eo", ((6, 27, 19, 5), "mi vekiĝas")),
])
def test_minutes_stay_minutes(text, lang, expected):
    assert clock(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("um 8 Uhr 5 Spritze geben", "de", ((6, 28, 8, 5), "Spritze geben")),
    ("um 8 Uhr 5 Einheit beginnt", "de", ((6, 28, 8, 5), "Einheit beginnt")),
    ("um 8 Uhr 5 Einheit 3", "de", ((6, 28, 8, 5), "Einheit 3")),
    ("à 8 heures 5 injection d'insuline", "fr", ((6, 28, 8, 5), "injection d'insuline")),
    ("à 8 heures 5 dose de sirop", "fr", ((6, 28, 8, 5), "dose de sirop")),
    ("à 8 heures 5 goutte", "fr", ((6, 28, 8, 5), "goutte")),
    ("à 8 heures 5 cachet", "fr", ((6, 28, 8, 5), "cachet")),
    ("à 8 heures 5 unité 3", "fr", ((6, 28, 8, 5), "unité 3")),
    ("à 8 h 5 injection", "fr", ((6, 28, 8, 5), "injection")),
    ("at eight five injection", "en", ((6, 27, 20, 5), "injection")),
    ("at eight five capsule launch", "en", ((6, 27, 20, 5), "capsule launch")),
    ("at eight five tablet charging", "en", ((6, 27, 20, 5), "tablet charging")),
    ("at eight five person", "en", ((6, 27, 20, 5), "person")),
])
def test_a_singular_is_counted_by_one_only(text, lang, expected):
    assert clock(text, lang) == expected


def test_a_number_with_the_word_minutes():
    # Tatoeba
    assert clock("Il est cinq heures deux minutes.", "fr")[0] == (6, 28, 5, 2)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2275")
@pytest.mark.parametrize("text, lang", [
    ("um 10 Uhr zwei Briefe schreiben", "de"),
    ("um 10 Uhr zwei kleine Tabletten", "de"),
])
def test_a_count_of_an_unlisted_noun(text, lang):
    assert clock(text, lang)[0] == (6, 28, 10, 0)
