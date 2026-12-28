# -*- coding: utf-8 -*-
"""Twelve in an evening or a night is the midnight that ends the named day.

Every expected instant is worked out by hand from the anchor of its row.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.extract import extract_recurrence

# Tuesday 2017-06-27: said in the afternoon, and just after midnight
A13 = datetime(2017, 6, 27, 13, 4)
A00 = datetime(2017, 6, 27, 0, 20)


def dt(*parts):
    return datetime(2017, *parts)


def read(lang, text, anchor=A13):
    got = extract_timespan(text, lang, anchor)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


FRIDAY_NIGHT = dt(6, 30, 20), dt(7, 1, 0, 1)

RANGES = [
    # the day word after the range names the day of the start
    ("de", "von 20 Uhr bis 12 Uhr nachts am Freitag", *FRIDAY_NIGHT, ""),
    ("de", "von 8 Uhr abends bis 12 Uhr nachts am Freitag", *FRIDAY_NIGHT, ""),
    ("de", "zwischen 20 Uhr und 12 Uhr nachts am Freitag", *FRIDAY_NIGHT, ""),
    ("nl", "van 8 uur 's avonds tot 12 uur 's nachts op vrijdag",
     *FRIDAY_NIGHT, ""),
    ("es", "de las 20 a las 12 de la noche el viernes", *FRIDAY_NIGHT, ""),
    ("pl", "od 20 do 12 w nocy w piątek", *FRIDAY_NIGHT, ""),
    ("sv", "från 20 till 12 på natten fredag", *FRIDAY_NIGHT, ""),
    ("de", "von 20 Uhr bis halb eins nachts am Freitag",
     dt(6, 30, 20), dt(7, 1, 0, 31), ""),
    ("de", "von 20 Uhr bis 12 Uhr nachts am 5. Juli",
     dt(7, 5, 20), dt(7, 6, 0, 1), ""),
    ("de", "von 20 Uhr bis 12 Uhr nachts morgen",
     dt(6, 28, 20), dt(6, 29, 0, 1), ""),
    ("nl", "van 20 uur tot 12 uur 's nachts morgen",
     dt(6, 28, 20), dt(6, 29, 0, 1), ""),
    ("es", "de las 20 a las 12 de la noche mañana",
     dt(6, 28, 20), dt(6, 29, 0, 1), ""),
    ("en", "from 10 to 12 in the evening on friday",
     dt(6, 30, 22), dt(7, 1, 0, 1), ""),
    ("en", "from 10 to 12 in the evening tomorrow",
     dt(6, 28, 22), dt(6, 29, 0, 1), ""),
    # the day word before it
    ("de", "am Freitag von 20 Uhr bis 12 Uhr nachts", *FRIDAY_NIGHT, ""),
    # hour 0 starts the day that it names, so the end is the next one
    ("de", "von 20 Uhr bis 0 Uhr nachts am 5. Juli",
     dt(7, 5, 20), dt(7, 6, 0, 1), ""),
    # words of the range frame are no title, a word before it is
    ("en", "today from 2 to 4 in the afternoon",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("de", "heute von 2 bis 4 Uhr nachmittags",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("it", "oggi dalle 2 alle 4 del pomeriggio",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("fr", "de 2 à 4 heures de l'après-midi",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("da", "fra 2 til 4 om eftermiddagen",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("sv", "från 2 till 4 på eftermiddagen",
     dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("pl", "od 2 do 4 po południu", dt(6, 27, 14), dt(6, 27, 16, 1), ""),
    ("de", "Treffen von 10 bis 12 Uhr abends",
     dt(6, 27, 22), dt(6, 28, 0, 1), "Treffen"),
    ("de", "Treffen von 20 Uhr bis 12 Uhr nachts",
     dt(6, 27, 20), dt(6, 28, 0, 1), "Treffen"),
    # an end that names a day beside a left hour with its own clock word
    ("de", "von 10 Uhr bis 12 Uhr nachts am Freitag",
     dt(6, 30, 10), dt(7, 1, 0, 1), ""),
    ("pt", "das 10 às 12 da noite sexta", dt(6, 30, 22), dt(7, 1, 0, 1), ""),
    # ten is in no small hours, so it keeps its written hour; twelve is midnight
    ("es", "de 10 a 12 de la madrugada", dt(6, 28, 10), dt(6, 29, 0, 1), ""),
    # the start names its own day
    ("de", "von heute 20 Uhr bis 12 Uhr nachts morgen",
     dt(6, 27, 20), dt(6, 29, 0, 1), ""),
]


@pytest.mark.parametrize("lang, text, start, end, rest", RANGES)
def test_range(lang, text, start, end, rest):
    assert read(lang, text) == (start, end, rest)


A2330 = datetime(2017, 6, 27, 23, 30)
TEN_TO_TWO = dt(6, 27, 22), dt(6, 28, 2, 1)

HALF_NINE_TO_ONE = (dt(6, 27, 21, 30), dt(6, 28, 1, 1))
HALF_TEN_TO_TWO = (dt(6, 27, 22, 30), dt(6, 28, 2, 1))

OVER_MIDNIGHT = [
    # the part of the day puts the start in the evening; an end of 1 to 3 is
    # after midnight, not 13:00 to 15:00
    ("en", "from 10 to 2 at night", A13, *TEN_TO_TWO, ""),
    ("en", "from ten to two at night", A13, *TEN_TO_TWO, ""),
    ("en", "between 10 and 2 at night", A13, *TEN_TO_TWO, ""),
    ("en", "party from 10 to 2 at night", A13, *TEN_TO_TWO, "party"),
    ("en", "from 11 to 1 at night", A13, dt(6, 27, 23), dt(6, 28, 1, 1), ""),
    ("en", "from 10 to 1 at night", A13, dt(6, 27, 22), dt(6, 28, 1, 1), ""),
    ("en", "from 9 to 3 at night", A13, dt(6, 27, 21), dt(6, 28, 3, 1), ""),
    ("en", "from 10 to 2 at night tomorrow", A13,
     dt(6, 28, 22), dt(6, 29, 2, 1), ""),
    ("en", "tonight from 10 to 2", A13, *TEN_TO_TWO, ""),
    ("en", "at night from 10 to 2", A13, *TEN_TO_TWO, ""),
    ("es", "esta noche de 10 a 2", A13, *TEN_TO_TWO, ""),
    ("es", "fiesta de 10 a 2 de la noche", A13, *TEN_TO_TWO, "fiesta"),
    ("es", "de 10 a 2 de la noche", A2330, *TEN_TO_TWO, ""),
    pytest.param("it", "dalle 10 alle 2 di sera", A13, *TEN_TO_TWO, "",
                 marks=pytest.mark.xfail(
                     raises=AssertionError, strict=True,
                     reason="https://github.com/TigreGotico/chronologia/"
                            "issues/2296")),
    ("en", "from 12 to 2 at night", A13, dt(6, 28), dt(6, 28, 2, 1), ""),
    # a start with minutes is a 12-hour clock too
    ("en", "from 9:30 to 1 at night", A13, *HALF_NINE_TO_ONE, ""),
    ("en", "from half past nine to one at night", A13, *HALF_NINE_TO_ONE, ""),
    ("en", "party from 9:30 to 1 at night", A13, *HALF_NINE_TO_ONE, "party"),
    ("en", "from 10:30 to 2 at night", A13, *HALF_TEN_TO_TWO, ""),
    ("en", "tonight from 9:30 to 1", A13, *HALF_NINE_TO_ONE, ""),
    ("en", "tonight from 10:30 to 2", A13, *HALF_TEN_TO_TWO, ""),
    ("en", "from 9:30 to 1 tonight", A13, *HALF_NINE_TO_ONE, ""),
    ("en", "from 10:30 to 2 tonight", A13, *HALF_TEN_TO_TWO, ""),
    ("es", "de 9:30 a 1 de la noche", A13, *HALF_NINE_TO_ONE, ""),
    ("es", "de 10:30 a 2 de la noche", A13, *HALF_TEN_TO_TWO, ""),
    ("es", "esta noche de 9:30 a 1", A13, *HALF_NINE_TO_ONE, ""),
    ("es", "esta noche de 10:30 a 2", A13, *HALF_TEN_TO_TWO, ""),
    ("it", "stasera dalle 9:30 alle 1", A13, *HALF_NINE_TO_ONE, ""),
    ("it", "stasera dalle 10:30 alle 2", A13, *HALF_TEN_TO_TWO, ""),
    # an hour written past 12 stays as written
    ("en", "tonight from 10 to 14:00", A13,
     dt(6, 27, 10), dt(6, 27, 14, 1), "tonight"),
    # five is in the afternoon already
    ("es", "de 8 a 5 de la tarde", A13, dt(6, 27, 8), dt(6, 27, 17, 1), ""),
]


@pytest.mark.parametrize("lang, text, anchor, start, end, rest", OVER_MIDNIGHT)
def test_range_over_midnight(lang, text, anchor, start, end, rest):
    assert read(lang, text, anchor) == (start, end, rest)


@pytest.mark.parametrize("lang, text, start", [
    ("et", "täna õhtul kell 19 CET", "2017-06-27T19:00+01:00"),
    ("hu", "Ma este 21:00-kor UTC szerint", "2017-06-27T21:00+00:00"),
    ("en", "tonight at 2 CET", "2017-06-28T02:00+01:00"),
    ("en", "tonight at 12:30 UTC", "2017-06-28T00:30+00:00"),
])
def test_clock_with_a_time_zone(lang, text, start):
    got = extract_timespan(text, lang, A13).span.start
    assert (got.replace(tzinfo=None).datetime(), got.utcoffset()) == (
        datetime.fromisoformat(start).replace(tzinfo=None),
        datetime.fromisoformat(start).utcoffset())


def test_range_with_a_title_and_a_day_after_it():
    assert read("de", "Party von 20 Uhr bis 12 Uhr nachts am Freitag")[:2] \
        == FRIDAY_NIGHT


CLOCKS = [
    # the night before the anchor
    ("en", "last night at 12", A00, dt(6, 27)),
    ("en", "last night at 12", A13, dt(6, 27)),
    ("de", "gestern Abend um 12", A00, dt(6, 27)),
    # 00:30 of the night that runs at the anchor
    ("de", "um halb eins nachts", A00, dt(6, 27, 0, 30)),
    ("en", "at 12:30 at night", A00, dt(6, 27, 0, 30)),
    ("es", "a las doce y media de la noche", A00, dt(6, 27, 0, 30)),
    ("nl", "om half een 's nachts", A00, dt(6, 27, 0, 30)),
    # 00:30 is past at the anchor
    ("de", "um halb eins nachts", A13, dt(6, 28, 0, 30)),
    ("en", "at 12:30 at night", A13, dt(6, 28, 0, 30)),
    ("en", "at 12 at night", A00, dt(6, 28)),
    # a small-hours word names the hours that start the named day
    ("es", "el viernes a las doce de la madrugada", A13, dt(6, 30)),
    ("es", "el viernes a las doce y media de la madrugada", A13, dt(6, 30, 0, 30)),
    ("es", "mañana a las doce de la madrugada", A13, dt(6, 28)),
    ("pt", "sexta às doze e meia da madrugada", A13, dt(6, 30, 0, 30)),
    ("ca", "divendres a les dotze de la matinada", A13, dt(6, 30)),
    ("gl", "mañá ás doce da madrugada", A13, dt(6, 28)),
    # the same word before the clock
    ("es", "esta madrugada a las 12:30", A00, dt(6, 27, 0, 30)),
    ("es", "esta madrugada a las 12:30", A13, dt(6, 28, 0, 30)),
    ("es", "esta madrugada a las doce", A00, dt(6, 28)),
    ("es", "el viernes de madrugada a las doce", A13, dt(6, 30)),
    ("es", "el viernes de madrugada a las 12:30", A13, dt(6, 30, 0, 30)),
    ("es", "mañana de madrugada a las doce y media", A13, dt(6, 28, 0, 30)),
    ("pt", "sexta de madrugada às doze", A13, dt(6, 30)),
    ("pt", "sexta de madrugada às 12:30", A13, dt(6, 30, 0, 30)),
    ("gl", "venres de madrugada ás doce", A13, dt(6, 30)),
    ("ca", "divendres de matinada a les dotze", A13, dt(6, 30)),
    ("es", "el viernes de madrugada a las 3", A13, dt(6, 30, 3)),
    ("fil", "bukas alas 12 ng umaga", A13, dt(6, 28)),
    ("fil", "bukas ng umaga alas 12", A13, dt(6, 28)),
    ("id", "jumat jam 12 pagi", A13, dt(6, 30)),
    ("id", "jumat pagi jam 12", A13, dt(6, 30)),
    ("id", "besok pagi jam 3", A13, dt(6, 28, 3)),
    ("ms", "esok pukul 12:30 pagi", A13, dt(6, 28, 0, 30)),
    ("ms", "jumaat pagi pukul 12", A13, dt(6, 30)),
    # an evening or night word before the clock
    ("es", "el viernes por la noche a las doce", A13, dt(7, 1)),
    # just after midnight, the word names the night of the anchor's own day
    # (ruling 10), in both orders
    ("en", "tonight at 12:30", A00, dt(6, 28, 0, 30)),
    ("en", "at 12:30 tonight", A00, dt(6, 28, 0, 30)),
    ("en", "tonight at 0:30", A00, dt(6, 28, 0, 30)),
    ("en", "at 0:30 tonight", A00, dt(6, 28, 0, 30)),
    ("de", "heute Nacht um 12:30", A00, dt(6, 28, 0, 30)),
    ("de", "um 12:30 Uhr heute Nacht", A00, dt(6, 28, 0, 30)),
    ("fr", "cette nuit à 12:30", A00, dt(6, 28, 0, 30)),
    ("it", "oggi di notte alle 12:30", A00, dt(6, 28, 0, 30)),
    ("sv", "idag på natten klockan 12:30", A00, dt(6, 28, 0, 30)),
    ("de", "heute Abend um 12:30", A00, dt(6, 28, 0, 30)),
    ("en", "this evening at 12", A13, dt(6, 28)),
    # ruling 40: twelve beside this word is noon, on both sides of the clock
    ("ar", "الجمعة الساعة 12 مساء", A13, dt(6, 30, 12)),
    ("ar", "الجمعة مساء الساعة 12", A13, dt(6, 30, 12)),
    ("ar", "الساعة الثانية عشرة إلا ربعا مساء", A13, dt(6, 27, 23, 45)),
    # a quarter to twelve is before the midnight, not before noon
    ("es", "las doce menos cuarto de la madrugada", A13, dt(6, 27, 23, 45)),
    ("es", "el viernes a las doce menos cuarto de la madrugada", A13,
     dt(6, 30, 23, 45)),
    ("pt", "um quarto para as doze da madrugada", A13, dt(6, 27, 23, 45)),
    ("gl", "ás doce menos cuarto da madrugada", A13, dt(6, 27, 23, 45)),
    ("ca", "tres quarts de dotze de la matinada", A13, dt(6, 27, 23, 45)),
    ("es", "el viernes a las doce de la noche", A13, dt(7, 1)),
    ("ca", "divendres a les dotze de la nit", A13, dt(7, 1)),
    ("nl", "vannacht om 12", A13, dt(6, 28)),
]


@pytest.mark.parametrize("lang, text, anchor, start", CLOCKS)
def test_clock(lang, text, anchor, start):
    assert read(lang, text, anchor)[::2] == (start, "")


URL = "https://github.com/TigreGotico/chronologia/issues/"


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "1951")
@pytest.mark.parametrize("lang, text", [
    ("de", "jeden Freitag um 12 Uhr abends"),
    ("nl", "elke vrijdag om 12 uur 's avonds"),
    ("ru", "каждую пятницу в 12 вечера"),
])
def test_a_weekly_rule_at_the_end_of_friday(lang, text):
    got = extract_recurrence(text, lang, A13)
    assert str(got.recurrence) == "FREQ=WEEKLY;BYDAY=SA;BYHOUR=0"


def test_da_both_hours_are_in_the_evening():
    assert read("da", "fra klokken 10 til 12 om aftenen") == (
        dt(6, 27, 22), dt(6, 28, 0, 1), "")


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "1954")
def test_de_the_range_word_after_a_title_is_read():
    assert read("de", "Party von 20 Uhr bis 12 Uhr nachts am Freitag") == (
        *FRIDAY_NIGHT, "Party")


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2019")
@pytest.mark.parametrize("lang, text, start", [
    ("es", "a las 12:30 esta madrugada", dt(6, 27, 0, 30)),
    ("pt", "às 12:30 esta madrugada", dt(6, 27, 0, 30)),
    ("es", "el viernes de madrugada a las doce menos cuarto",
     dt(6, 30, 23, 45)),
])
def test_twelve_is_midnight_beside_a_small_hours_word(lang, text, start):
    assert read(lang, text, A00)[0] == start


def test_night_word_of_an_end_before_the_start():
    assert read("en", "from 10 to 9 at night") == (
        dt(6, 27, 10), dt(6, 27, 21, 1), "")
