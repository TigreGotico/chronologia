"""hr and sr "večeras" and bg "довечера" (this evening) are read where they are
the only time in the text.

The anchor is Monday 1 June 2026, 14:00.  The evening is the CLDR 47 band
evening1: 18:00 to 21:00 in hr and sr, 18:00 to 22:00 in bg.
"""
from datetime import datetime

import pytest

from chronologia import extract_candidates, extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 1, 14)


def _read(text, lang, anchor=ANCHOR):
    got = extract_timespan(text, lang, anchor)
    if got is None:
        return None
    return got[0].start_datetime, got[0].end_datetime, got[1]


@pytest.mark.parametrize("hour", (7, 14, 20))
@pytest.mark.parametrize("lang,text,until,rest", [
    ("hr", "Što ima večeras u kinu?", 21, "Što ima u kinu"),
    ("hr", "večeras", 21, ""),
    ("hr", "Kakvo je vrijeme večeras", 21, "Kakvo je vrijeme"),
    ("hr", "Večeras ostajemo doma.", 21, "ostajemo doma"),
    ("hr", "Večeras idemo do bake.", 21, "idemo do bake"),
    ("sr", "kakvo je vreme večeras", 21, "kakvo je vreme"),
    ("sr", "Вечерас идемо у биоскоп.", 21, "идемо у биоскоп"),
    ("bg", "какво ще е времето довечера", 22, "какво ще е времето"),
    ("bg", "Довечера ще ходим на кино.", 22, "ще ходим на кино"),
])
def test_alone_it_is_the_evening_of_today(lang, text, until, rest, hour):
    assert _read(text, lang, datetime(2026, 6, 1, hour)) == (
        datetime(2026, 6, 1, 18), datetime(2026, 6, 1, until), rest)


@pytest.mark.parametrize("lang,text", [
    ("hr", "vidimo se večeras"), ("sr", "видимо се вечерас"),
    ("bg", "ще се видим довечера")])
def test_the_other_readers_agree(lang, text):
    evening = datetime(2026, 6, 1, 18)
    assert [r.span.start_datetime for r in extract_timespans(
        text, lang, ANCHOR)] == [evening]
    assert extract_candidates(
        text, lang, ANCHOR)[0].span.start_datetime == evening


@pytest.mark.parametrize("lang,text,hour", [
    ("hr", "u 8 igra Hajduk večeras", 20),
    ("hr", "u 8 idemo u kino večeras", 20),
    ("hr", "u 7 imamo probu večeras", 19),
    ("hr", "vidimo se u 8 ispred kina večeras", 20),
    ("hr", "večeras u osam ili u devet", 20),
    ("hr", "Koncert je večeras. Vrata se otvaraju u 20 sati.", 20),
    ("sr", "u 8 igra Zvezda večeras", 20),
    ("bg", "в 8 играе Левски довечера", 20),
    ("bg", "ще се видим в 8 пред киното довечера", 20),
])
def test_beside_a_clock_the_hour_is_the_next_one(lang, text, hour):
    assert _read(text, lang)[0] == datetime(2026, 6, 1, hour)


@pytest.mark.parametrize("lang,text,day", [
    ("hr", "Večeras ne mogu, vidimo se u petak.", 5),
    ("sr", "večeras ne mogu, vidimo se sutra", 2),
    ("bg", "довечера не мога, ще се видим утре", 2),
])
def test_beside_another_day_the_day_is_read(lang, text, day):
    start, end, _ = _read(text, lang)
    assert (start, end) == (datetime(2026, 6, day), datetime(2026, 6, day + 1))


@pytest.mark.parametrize("lang,text", [
    ("hr", "radimo do ponoći večeras"),
    ("hr", "prije večeras"),
    ("sr", "od sada do večeras"),
    ("bg", "от сега до довечера"),
    ("hr", "za večeras trebam 8 stolica"),
])
def test_an_end_of_a_range_or_a_number_leaves_it_unread(lang, text):
    assert _read(text, lang) is None
