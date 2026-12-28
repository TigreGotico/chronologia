"""Slavic words for "tonight", "every evening" and "every night" (#2343).

Bands: Unicode CLDR 47 day periods.  Anchor Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

HOURS = pytest.mark.parametrize("hour", [9, 14])
THREE_HOURS = pytest.mark.parametrize("hour", [9, 14, 22])


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("hr", "večeras", _june(1, 18), _june(1, 21)),
    ("sr", "večeras", _june(1, 18), _june(1, 21)),
    ("sr", "вечерас", _june(1, 18), _june(1, 21)),
    ("bg", "довечера", _june(1, 18), _june(1, 22)),
    ("ru", "каждый вечер", _june(1, 18), _june(2, 0)),
    ("uk", "щовечора", _june(1, 18), _june(2, 0)),
    ("uk", "кожного вечора", _june(1, 18), _june(2, 0)),
    ("hr", "svaku večer", _june(1, 18), _june(1, 21)),
    ("sr", "свако вече", _june(1, 18), _june(1, 21)),
    ("cs", "každou noc", _june(1, 22), _june(2, 4)),
    ("sk", "každú noc", _june(1, 22), _june(2, 4)),
    ("bg", "всяка нощ", _june(1, 22), _june(2, 4)),
    ("hr", "svaku noć", _june(1, 21), _june(2, 4)),
    ("hr", "vidimo se večeras u 8", _june(1, 20), _june(1, 20, 1)),
    ("sr", "вечерас од 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("bg", "довечера от 8 до 10", _june(1, 20), _june(1, 22, 1)),
])
def test_the_band_of_the_word(lang, text, start, end, hour):
    rest = "vidimo se" if text.startswith("vidimo") else ""
    assert _read(lang, text, _june(1, hour)) == (start, end, rest)


@pytest.mark.parametrize("lang,text,day,hour", [
    ("ru", "каждый вечер в 8", 2, 20),
    ("uk", "щовечора о 8", 2, 20),
    ("cs", "každou noc v 11", 1, 23),
    ("cs", "každou noc ve 2", 2, 2),
    ("sk", "každú noc o 11", 1, 23),
    ("bg", "всяка нощ в 11", 1, 23),
    ("bg", "всяка нощ в 2", 2, 2),
    ("hr", "svaku večer u 8", 2, 20),
    ("hr", "svaku noć u 11", 1, 23),
    ("sr", "сваку ноћ у 2", 2, 2),
])
def test_an_hour_beside_the_word_at_22_30(lang, text, day, hour):
    assert _read(lang, text, _june(1, 22, 30)) == (
        _june(day, hour), _june(day, hour, 1), "")


@pytest.mark.parametrize("lang,text,rest", [
    ("hr", "večer poezije 5. lipnja", "večer poezije"),
    ("sr", "вече поезије 5. јуна", "вече поезије"),
])
def test_the_noun_for_evening_leaves_the_date(lang, text, rest):
    assert _read(lang, text, _june(1, 9)) == (_june(5, 0), _june(6, 0), rest)


@pytest.mark.xfail(strict=True, reason="#2352: the hours stay unread")
@pytest.mark.parametrize("lang,text,start,end", [
    ("ru", "каждый вечер с 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("ru", "сегодня вечером с 8 до 10", _june(1, 20), _june(1, 22, 1)),
    ("uk", "щовечора з 8 до 10", _june(1, 20), _june(1, 22, 1)),
])
def test_bare_hours_behind_the_word(lang, text, start, end):
    assert _read(lang, text, _june(1, 9)) == (start, end, "")


@THREE_HOURS
@pytest.mark.parametrize("lang,text,start,rest", [
    ("sr", "Vidimo se u 22 sata večeras.", _june(1, 22), "Vidimo se"),
    ("sr", "видимо се у 22 сата вечерас", _june(1, 22), "видимо се"),
    ("hr", "Vlak kreće u 23 večeras.", _june(1, 23), "Vlak kreće"),
    ("hr", "u 21 večeras", _june(1, 21), ""),
    ("hr", "u 8 večeras", _june(1, 20), ""),
    ("bg", "Влакът тръгва в 22 часа довечера.", _june(1, 22),
     "Влакът тръгва"),
    ("bg", "в 8 часа довечера", _june(1, 20), ""),
])
def test_the_clock_in_front_of_the_word(lang, text, start, rest, hour):
    assert _read(lang, text, _june(1, hour)) == (
        start, start.replace(minute=1), rest)


@THREE_HOURS
@pytest.mark.parametrize("lang,text,start,rest", [
    ("hr", "Film počinje večeras u ponoć.", _june(2, 0), "Film počinje"),
    ("hr", "večeras u 24:00", _june(2, 0), ""),
    ("hr", "večeras u 0:30", _june(2, 0, 30), ""),
    ("hr", "svaku večer u ponoć", _june(2, 0), ""),
    ("hr", "navečer u ponoć", _june(2, 0), ""),
    ("hr", "danas navečer u ponoć", _june(2, 0), ""),
    ("hr", "sutra navečer u ponoć", _june(3, 0), ""),
    ("sr", "свако вече у поноћ", _june(2, 0), ""),
    ("sr", "uveče u ponoć", _june(2, 0), ""),
    ("bg", "Филмът започва довечера в полунощ.", _june(2, 0),
     "Филмът започва"),
    ("bg", "тази вечер в полунощ", _june(2, 0), ""),
    ("en", "tomorrow evening at midnight", _june(3, 0), ""),
    ("en", "june 5 in the evening at midnight", _june(6, 0), ""),
])
def test_midnight_ends_the_evening(lang, text, start, rest, hour):
    assert _read(lang, text, _june(1, hour)) == (
        start, start.replace(minute=start.minute + 1), rest)


@THREE_HOURS
@pytest.mark.parametrize("lang,text,rest", [
    ("hr", "Festival traje od 5. do 10. lipnja, svaku večer.",
     "Festival traje svaku večer"),
    ("hr", "od 5. lipnja do 10. lipnja svaku noć", "svaku noć"),
    ("sr", "od 5. do 10. juna, svako veče", "svako veče"),
    ("bg", "от 5 до 10 юни, всяка нощ", "всяка нощ"),
    ("ru", "Фестиваль идёт с 5 по 10 июня, каждый вечер.",
     "Фестиваль идёт каждый вечер"),
    ("ru", "с 5 по 10 июня, каждое утро", "каждое утро"),
    ("uk", "з 5 по 10 червня, щовечора", "щовечора"),
    ("uk", "з 5 по 10 червня, кожного вечора", "кожного вечора"),
    ("cs", "od 5. do 10. června, každou noc", "každou noc"),
    ("sk", "od 5. do 10. júna, každú noc", "každú noc"),
])
def test_every_evening_does_not_end_a_range_of_days(lang, text, rest, hour):
    assert _read(lang, text, _june(1, hour)) == (_june(5, 0), _june(11, 0), rest)


@THREE_HOURS
def test_every_evening_behind_a_range_of_hours(hour):
    assert _read("hr", "sutra od 8 do 10 svaku večer", _june(1, hour)) == (
        _june(2, 20), _june(2, 22, 1), "")


@pytest.mark.parametrize("lang,text,rest", [
    ("cs", "každý den od 12 do 2", "každý den"),
    ("sk", "každý deň od 12 do 2", "každý deň"),
    ("hr", "svaki dan od 12 do 2", "svaki dan"),
])
def test_every_day_from_twelve_is_noon(lang, text, rest):
    assert _read(lang, text, _june(1, 9)) == (_june(1, 12), _june(1, 14, 1), rest)


@pytest.mark.xfail(strict=True, reason="#2373: the evening word of the clause before the comma")
@pytest.mark.parametrize("lang,text", [
    ("en", "I can't tonight, tomorrow at 9?"),
    ("hr", "Ne mogu večeras, sutra u 9?"),
    ("bg", "Не мога довечера, утре в 9?"),
])
def test_tomorrow_behind_a_refused_evening(lang, text):
    assert _read(lang, text, _june(1, 9))[:2] == (_june(2, 9), _june(2, 9, 1))


@pytest.mark.xfail(strict=True, reason='#2343: a clock with no "u" does not join the word behind it')
@THREE_HOURS
@pytest.mark.parametrize("lang", ["hr", "sr"])
def test_a_clock_with_no_preposition_in_front_of_the_word(lang, hour):
    assert _read(lang, "jedanaest sati večeras", _june(1, hour)) == (
        _june(1, 23), _june(1, 23, 1), "")
