"""An afternoon word behind "9 to 5" is of the 5: the range starts at 09:00.

Beside an hour word the start took the afternoon too, and read as 21:00.
Anchor Monday 1 June 2026; 5 June is the Friday.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHORS = [(9, 0), (14, 0), (22, 0), (22, 30)]
AFTERNOON = {
    "nl": "van {} tot {} uur 's middags",
    "fy": "fan {} oant {} oere middeis",
    "ru": "с {} до {} часов дня",
    "cs": "od {} do {} hodin odpoledne",
    "sk": "od {} do {} hodín popoludní",
    "bg": "от {} до {} часа следобед",
}


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(lang, text, clock):
    got = extract_timespan(text, lang, _june(1, *clock))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("start,end", [(9, 5), (8, 4), (10, 2), (11, 1), (7, 6)])
@pytest.mark.parametrize("lang", AFTERNOON)
def test_the_start_is_in_the_morning(lang, start, end, clock):
    day = 1 if clock == (9, 0) and start >= 9 else 2
    assert _read(lang, AFTERNOON[lang].format(start, end), clock) == (
        _june(day, start), _june(day, end + 12, 1), "")


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang,text,rest", [
    ("nl", "vrijdag van 9 tot 5 uur 's middags", ""),
    ("nl", "van 9 tot 5 uur 's middags op vrijdag", ""),
    ("ru", "в пятницу с 9 до 5 часов дня", ""),
    ("cs", "v pátek od 9 do 5 hodin odpoledne", ""),
    ("bg", "в петък от 9 до 5 часа следобед", ""),
    ("nl", "goedemorgen, vrijdag van 9 tot 5 uur 's middags", "goedemorgen"),
])
def test_on_a_named_day(lang, text, rest, clock):
    assert _read(lang, text, clock) == (_june(5, 9), _june(5, 17, 1), rest)


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang,text", [
    ("nl", "morgen tussen 9 en 2 uur 's middags"),
    ("nl", "morgen van 9 tot 2 uur 's middags"),
    ("fr", "demain de 9 à 2 heures de l'après-midi"),
    ("ca", "demà de 9 a 2 hores de la tarda"),
])
def test_one_hour_word_for_both_hours(lang, text, clock):
    assert _read(lang, text, clock) == (_june(2, 9), _june(2, 14, 1), "")


@pytest.mark.parametrize("lang,text,start,end", [
    # an evening or a night word, or a start with its own half of the day
    ("nl", "van 9 tot 1 uur 's nachts", _june(1, 21), _june(2, 1, 1)),
    ("nl", "van 9 uur 's avonds tot 5 uur 's middags", _june(1, 21), _june(2, 17, 1)),
    ("nl", "van 1 tot 5 uur 's middags", _june(1, 13), _june(1, 17, 1)),
    ("ru", "с 9 вечера до 5 часов дня", _june(1, 21), _june(2, 17, 1)),
])
def test_what_stays(lang, text, start, end):
    assert _read(lang, text, (9, 0)) == (start, end, "")


@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("nl", "vrijdag 's avonds van 9 tot 2 uur 's middags",
     _june(5, 21), _june(6, 14, 1), "s avonds"),
    ("nl", "zaterdag 's nachts van 11 tot 1 uur 's middags",
     _june(6, 23), _june(7, 13, 1), "s nachts"),
    ("ru", "сегодня вечером с 9 до 2 часов дня",
     _june(1, 21), _june(2, 14, 1), "сегодня вечером"),
    ("cs", "dnes večer od 9 do 2 hodin odpoledne",
     _june(1, 21), _june(2, 14, 1), "dnes večer"),
    ("cs", "v sobotu v noci od 11 do 2 hodin odpoledne",
     _june(6, 23), _june(7, 14, 1), "v noci"),
    ("sk", "v sobotu v noci od 11 do 2 hodín popoludní",
     _june(6, 23), _june(7, 14, 1), "v noci"),
    ("bg", "тази вечер от 9 до 2 часа следобед",
     _june(1, 21), _june(2, 14, 1), "тази вечер"),
    ("hr", "u petak navečer od 9 do 2 sati popodne",
     _june(1, 21), _june(2, 14, 1), "u petak navečer"),
    ("sr", "у петак увече од 9 до 2 сати поподне",
     _june(1, 21), _june(2, 14, 1), "у петак увече"),
    ("hr", "večeras od 9 do 2 sati popodne",
     _june(1, 21), _june(2, 14, 1), "večeras"),
    ("sr", "вечерас од 9 до 2 сати поподне",
     _june(1, 21), _june(2, 14, 1), "вечерас"),
    ("bg", "довечера от 9 до 2 часа следобед",
     _june(1, 21), _june(2, 14, 1), "довечера"),
    ("ru", "каждый вечер с 9 до 2 часов дня",
     _june(1, 21), _june(2, 14, 1), "каждый вечер"),
    ("uk", "щовечора з 9 до 2 годин дня",
     _june(1, 21), _june(2, 14, 1), "щовечора"),
    ("cs", "každou noc od 9 do 2 hodin odpoledne",
     _june(1, 21), _june(2, 14, 1), "každou noc"),
    ("sk", "každú noc od 9 do 2 hodín popoludní",
     _june(1, 21), _june(2, 14, 1), "každú noc"),
    ("bg", "всяка нощ от 9 до 2 часа следобед",
     _june(1, 21), _june(2, 14, 1), "всяка нощ"),
    ("hr", "svaku noć od 11 do 2 sati popodne",
     _june(1, 23), _june(2, 14, 1), "svaku noć"),
    ("hr", "svake večeri od 9 do 2 sati popodne",
     _june(1, 21), _june(2, 14, 1), "svake večeri"),
    ("sr", "сваке ноћи од 11 до 2 сати поподне",
     _june(1, 23), _june(2, 14, 1), "сваке ноћи"),
])
def test_an_evening_word_in_front_keeps_the_evening(lang, text, start, end, rest):
    assert _read(lang, text, (9, 0)) == (start, end, rest)


@pytest.mark.parametrize("lang,text,rest", [
    ("ru", "каждый день с 9 до 5 часов дня", "каждый день"),
    ("uk", "кожного дня з 9 до 5 годин дня", "кожного дня"),
])
def test_another_word_in_front(lang, text, rest):
    assert _read(lang, text, (9, 0)) == (_june(1, 9), _june(1, 17, 1), rest)


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang", AFTERNOON)
def test_the_end_is_at_noon(lang, clock):
    day = 1 if clock == (9, 0) else 2
    assert _read(lang, AFTERNOON[lang].format(9, 12), clock) == (
        _june(day, 9), _june(day, 12, 1), "")


@pytest.mark.parametrize("text,start,end", [
    ("van 9 tot 12 uur 's avonds", _june(1, 21), _june(2, 0, 1)),
    ("van 9 tot 12 uur 's nachts", _june(1, 21), _june(2, 0, 1)),
    ("van 11 tot 12 uur", _june(1, 11), _june(1, 12, 1)),
])
def test_twelve_with_no_afternoon_word(text, start, end):
    assert _read("nl", text, (9, 0)) == (start, end, "")


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("front", [
    "de winkel is open van", "elke werkdag van", "op werkdagen van", "ik werk van"])
def test_words_in_front_of_dutch_hours(front, clock):
    day = 1 if clock == (9, 0) else 2
    assert _read("nl", f"{front} 9 tot 5 uur 's middags", clock) == (
        _june(day, 9), _june(day, 17, 1), front)
