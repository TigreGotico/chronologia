"""hr and sr "večeras" and bg "довечера" (this evening) are read where they are
the only time in the text.

The anchor is Monday 1 June 2026, 14:00.  The evening is the CLDR 47 band
evening1: 18:00 to 21:00 in hr and sr, 18:00 to 22:00 in bg.
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_timespan,
                         extract_timespans)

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


@pytest.mark.parametrize("lang,text,hour,minute", [
    ("hr", "utakmica 20 sati večeras", 20, 0),
    ("hr", "utakmica večeras 20 sati", 20, 0),
    ("hr", "osam sati večeras", 20, 0),
    ("hr", "podsjeti me za dva sata da večeras nazovem mamu", 16, 0),
    ("hr", "probudi me za 30 minuta večeras", 14, 30),
    ("sr", "utakmica 20 sati večeras", 20, 0),
    ("sr", "podseti me za sat vremena da večeras pozovem mamu", 15, 0),
    ("bg", "мач 20 часа довечера", 20, 0),
    ("bg", "довечера от 20 часа мач", 20, 0),
    ("bg", "събуди ме след 30 минути довечера", 14, 30),
])
def test_an_event_keeps_its_clock(lang, text, hour, minute):
    assert extract_event(text, lang, ANCHOR).span.start_datetime == datetime(
        2026, 6, 1, hour, minute)


@pytest.mark.parametrize("lang,text", [
    ("hr", "sastanak u 21 sat večeras"),
    ("hr", "sastanak večeras od 2 sata"),
    ("sr", "za pola sata večeras"),
    ("bg", "половин час довечера"),
    ("hr", "film večeras dva sata"),
])
def test_an_event_with_a_length_leaves_it_unread(lang, text):
    assert extract_event(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,summary", [
    ("hr", "večeras koncert u parku", "koncert u parku"),
    ("sr", "вечерас концерт", "концерт"),
    ("bg", "довечера концерт", "концерт"),
])
def test_an_event_of_this_evening(lang, text, summary):
    got = extract_event(text, lang, ANCHOR)
    assert (got.span.start_datetime, got.summary) == (
        datetime(2026, 6, 1, 18), summary)
