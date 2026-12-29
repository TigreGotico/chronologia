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


@THREE_HOURS
@pytest.mark.parametrize("lang,text,start,rest", [
    ("hr", "jedanaest sati večeras", 23, ""),
    ("sr", "jedanaest sati večeras", 23, ""),
    ("hr", "pomaknuli smo na devet sati večeras", 21, "pomaknuli smo na"),
    ("bg", "единайсет часа довечера", 23, ""),
    # words between the clock and the evening
    ("hr", "Sastanak u osam sati u uredu večeras", 20, "Sastanak u uredu"),
    ("hr", "Vidimo se u 9 u kinu večeras", 21, "Vidimo se u kinu"),
    ("hr", "Vidimo se u 11 u kinu večeras", 23, "Vidimo se u kinu"),
    ("sr", "Vidimo se u 8 kod Ane večeras", 20, "Vidimo se kod Ane"),
    ("sr", "Видимо се у 9 у биоскопу вечерас", 21, "Видимо се у биоскопу"),
    ("sr", "Vidimo se u 11 u bioskopu večeras", 23, "Vidimo se u bioskopu"),
    ("bg", "Ще се видим в 8 в киното довечера", 20, "Ще се видим в киното"),
    ("bg", "Ще се видим в 9 в киното довечера", 21, "Ще се видим в киното"),
    ("bg", "Ще се видим в 11 в киното довечера", 23, "Ще се видим в киното"),
    # "from" and "around"
    ("hr", "Koncert je večeras od 20 sati.", 20, "Koncert je"),
    ("sr", "večeras od 20:00", 20, ""),
    ("bg", "Концертът е довечера от 20 часа", 20, "Концертът е"),
    ("hr", "večeras oko 20 sati", 20, ""),
    ("hr", "večeras oko osam sati", 20, ""),
    ("sr", "вечерас око 20 сати", 20, ""),
    ("bg", "довечера около 20 часа", 20, ""),
])
def test_the_hour_of_this_evening(lang, text, start, rest, hour):
    assert _read(lang, text, _june(1, hour)) == (
        _june(1, start), _june(1, start, 1), rest)


@THREE_HOURS
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2414")
@pytest.mark.parametrize("lang,text,start,rest", [
    ("hr", "Podsjeti me u 8 da nazovem mamu večeras", 20,
     "Podsjeti me da nazovem mamu"),
    ("hr", "Rezerviraj stol u 8 za dvoje večeras", 20, "Rezerviraj stol za dvoje"),
])
def test_this_evening_behind_an_unlisted_word(lang, text, start, rest, hour):
    assert _read(lang, text, _june(1, hour)) == (
        _june(1, start), _june(1, start, 1), rest)


@pytest.mark.parametrize("hour,day", [(9, 1), (14, 1), (22, 2)])
@pytest.mark.parametrize("lang,text,start,rest", [
    ("ru", "встречаемся в 8 в парке каждый вечер", 20, "встречаемся в парке"),
    ("ru", "встречаемся в 9 в парке каждый вечер", 21, "встречаемся в парке"),
    ("uk", "фільм о 8 в кіно щовечора", 20, "фільм в кіно"),
    ("uk", "фільм о 9 в кіно щовечора", 21, "фільм в кіно"),
    ("hr", "u 8 u kinu svaku večer", 20, "u kinu"),
    ("sr", "u 9 u bioskopu svako veče", 21, "u bioskopu"),
    ("hr", "svaku večer od 20:00", 20, ""),
    ("ru", "каждый вечер с 20:00", 20, ""),
    ("uk", "щовечора з 20:00", 20, ""),
])
def test_the_next_hour_of_every_evening(lang, text, start, rest, hour, day):
    assert _read(lang, text, _june(1, hour)) == (
        _june(day, start), _june(day, start, 1), rest)


@THREE_HOURS
@pytest.mark.parametrize("lang,text,start", [
    ("hr", "večeras u 2 ujutro", 2),
    ("hr", "večeras u 3 u noći", 3),
    ("bg", "довечера в 1 през нощта", 1),
])
def test_the_small_hours_behind_this_evening(lang, text, start, hour):
    assert _read(lang, text, _june(1, hour)) == (
        _june(2, start), _june(2, start, 1), "")


# English "tonight" loses the second clause in the same way
@pytest.mark.xfail(strict=True, reason="#2373: the evening word of another clause")
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "tonight i can't, see you on friday", _june(5, 0), _june(6, 0)),
    ("hr", "Večeras ne mogu, vidimo se u petak.", _june(5, 0), _june(6, 0)),
    ("en", "from 9 to 11 tomorrow, tonight no", _june(2, 9), _june(2, 11, 1)),
    ("hr", "od 9 do 11 sutra, večeras ne", _june(2, 9), _june(2, 11, 1)),
    ("hr", "od 9 do 11 u petak, večeras ne", _june(5, 9), _june(5, 11, 1)),
])
def test_an_evening_word_of_another_clause(lang, text, start, end):
    assert _read(lang, text, _june(1, 9))[:2] == (start, end)
