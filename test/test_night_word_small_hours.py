# -*- coding: utf-8 -*-
"""A night word with an hour from 1 to 5 names the small hours (ruling 40).

Every expected instant is calendar arithmetic on the anchor, worked out by
hand: the anchor is Tuesday 27 June 2017, 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

TUE = datetime(2017, 6, 27, 13, 4)
SMALL_NIGHT = datetime(2017, 6, 27, 0, 30)
LATE_NIGHT = datetime(2017, 6, 27, 3, 30)

ORDERS = ["tonight at {h}", "at {h} tonight", "at {h} at night"]


def _start(text, lang="en", anchor=TUE):
    res = extract_timespan(text, lang=lang, anchor=anchor)
    assert res is not None, text
    return res.span.start.datetime(), res.remainder


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("h", [1, 2, 3, 4, 5])
def test_small_hours_are_after_the_coming_evening(order, h):
    assert _start(order.format(h=h)) == (datetime(2017, 6, 28, h), "")


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("h", [6, 7, 8, 9, 10, 11])
def test_hours_6_to_11_are_the_evening_hour(order, h):
    assert _start(order.format(h=h)) == (datetime(2017, 6, 27, h + 12), "")


@pytest.mark.parametrize("order", ORDERS)
def test_hour_12_is_midnight_at_the_end_of_the_evening(order):
    assert _start(order.format(h=12)) == (datetime(2017, 6, 28, 0), "")


def test_fronted_night_word_reads_the_small_hour():
    assert _start("tonight I sleep at 3") == (
        datetime(2017, 6, 28, 3), "I sleep")


def test_minutes_follow_the_small_hour():
    assert _start("tonight at 2:30") == (datetime(2017, 6, 28, 2, 30), "")


@pytest.mark.parametrize("text, expected", [
    ("at 2 tomorrow night", datetime(2017, 6, 29, 2)),
    ("tomorrow night at 2", datetime(2017, 6, 29, 2)),
    ("tomorrow night we leave at 2", datetime(2017, 6, 29, 2)),
    ("at 12 tomorrow night", datetime(2017, 6, 29, 0)),
    ("tomorrow night at 9", datetime(2017, 6, 28, 21)),
    ("at 2 friday night", datetime(2017, 7, 1, 2)),
    ("friday night at 2", datetime(2017, 7, 1, 2)),
    ("at 12 on friday night", datetime(2017, 7, 1, 0)),
])
def test_day_word_names_the_night_that_starts_on_its_evening(text, expected):
    assert _start(text)[0] == expected


@pytest.mark.parametrize("anchor, expected", [
    (SMALL_NIGHT, datetime(2017, 6, 27, 2)),
    (LATE_NIGHT, datetime(2017, 6, 28, 2)),
])
def test_running_night_keeps_a_small_hour_that_is_still_ahead(anchor, expected):
    assert _start("tonight at 2", anchor=anchor)[0] == expected


@pytest.mark.parametrize("lang, text, expected", [
    ("de", "heute Nacht um 2", datetime(2017, 6, 28, 2)),
    ("de", "heute Nacht um 12 Uhr", datetime(2017, 6, 28, 0)),
    ("fr", "cette nuit à 2 heures", datetime(2017, 6, 28, 2)),
    ("nl", "vannacht om 2 uur", datetime(2017, 6, 28, 2)),
    ("pt", "esta madrugada às 3", datetime(2017, 6, 28, 3)),
    ("fr", "ce soir à 9 heures", datetime(2017, 6, 27, 21)),
])
def test_other_locales_follow_the_same_rule(lang, text, expected):
    assert _start(text, lang)[0] == expected


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "tomorrow at 2 at night", datetime(2017, 6, 28, 2)),
    ("de", "heute um Viertel nach zwei in der Nacht", datetime(2017, 6, 27, 2, 15)),
    ("it", "oggi alle due e mezza di notte", datetime(2017, 6, 27, 2, 30)),
])
def test_a_clock_between_the_day_and_the_night_word_stays_on_the_day(
        lang, text, expected):
    assert _start(text, lang)[0] == expected
