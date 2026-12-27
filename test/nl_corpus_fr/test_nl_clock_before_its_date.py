"""A French clock before a date that opens with its article: "à 18h le 6 juin".

The values are worked out by hand from Monday 1 June 2026: 6 June is the
Saturday of that week.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(text):
    got = extract_timespan(text, "fr", ANCHOR)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("text,start,rest", [
    ("à 18h le 6 juin", _june(6, 18), ""),
    ("à 18 h 30 le 6 juin", _june(6, 18, 30), ""),
    ("réunion à 18h30 le 6 juin", _june(6, 18, 30), "réunion"),
    ("à dix-huit heures le six juin", _june(6, 18), ""),
    ("à 9 heures et demie le 6 juin", _june(6, 9, 30), ""),
    ("à 9 heures moins le quart le 6 juin", _june(6, 8, 45), ""),
    ("à 9 heures moins dix le 6 juin", _june(6, 8, 50), ""),
    ("à 18h le samedi 6 juin", _june(6, 18), ""),
    ("à 18h le 1er juillet", datetime(2026, 7, 1, 18), ""),
    ("à 18h le mardi", _june(2, 18), ""),
    ("à 18h le lundi", _june(1, 18), ""),
    ("le lundi à 18h", _june(1, 18), ""),
    ("le 6 juin à 18h", _june(6, 18), ""),
    ("à 20h du 5 juin", _june(5, 20), ""),
    ("à 9:30 le 6 juin", _june(6, 9, 30), ""),
    ("train à 9h le 5 juin, retour le 7 juin", _june(5, 9), "train retour le 7 juin"),
    ("rendez-vous à 9h le 5 juin ou lundi", _june(5, 9), "rendez-vous ou lundi"),
    ("rappelle-moi à 9h le 5 juin que marie arrive demain", _june(5, 9),
     "rappelle-moi que marie arrive demain"),
    ("train à 8h le 5 juin et retour à 18h le 7 juin", _june(5, 8),
     "train et retour à 18h le 7 juin"),
])
def test_a_clock_joins_the_date_after_it(text, start, rest):
    assert _read(text) == (start, start + timedelta(minutes=1), rest)


@pytest.mark.parametrize("text,start", [
    ("à 8h le matin", _june(1, 8)),
    ("à 3h de la nuit", _june(1, 3)),
    ("à 9h30 du matin", _june(1, 9, 30)),
    ("à 8 heures et quart du matin", _june(1, 8, 15)),
    ("à 8 heures dix du soir", _june(1, 20, 10)),
])
def test_an_article_before_a_part_of_the_day_stays_in_the_clock(text, start):
    assert _read(text) == (start, start + timedelta(minutes=1), "")


@pytest.mark.parametrize("text,start,end", [
    ("de 9h à 18h le 6 juin", _june(6, 9), _june(6, 18, 1)),
    ("de 9h30 à 18h30 le 6 juin", _june(6, 9, 30), _june(6, 18, 31)),
    ("entre 9h et 18h le 6 juin", _june(6, 9), _june(6, 18, 1)),
    ("du 5 juin 9h à 18h le 8 juin", _june(5, 9), _june(8, 18, 1)),
])
def test_a_range_ends_on_the_clock_before_its_date(text, start, end):
    assert _read(text) == (start, end, "")


@pytest.mark.parametrize("text,start,rest", [
    ("à 9h et le 6 juin à 10h", _june(1, 9), "et le 6 juin à 10h"),
    ("à midi et le 6 juin", _june(1, 12), "et le 6 juin"),
    ("à 18h les enfants mangent", _june(1, 18), "les enfants mangent"),
])
def test_the_article_after_a_clock_is_no_part_of_it(text, start, rest):
    # "et le 6" is no six minutes past
    assert _read(text) == (start, start + timedelta(minutes=1), rest)


@pytest.mark.xfail(strict=True, reason="#2112")
def test_a_range_before_a_weekday_and_its_date():
    assert _read("réunion de 9h à 18h le lundi 8 juin") == (
        _june(8, 9), _june(8, 18, 1), "réunion")


def test_two_bare_hours_leave_the_day_whole():
    assert _read("de 9 à 18 le 6 juin") == (_june(6), _june(7), "de 9 à 18")
