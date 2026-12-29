"""A weekday and a part of the day in one word, said on Tuesday 27 June 2017 at
13:04.  The bands are those of CLDR 47."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def at(day, hour, month=6, minute=0):
    return datetime(2017, month, day, hour, minute)


def read(lang, text):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "am Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "am Montagmorgen", at(3, 5, 7), at(3, 10, 7)),
    ("de", "Samstagnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "Sonntagnacht", at(2, 0, 7), at(2, 5, 7)),
    ("de", "Dienstagvormittag", at(4, 10, 7), at(4, 12, 7)),
    ("de", "Mittwochmittag", at(28, 12), at(28, 12, minute=1)),
    ("de", "Sonnabendabend", at(1, 18, 7), at(2, 0, 7)),
    ("de", "Sonnabendnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "letzten Freitagabend", at(23, 18), at(24, 0)),
    ("de", "nächsten Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "Freitagabend, 30. Juni", at(30, 18), at(1, 0, 7)),
    ("nl", "vrijdagmorgen", at(30, 6), at(30, 12)),
    ("sv", "fredagskväll", at(30, 18), at(1, 0, 7)),
    ("sv", "på lördagsmorgonen", at(1, 5, 7), at(1, 10, 7)),
    ("nb", "fredagskvelden", at(30, 18), at(1, 0, 7)),
    ("nb", "lørdagsmorgen", at(1, 6, 7), at(1, 10, 7)),
    ("nn", "laurdagskveld", at(1, 18, 7), at(2, 0, 7)),
])
def test_the_part_of_the_weekday(lang, text, start, end):
    assert read(lang, text)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("de", "am Freitagabend um 8", at(30, 20)),
    ("de", "am Freitagabend um 12", at(1, 0, 7)),
    ("de", "am Montagmorgen um 9", at(3, 9, 7)),
    ("de", "am Samstagabend um halb acht", at(1, 19, 7, 30)),
    ("nl", "vrijdagmorgen om 9", at(30, 9)),
    ("sv", "på fredagskvällen klockan 8", at(30, 20)),
    ("nb", "fredagskveld klokken 8", at(30, 20)),
])
def test_the_clock_after_the_compound(lang, text, start):
    assert read(lang, text)[0] == start


@pytest.mark.parametrize("text,start,end", [
    ("Freitagabend von 7 bis 9", at(30, 19), at(30, 21, minute=1)),
    ("Montagmorgen von 9 bis 11", at(3, 9, 7), at(3, 11, 7, 1)),
    ("heute Morgen von 9 bis 11", at(27, 9), at(27, 11, minute=1)),
    ("heute Morgen zwischen 8 und 10", at(27, 8), at(27, 10, minute=1)),
])
def test_a_clock_range_in_the_part_of_the_day(text, start, end):
    assert read("de", text) == (start, end, "")


def test_a_range_of_compounds():
    assert read("de", "von Freitagabend bis Sonntagabend") == (
        at(30, 18), at(3, 0, 7), "")


def test_sonnabend_is_the_whole_saturday():
    assert read("de", "Sonnabend") == (at(1, 0, 7), at(2, 0, 7), "")


@pytest.mark.parametrize("text", ["der Montagabendfilm", "das Freitagabendspiel"])
def test_a_longer_compound_is_no_day(text):
    assert extract_timespan(text, "de", ANCHOR) is None


@pytest.mark.parametrize("text,weekday,hour", [
    ("jeden Freitagabend um 8", 4, 20), ("freitagabends um 8", 4, 20),
    ("samstagmorgens um 9", 5, 9),
])
def test_the_weekly_rule(text, weekday, hour):
    rule = extract_recurrence(text, "de", ANCHOR).recurrence
    assert (rule.freq, rule.byday, rule.byhour) == (
        "WEEKLY", ((None, weekday),), (hour,))


@pytest.mark.parametrize("text,start,end,left", [
    ("heute Morgen", at(27, 5), at(27, 10), ""),
    ("gestern Morgen", at(26, 5), at(26, 10), ""),
    ("heute Morgen um halb sechs", at(27, 5, minute=30), at(27, 5, minute=31), ""),
    ("gestern Morgen um 9", at(26, 9), at(26, 9, minute=1), ""),
    ("vorgestern Morgen", at(25, 5), at(25, 10), ""),
    ("am Freitag Morgen", at(30, 5), at(30, 10), ""),
    ("morgen", at(28, 0), at(29, 0), ""),
    # a list of days keeps its first day
    ("heute morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
    ("heute, morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
])
def test_morgen_is_the_morning_after_a_day_and_tomorrow_alone(text, start, end, left):
    assert read("de", text) == (start, end, left)
