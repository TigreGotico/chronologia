# -*- coding: utf-8 -*-
"""A day word after "at 11 at night" means what it means before the clock.

Anchor: Tuesday 2017-06-27 13:04. The expected instants are worked out by hand.
Ruling 40: eleven beside a night word is 23:00, twelve is the midnight that
ends the named day. The two orders of a day word name one instant, so two
o'clock is 02:00 on the named day in both.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
URL = "https://github.com/TigreGotico/chronologia/issues/"
TOMORROW = {11: datetime(2017, 6, 28, 23), 12: datetime(2017, 6, 29),
            2: datetime(2017, 6, 28, 2)}
FRIDAY = {11: datetime(2017, 6, 30, 23), 12: datetime(2017, 7, 1),
          2: datetime(2017, 6, 30, 2)}
JULY_5 = {11: datetime(2017, 7, 5, 23), 12: datetime(2017, 7, 6),
          2: datetime(2017, 7, 5, 2)}

# lang, day word before the clock, day word after it, clock, instants
PHRASES = [
    ("en", "tomorrow", "tomorrow", "at {} at night", TOMORROW),
    ("en", "friday", "on friday", "at {} at night", FRIDAY),
    ("en", "friday", "on friday", "{} o'clock at night", FRIDAY),
    ("en", "friday", "on friday", "at {} o'clock in the night", FRIDAY),
    ("en", "july 5", "on july 5", "at {} at night", JULY_5),
    ("de", "morgen", "morgen", "um {} Uhr nachts", TOMORROW),
    ("de", "morgen", "morgen", "um {} Uhr in der Nacht", TOMORROW),
    ("de", "am Freitag", "am Freitag", "um {} Uhr in der Nacht", FRIDAY),
    ("nl", "vrijdag", "op vrijdag", "om {} uur 's nachts", FRIDAY),
    ("es", "mañana", "mañana", "a las {} de la noche", TOMORROW),
    ("es", "el viernes", "el viernes", "a las {} de la noche", FRIDAY),
    ("fr", "vendredi", "vendredi", "à {} heures la nuit", FRIDAY),
    ("it", "venerdì", "venerdì", "alle {} di notte", FRIDAY),
    ("pt", "sexta", "na sexta", "às {} da noite", FRIDAY),
    ("ca", "divendres", "divendres", "a les {} de la nit", FRIDAY),
    ("gl", "o venres", "o venres", "ás {} da noite", FRIDAY),
    ("ast", "vienres", "vienres", "a les {} de la nueche", FRIDAY),
    ("oc", "divendres", "divendres", "a las {} de la nuèch", FRIDAY),
    ("ro", "vineri", "vineri", "la ora {} noaptea", FRIDAY),
    ("sv", "på fredag", "på fredag", "klockan {} på natten", FRIDAY),
    ("da", "på fredag", "på fredag", "klokken {} om natten", FRIDAY),
    ("pl", "w piątek", "w piątek", "o {} w nocy", FRIDAY),
    ("uk", "завтра", "завтра", "о {} ночі", TOMORROW),
    ("ru", "в пятницу", "в пятницу", "в {} ночи", FRIDAY),
    ("hr", "u petak", "u petak", "u {} sati noću", FRIDAY),
    ("sr", "u petak", "u petak", "u {} sati noću", FRIDAY),
    ("sl", "v petek", "v petek", "ob {} uri ponoči", FRIDAY),
    ("et", "reedel", "reedel", "kell {} öösel", FRIDAY),
    ("fi", "perjantaina", "perjantaina", "kello {} yöllä", FRIDAY),
    ("el", "την παρασκευή", "την παρασκευή", "στις {} τη νύχτα", FRIDAY),
    ("tr", "cuma", "cuma", "saat {} gece", FRIDAY),
]


def read(lang, text, anchor=ANCHOR):
    got = extract_timespan(text, lang, anchor)
    assert got is not None, text
    return got.span.start.datetime(), got.remainder


@pytest.mark.parametrize("hour", [11, 12, 2])
@pytest.mark.parametrize("lang, before, after, clock, instants", PHRASES)
def test_both_orders(lang, before, after, clock, instants, hour):
    said = clock.format(hour)
    assert read(lang, f"{before} {said}") == (instants[hour], "")
    assert read(lang, f"{said} {after}") == (instants[hour], "")


@pytest.mark.parametrize("lang, text, start", [
    ("en", "at 9 in the evening on friday", datetime(2017, 6, 30, 21)),
    ("de", "um 9 Uhr am Abend am Freitag", datetime(2017, 6, 30, 21)),
    ("nl", "om 12 uur in de avond op vrijdag", datetime(2017, 7, 1)),
    # a night named after the day keeps the night that follows it (ruling 40)
    ("en", "at 2 tomorrow night", datetime(2017, 6, 29, 2)),
    ("en", "friday night at 2", datetime(2017, 7, 1, 2)),
])
def test_other_orders(lang, text, start):
    assert read(lang, text) == (start, "")


@pytest.mark.parametrize("hour, start", [
    ("six", 18), ("seven", 19), ("eight", 20), ("nine", 21), ("ten", 22),
    ("eleven", 23), ("twelve", 24), ("one", 25), ("five", 29)])
def test_oclock_at_night(hour, start):
    want = datetime(2017, 6, 27) + timedelta(hours=start)
    assert read("en", f"{hour} o'clock at night") == (want, "")
    assert read("en", f"at {hour} o'clock at night") == (want, "")


def test_a_range_from_the_evening():
    text = "from 8 o'clock at night to 12 o'clock at night"
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start.datetime(), got.remainder) == (
        datetime(2017, 6, 27, 20), "")
    assert got.span.end.date() == datetime(2017, 6, 28).date()


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2080")
def test_the_night_before_a_day():
    # "in der Nacht auf Samstag" starts on Friday: the night word stays unread
    # and is no Saturday evening
    start, rest = read("de", "um 11 Uhr in der Nacht auf Samstag")
    assert start != datetime(2017, 7, 1, 23)
    assert "Nacht" in rest


@pytest.mark.parametrize("lang, text", [
    ("nl", "vannacht om 11 uur"), ("nl", "om 11 uur vannacht"),
    ("de", "heute Nacht um 11 Uhr"), ("fr", "cette nuit à 11 heures")])
def test_the_night_word_before_the_clock(lang, text):
    assert read(lang, text)[0] == datetime(2017, 6, 27, 23)


A0020 = datetime(2017, 6, 27, 0, 20)
MIDNIGHT = datetime(2017, 6, 28)
ELEVEN = datetime(2017, 6, 27, 23)
#: a length beside a night is read as a clock
LENGTH = pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2108")


@pytest.mark.parametrize("lang, text, start", [
    # the band starts at 00:00, and eleven is still the evening hour
    ("de", "um 11 Uhr in der Nacht", ELEVEN),
    ("de", "halb elf in der Nacht", datetime(2017, 6, 27, 22, 30)),
    ("de", "um 6 Uhr in der Nacht", datetime(2017, 6, 27, 6)),
    ("nl", "om 11 uur in de nacht", ELEVEN),
    ("nb", "klokka 11 om natten", ELEVEN),
    ("nn", "klokka 11 om natta", ELEVEN),
    ("mk", "во 11 часот ноќе", ELEVEN),
])
def test_a_night_phrase_sets_the_half(lang, text, start):
    assert read(lang, text, A0020) == (start, "")


@pytest.mark.parametrize("lang, text, rest", [
    # counts, not clock times
    ("en", "take two at night", "take two"),
    ("en", "take 12 at night", "take 12"),
    pytest.param("nl", "ik slaap 8 uur in de nacht", "ik slaap in de nacht", marks=LENGTH),
    pytest.param("nl", "ik slaap 9 uur in de nacht", "ik slaap in de nacht", marks=LENGTH),
])
def test_a_count_beside_a_night_word_stays_unread(lang, text, rest):
    assert read(lang, text)[1] == rest


@pytest.mark.parametrize("lang, text, start", [
    # the night word is a greeting, a count of nights or a frame, and sets no
    # half of the day for the clock
    ("fr", "bonne nuit, réveille-moi à 9 heures", datetime(2017, 6, 28, 9)),
    ("de", "gute Nacht, weck mich um 9 Uhr", datetime(2017, 6, 28, 9)),
    ("de", "gute Nacht um 9 Uhr ist Besprechung", datetime(2017, 6, 28, 9)),
    ("de", "um 9 Uhr nach der Nacht", datetime(2017, 6, 28, 9)),

    # a small hour does not go to the afternoon with a day word behind it
    ("ro", "la 5 noaptea mâine", datetime(2017, 6, 28, 5)),
    ("et", "kell 5 öösel homme", datetime(2017, 6, 28, 5)),
    ("hr", "u 4 noću sutra", datetime(2017, 6, 28, 4)),
    ("es", "a las 2 horas por la noche mañana", datetime(2017, 6, 28, 2)),
    ("ko", "3시 밤", datetime(2017, 6, 28, 3)),
    ("ru", "в 2 ночью завтра", datetime(2017, 6, 28, 2)),
    ("uk", "о 2 вночі завтра", datetime(2017, 6, 28, 2)),
    # the night word and the day word of the next clause
    ("cs", "přijď ve 2, v noci nespím", datetime(2017, 6, 27, 14)),
    ("cs", "v 11 v noci, zítra jedeme", datetime(2017, 6, 27, 23)),
    ("cs", "v 11 v noci. Zítra jedeme", datetime(2017, 6, 27, 23)),
    # 9 to 11 in the night are the hours of the evening
    ("de", "von 9 bis 11 Uhr in der Nacht", datetime(2017, 6, 27, 21)),
    # offsets
    ("cs", "za 2 hodiny v noci", datetime(2017, 6, 27, 15, 4)),
    ("bg", "след 2 часа през нощта", datetime(2017, 6, 27, 15, 4)),
])
def test_a_night_word_that_belongs_to_no_clock(lang, text, start):
    assert read(lang, text)[0] == start


# the clock is a bare one, and its first reading is the one of the morning
@pytest.mark.parametrize("lang, text, hour", [
    ("it", "buona notte alle 9 ho una riunione", 9),
    ("fr", "travail de nuit, à 10 heures je dors", 10),
    ("es", "hotel una noche, a las 9 desayuno", 9),
    ("nl", "goede nacht, wek me om 9 uur", 9),
    ("pt", "boa noite, às 9 reunião", 9),
    ("de", "eine Nacht, um 9 Uhr Frühstück", 9),
    ("ru", "спокойной ночи, в 9 завтрак", 9),
    # "last night" is a time of its own; only the breakfast tells the morning
    pytest.param("de", "letzte Nacht, um 9 Uhr Frühstück", 9, marks=pytest.mark.xfail(
        raises=AssertionError, strict=True, reason=URL + "2373")),
    *(pytest.param(*row, marks=pytest.mark.xfail(
        raises=AssertionError, strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2670"))
      for row in (
        ("en", "7 o'clock the night nurse leaves", 7),
        ("en", "eight o'clock night shift", 8),
        ("en", "eight o'clock at the night market", 8))),
])
def test_a_night_word_of_a_thing_or_a_greeting(lang, text, hour):
    assert read(lang, text, datetime(2017, 6, 27, 6))[0] == datetime(2017, 6, 27, hour)


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "last night, at 9 the power failed", 21),
    ("de", "letzte Nacht, um 11 Uhr, war es laut", 23),
])
def test_the_last_night_has_the_clock_behind_it(lang, text, hour):
    assert read(lang, text, datetime(2017, 6, 27, 6))[0] == datetime(2017, 6, 26, hour)


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2080")
def test_the_night_that_ends_in_the_named_day():
    assert read("de", "um 11 Uhr in der Nacht auf Samstag") == (
        datetime(2017, 6, 30, 23), "")
