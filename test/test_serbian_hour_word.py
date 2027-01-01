"""The Serbian hour word "čas" beside "sat", in both scripts."""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan)

ANCHOR = datetime(2026, 6, 1, 14, 0)  # a Monday
CYRILLIC = str.maketrans("abvgdđežzijklmnoprstćufhcčšŽPSURDI",
                         "абвгдђежзијклмнопрстћуфхцчшЖПСУРДИ")


def _cyrillic(text):
    for latin, letter in (("lj", "љ"), ("nj", "њ"), ("dž", "џ")):
        text = text.replace(latin, letter)
    return text.translate(CYRILLIC)


SCRIPTS = pytest.mark.parametrize("script", [str, _cyrillic], ids=["latin", "cyrillic"])


def _at(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _start(text, anchor=ANCHOR):
    got = extract_timespan(text, "sr", anchor)
    return got and got.span.start.replace(tzinfo=None)


@SCRIPTS
@pytest.mark.parametrize("text,start", [
    ("u 8 časova uveče", _at(1, 20)),
    ("u tri časa popodne", _at(1, 15)),
    ("sutra u jedan čas popodne", _at(2, 13)),
    ("sastanak je sutra u 14 časova", _at(2, 14)),
    ("u petak u 22 časa", _at(5, 22)),
    ("sutra u 21 čas", _at(2, 21)),
    ("u 9 časova ujutru", _at(2, 9)),
    ("sutra 8 časova", _at(2, 8)),
    ("sutra 8 časova ujutru", _at(2, 8)),
    ("petak, 20 časova, bioskop", _at(5, 20)),
    # a length
    ("za dva časa", _at(1, 16)),
    ("za 48 časova", _at(3, 14)),
    ("pre dva časa", _at(1, 12)),
    ("pre pet časova", _at(1, 9)),
    ("sastanak je zakazan za petak u 18 časova", _at(5, 18)),
    # a clock in another zone; the anchor is naive, so the hour stays as written
    ("sutra u 14 časova po njujorškom vremenu", _at(2, 14)),
])
def test_the_hour_word(text, start, script):
    assert _start(script(text)) == start


@pytest.mark.parametrize("anchor", [_at(1, h) for h in (7, 9, 14, 19)])
def test_an_evening_hour_at_each_hour_of_the_day(anchor):
    assert _start("u 8 časova uveče", anchor) == _at(1, 20)


@SCRIPTS
@pytest.mark.parametrize("text,start,end", [
    ("sutra od 8 do 16 časova", _at(2, 8), _at(2, 16, 1)),
    ("u utorak od 22,00 časa do 6,00 časova", _at(2, 22), _at(3, 6, 1)),
    ("od 8 do 10 časova uveče", _at(1, 20), _at(1, 22, 1)),
])
def test_a_range(text, start, end, script):
    got = extract_timespan(script(text), "sr", ANCHOR)
    assert (got.span.start, got.span.end) == (start, end)


@SCRIPTS
def test_the_zone_of_a_city(script):
    got = extract_timespan(script("sutra u 14 časova po njujorškom vremenu"), "sr", ANCHOR)
    assert got.span.start.replace(tzinfo=None) == _at(2, 14)
    assert got.span.start.utcoffset() == timedelta(hours=-4)


@SCRIPTS
def test_a_zone_behind_a_clock_with_za(script):
    got = extract_timespan(script("sastanak je zakazan za 16 časova po moskovskom vremenu"),
                           "sr", ANCHOR)
    assert got.span.start.replace(tzinfo=None) == _at(1, 16)
    assert got.span.start.utcoffset() == timedelta(hours=3)


@SCRIPTS
def test_every_evening(script):
    got = extract_recurrence(script("svaki dan u 8 časova uveče"), "sr", ANCHOR)
    assert got[0].to_string() == "FREQ=DAILY;BYHOUR=20"


@SCRIPTS
def test_the_length_of_an_event(script):
    got = extract_event(script("sastanak sutra u 10 časova traje dva časa"), "sr", ANCHOR)
    assert (got.span.start.replace(tzinfo=None), got.duration) == (_at(2, 10), timedelta(hours=2))


@SCRIPTS
@pytest.mark.parametrize("text,start", [
    ("čas engleskog u 8", _at(1, 20)),
    ("u 8 je čas matematike", _at(1, 20)),
    ("drugi čas", None),
    ("poslednji čas", None),
    ("sledeći čas", None),
    ("u isti čas", None),
    ("ovog časa", None),
    ("raspored časova", None),
    ("posle časova", None),
    # "in a moment", and no hour
    ("za čas", None),
    ("vraćam se za čas", None),
])
def test_a_lesson_or_a_moment(text, start, script):
    assert _start(script(text)) == start


# a count of hours or an ordinal is a lesson or a length
@SCRIPTS
@pytest.mark.parametrize("text,start", [
    ("imam dva časa danas", _at(1, 0)),
    ("imam tri časa u sredu", _at(3, 0)),
    ("imam 5 časova u petak", _at(5, 0)),
    ("otvoreno 24 časa u nedelju", _at(7, 0)),
    ("film traje dva časa i počinje u 8", _at(1, 20)),
    ("voz kasni 2 časa, dolazi u 18", _at(1, 18)),
    ("petak u 18, trajanje 2 časa", _at(5, 18)),
    ("sastanak sutra u 10, dva časa", _at(2, 10)),
    ("sastanak sutra u 10 časova traje dva časa", _at(2, 10)),
    ("traje dva časa", None),
    ("radim 8 časova dnevno", None),
    ("svakih 8 časova", None),
    ("1. čas je u 8", _at(1, 20)),
    ("3. čas u petak", _at(5, 0)),
    ("u petak 3. čas", _at(5, 0)),
    ("u sredu 1. čas istorija", _at(3, 0)),
    ("3. čas srpski u sredu", _at(3, 0)),
    ("posle 5. časa u petak", _at(5, 0)),
    # behind a day, with more words
    ("sutra dva časa matematike", _at(2, 0)),
    ("u petak dva časa klavira", _at(5, 0)),
    ("danas dva časa klavira", _at(1, 0)),
    ("sutra dva časa vožnje u 15", _at(2, 15)),
    ("u sredu dva časa plivanja u 17", _at(3, 17)),
    ("svaki petak dva časa u 18", _at(5, 18)),
    ("5. čas", None),
])
def test_a_count_or_an_ordinal_is_no_clock(text, start, script):
    assert _start(script(text)) == start


@SCRIPTS
@pytest.mark.parametrize("text,rule", [
    ("učim dva časa svaki dan u 17", "FREQ=DAILY;BYHOUR=17"),
    ("vežbam dva časa svaki dan", "FREQ=DAILY"),
    ("podseti me svaki dan da vežbam dva časa", "FREQ=DAILY"),
    ("svaki dan 8 časova", "FREQ=DAILY"),
    ("svaki ponedeljak 3 časa fizike", "FREQ=WEEKLY;BYDAY=MO"),
    ("svaki petak dva časa u 18", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18"),
])
def test_a_count_gives_a_rule_no_hour(text, rule, script):
    assert extract_recurrence(script(text), "sr", ANCHOR)[0].to_string() == rule


COUNTS = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/2447")


@pytest.mark.parametrize("text,start", [
    ("dva časa klavira sutra", _at(2, 0)),
    ("dva časa posle ručka sutra", _at(2, 0)),
    ("film traje dva sata i počinje u 8", _at(1, 20)),
    ("dva časa pre leta sutra", _at(2, 0)),
    ("podseti me 2 časa pre sastanka u petak", _at(5, 0)),
    ("sastanak sutra u 10 od dva časa", _at(2, 10)),
    *(pytest.param(*row, marks=COUNTS) for row in [
    # at the start of the text
    ("dva časa", None),
    ("24 časa dnevno", None),
    # a length before or after an event
    ("sutra pre 9 časova", _at(2, 0)),
    ("posle 17 časova u petak", _at(5, 0)),
    ("za dva časa sutra", _at(2, 0)),
    ("rok je 24 časa od petka", _at(5, 0)),
    # behind a word that can also lead a clock
    ("zakaži sastanak od 2 časa u petak u 10", _at(5, 10)),
    ("predavanje od dva časa u sredu u 12", _at(3, 12)),
    ("kurs od 20 časova počinje u ponedeljak", _at(1, 0)),
    ("od drugog časa sutra", _at(2, 0)),
    # "sat" is a clock with no lead
    ("imam dva sata danas", _at(1, 0)),
    ("imam 5 sati u petak", _at(5, 0)),
    ("traje dva sata", None),
])])
def test_a_count_that_reads_as_a_clock(text, start):
    got = extract_timespan(text, "sr", ANCHOR)
    assert (got and (got.span.start, got.span.end)) == (
        start and (start, start + (timedelta(days=1) if start.hour == 0
                                   else timedelta(minutes=1))))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2463")
@pytest.mark.parametrize("text,start", [
    ("oko 5 časova popodne", _at(1, 17)),
    ("sutra oko 14 časova", _at(2, 14)),
])
def test_about_an_hour(text, start):
    assert _start(text) == start


@pytest.mark.parametrize("text,start", [
    ("čekao sam oko dva časa danas", _at(1, 0)),
    ("put traje oko 3 časa u petak", _at(5, 0)),
])
def test_about_a_number_of_hours(text, start):
    assert _start(text) == start
