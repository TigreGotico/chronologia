"""A fraction of a clock is no factor of the length beside it.

"a las cinco y cuarto, tres horas" is 5:15 and three hours, not a quarter of
three hours.  The hour and the length of each row are read off the sentence.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event

ANCHOR = datetime(2026, 6, 1)
SEPARATORS = [", ", " ", ". "]

#: lang, clock, (hour, minute), length, hours
ROWS = [
    ("kab", "ɣef lxemsa u rrbeɛ", (17, 15), "tlata n sswayeɛ", 3),
    ("kab", "ɣef lxemsa u azgen", (17, 30), "tlata n sswayeɛ", 3),
    ("kab", "ɣef lxemsa ɣir rrbeɛ", (16, 45), "tlata n sswayeɛ", 3),
    ("es", "a las cinco y cuarto", (5, 15), "tres horas", 3),
    ("es", "a las cinco y media", (5, 30), "tres horas", 3),
    ("es", "a las cinco menos cuarto", (4, 45), "tres horas", 3),
    ("ca", "a les cinc i quart", (5, 15), "tres hores", 3),
    ("gl", "ás cinco e cuarto", (5, 15), "tres horas", 3),
    ("gl", "ás cinco menos cuarto", (4, 45), "tres horas", 3),
    ("ast", "a les cinco y cuartu", (5, 15), "tres hores", 3),
    ("an", "a 5 e meya", (5, 30), "tres horas", 3),
    ("pt", "às cinco e meia", (5, 30), "três horas", 3),
    ("pt", "às cinco e um quarto", (5, 15), "três horas", 3),
    ("it", "alle cinque e un quarto", (5, 15), "tre ore", 3),
    ("it", "alle cinque e mezza", (5, 30), "tre ore", 3),
    ("it", "alle cinque meno un quarto", (4, 45), "tre ore", 3),
    ("fr", "à cinq heures et quart", (5, 15), "trois heures", 3),
    ("fr", "à cinq heures et demie", (5, 30), "trois heures", 3),
    ("fr", "à cinq heures moins le quart", (4, 45), "trois heures", 3),
    ("fr", "à cinq heures et demie", (5, 30), "une heure", 1),
    ("oc", "a cinc oras e quart", (5, 15), "tres oras", 3),
    ("ro", "la cinci și un sfert", (5, 15), "trei ore", 3),
    ("ro", "la cinci fără un sfert", (4, 45), "trei ore", 3),
    ("el", "στις 5 και μισή", (5, 30), "τρεις ώρες", 3),
    ("el", "στις 5 παρά τέταρτο", (4, 45), "τρεις ώρες", 3),
    ("bg", "в пет и четвърт", (5, 15), "три часа", 3),
    ("eu", "bostak eta laurden", (5, 15), "hiru ordu", 3),
    ("fa", "ساعت پنج و ربع", (5, 15), "سه ساعت", 3),
    ("hy", "ժամը հինգն անց կես", (5, 30), "երեք ժամ", 3),
    ("en", "at quarter past five", (5, 15), "three hours", 3),
    ("en", "at quarter past five", (5, 15), "an hour", 1),
    ("en", "at quarter to five", (4, 45), "an hour", 1),
    ("en", "at half past five", (5, 30), "an hour", 1),
    ("mk", "во пет и пол", (5, 30), "три часа", 3),
    ("mt", "fil-ħamsa u nofs", (5, 30), "tliet sigħat", 3),
    ("sq", "në pesë e gjysmë", (5, 30), "tre orë", 3),
    ("sr", "u pet i četvrt", (5, 15), "tri sata", 3),
    ("mwl", "a 5 e meia", (5, 30), "3 horas", 3),
    ("fy", "om kertier oer fiif", (5, 15), "in oere", 1),
    ("de", "um Viertel nach fünf", (5, 15), "drei Stunden", 3),
    ("nl", "om kwart voor vijf", (4, 45), "drie uur", 3),
]


@pytest.mark.parametrize("separator", SEPARATORS, ids=["comma", "space", "stop"])
@pytest.mark.parametrize("lang, clock, time, length, hours", ROWS)
def test_the_length_after_the_clock(lang, clock, time, length, hours, separator):
    text = clock + separator + length
    assert extract_duration(text, lang).duration == timedelta(hours=hours)
    event = extract_event(text, lang, ANCHOR)
    assert event.duration == timedelta(hours=hours)
    start = event.span.start_datetime
    assert (start.hour % 12, start.minute) == (time[0] % 12, time[1])


@pytest.mark.parametrize("separator", SEPARATORS, ids=["comma", "space", "stop"])
@pytest.mark.parametrize("lang, clock, time, length, hours", ROWS)
def test_the_length_before_the_clock(lang, clock, time, length, hours, separator):
    text = length + separator + clock
    assert extract_duration(text, lang).duration == timedelta(hours=hours)


@pytest.mark.parametrize("lang, text, minutes", [
    # the fraction belongs to the length
    ("kab", "ssaɛa d azgen", 90),
    ("kab", "tlata n sswayeɛ d rrbeɛ", 195),
    ("es", "tres horas y media", 210),
    ("es", "cinco y media horas", 330),
    ("es", "un cuarto de hora", 15),
    ("es", "media hora", 30),
    ("fr", "cinq heures et demie", 330),
    ("fr", "une heure et quart", 75),
    ("it", "tre ore e un quarto", 195),
    ("pt", "duas horas e meia", 150),
    ("en", "half of a hundred days", 72000),
    ("en", "five and a half hours", 330),
    ("en", "a quarter of an hour", 15),
    ("cs", "hodinu a půl", 90),
    # after a whole hour, the half has its own unit
    ("fr", "à 8 heures et une demi-heure", 30),
    ("nl", "om 8 uur en een half uur", 30),
])
def test_the_fraction_of_a_length(lang, text, minutes):
    assert extract_duration(text, lang).duration == timedelta(minutes=minutes)
