"""A range from a bare 12 to a bare hour from 1 to 11 starts at noon.

It starts at midnight when any word of the text can name a part of the day or
midnight.  Anchor Monday 1 June 2026; 5 June is the Friday.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHORS = [(9, 0), (14, 0), (22, 0), (22, 30)]


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(lang, text, clock):
    got = extract_timespan(text, lang, _june(1, *clock))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("en", "from 12 to 1", (12, 0), (13, 1), ""),
    ("en", "from twelve to one", (12, 0), (13, 1), ""),
    ("en", "from 12 to 5", (12, 0), (17, 1), ""),
    ("en", "from 12 to 1:30", (12, 0), (13, 31), ""),
    ("en", "from 12:30 to 1:30", (12, 30), (13, 31), ""),
    ("en", "between 12 and 2", (12, 0), (14, 1), ""),
    ("en", "from 12 o'clock to 2 o'clock", (12, 0), (14, 1), ""),
    ("en", "every day from 12 to 1", (12, 0), (13, 1), "every day"),
    ("en", "lunch from 12 to 1 with ana", (12, 0), (13, 1), "lunch with ana"),
    ("es", "de 12 a 2", (12, 0), (14, 1), ""),
    ("es", "de 12:30 a 1:30", (12, 30), (13, 31), ""),
    ("pt", "das 12 às 2", (12, 0), (14, 1), ""),
    ("gl", "das 12 ás 2", (12, 0), (14, 1), ""),
    ("ca", "de les 12 a les 2", (12, 0), (14, 1), ""),
    ("it", "dalle 12 alle 2", (12, 0), (14, 1), ""),
    ("fr", "de 12 heures à 2 heures", (12, 0), (14, 1), ""),
    ("fr", "de midi à 2 heures", (12, 0), (14, 1), ""),
    ("ro", "de la 12 la 2", (12, 0), (14, 1), ""),
    ("de", "von 12 bis 1 Uhr", (12, 0), (13, 1), ""),
    ("nl", "van 12 tot 1 uur", (12, 0), (13, 1), ""),
    ("nl", "van 12 uur tot 2 uur", (12, 0), (14, 1), ""),
    ("sv", "från 12 till 2", (12, 0), (14, 1), ""),
    ("da", "fra 12 til 2", (12, 0), (14, 1), ""),
    ("nb", "fra 12 til 2", (12, 0), (14, 1), ""),
    ("pl", "od 12 do 2", (12, 0), (14, 1), ""),
    ("cs", "od 12 do 2", (12, 0), (14, 1), ""),
    ("cs", "od 12 do 2 hodin", (12, 0), (14, 1), ""),
    ("hr", "od 12 do 2", (12, 0), (14, 1), ""),
    ("bg", "от 12 до 2", (12, 0), (14, 1), ""),
    ("ru", "с 12 до 2 часов", (12, 0), (14, 1), ""),
    ("ar", "من 12 إلى 2", (12, 0), (14, 1), ""),
])
def test_a_bare_twelve_is_noon(lang, text, start, end, rest, clock):
    day = 1 if clock[0] < 12 else 2
    assert _read(lang, text, clock) == (_june(day, *start), _june(day, *end), rest)


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang,text,day,hour", [
    ("en", "friday from 12 to 1", 5, 13),
    ("en", "from 12 to 1 on friday", 5, 13),
    ("en", "from 12 to 1 tomorrow", 2, 13),
    ("de", "am freitag von 12 bis 2", 5, 14),
    ("de", "morgen von 12 bis 2", 2, 14),
    ("fr", "demain de 12 à 2", 2, 14),
    ("es", "el viernes de 12 a 2", 5, 14),
    ("es", "mañana de 12 a 2", 2, 14),
    ("pt", "amanhã das 12 às 2", 2, 14),
    ("cs", "v pátek od 12 do 2", 5, 14),
    ("pl", "jutro od 12 do 2", 2, 14),
])
def test_noon_of_a_named_day(lang, text, day, hour, clock):
    assert _read(lang, text, clock) == (_june(day, 12), _june(day, hour, 1), "")


@pytest.mark.parametrize("clock", ANCHORS)
@pytest.mark.parametrize("lang,text,day,end,rest", [
    ("en", "friday nights from 12 to 2", 5, 2, "nights"),
    ("en", "nights from 12 to 2", 2, 2, "nights"),
    ("en", "nightly from 12 to 2", 2, 2, "nightly"),
    ("en", "overnight from 12 to 2", 2, 2, "overnight"),
    ("en", "after midnight from 12 to 2", 2, 2, "after midnight"),
    ("en", "from 12 to 2 am", 2, 2, ""),
    ("en", "from 12 to 8 am", 2, 8, ""),
    ("cs", "v noci od 12 do 2", 2, 2, "v noci"),
    ("cs", "v pátek v noci od 12 do 2", 5, 2, "v noci"),
    ("cs", "v pátek v noci od 12 do 3", 5, 3, "v noci"),
    ("cs", "zítra v noci od 12 do 2", 2, 2, "v noci"),
    ("cs", "každou noc od 12 do 2", 2, 2, "každou noc"),
    ("cs", "každý den v noci od 12 do 2", 2, 2, "každý den v noci"),
    ("sk", "v noci od 12 do 2", 2, 2, "v noci"),
    ("sk", "v piatok v noci od 12 do 2", 5, 2, "v noci"),
    ("bg", "през нощта от 12 до 2", 2, 2, "през нощта"),
    ("bg", "в петък през нощта от 12 до 2", 5, 2, "през нощта"),
    ("bg", "всяка нощ от 12 до 2", 2, 2, "всяка нощ"),
    ("hr", "u noći od 12 do 2", 2, 2, "u noći"),
    ("hr", "u petak u noći od 12 do 2", 5, 2, "u noći"),
    ("de", "freitagnacht von 12 bis 2", 5, 2, ""),
    pytest.param("de", "freitagabend von 12 bis 2", 6, 2, "",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason="chronologia#2186")),
    ("pt", "todas as noites das 12 às 2", 2, 2, "todas as noites"),
    ("es", "todas las noches de 12 a 2", 2, 2, "todas las noches"),
])
def test_a_word_for_the_night_keeps_midnight(lang, text, day, end, rest, clock):
    assert _read(lang, text, clock) == (_june(day, 0), _june(day, end, 1), rest)


@pytest.mark.parametrize("lang,text", [
    ("fr", "de 12h à 2h"), ("pt", "das 12h às 2h"),
])
def test_hours_with_h_are_on_the_24_hour_clock(lang, text):
    assert _read(lang, text, (9, 0)) == (_june(1, 12), _june(2, 2, 1), "")


@pytest.mark.xfail(strict=True, reason="chronologia#2325: no night word of the locale")
@pytest.mark.parametrize("text,month,day", [
    ("friday nite from 12 to 2", 6, 5),
    ("in the wee hours from 12 to 2", 6, 2),
    ("before dawn from 12 to 2", 6, 2),
    ("new year's eve from 12 to 2", 12, 31),
])
def test_a_night_word_that_the_locale_has_not(text, month, day):
    assert _read("en", text, (14, 0))[0] == datetime(2026, month, day)


@pytest.mark.xfail(strict=True, reason="chronologia#2325: only the sense is of the night")
@pytest.mark.parametrize("text", [
    "i slept from 12 to 8", "set do not disturb from 12 to 7",
    "lights off from 12 to 6",
])
def test_a_night_with_no_night_word(text):
    assert _read("en", text, (9, 0))[0] == _june(2, 0)


@pytest.mark.parametrize("lang,text", [
    ("en", "from 12 to 03"), ("de", "von 12 bis 03 Uhr"),
])
def test_an_hour_with_a_leading_zero_is_not_the_afternoon(lang, text):
    assert _read(lang, text, (9, 0))[1].hour == 3
