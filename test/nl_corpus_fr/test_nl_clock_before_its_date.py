"""A French clock before a date that opens with its article: "à 18h le 6 juin".

The values are worked out by hand from Monday 1 June 2026: 6 June is the
Saturday of that week.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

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


@pytest.mark.parametrize("text,day,rest", [
    ("une réunion de 2h le 5 juin", _june(5), "une réunion de 2h"),
    ("réunion pendant 2h le 5 juin", _june(5), "réunion pendant 2h"),
    ("réunion pendant 2h30 le 5 juin", _june(5), "réunion pendant 2h30"),
    ("une conférence de 1h30 le 10 juin", _june(10), "une conférence de 1h30"),
    ("un vol de 9h30 le 6 juin", _june(6), "un vol de 9h30"),
    ("le trajet dure 3h le 5 juin", _june(5), "le trajet dure 3h"),
    ("marathon en 3h le 5 juin", _june(5), "marathon en 3h"),
    ("Cours: 2h le 9 juin", _june(9), "Cours: 2h"),
    ("j'ai travaillé 8h le 5 mai", datetime(2027, 5, 5), "j'ai travaillé 8h"),
    ("j'ai dormi 8h30 le 5 mai", datetime(2027, 5, 5), "j'ai dormi 8h30"),
])
def test_a_length_is_no_clock_of_the_date_after_it(text, day, rest):
    assert _read(text) == (day, day + timedelta(days=1), rest)


def test_a_length_before_a_date_and_its_clock():
    assert _read("un cours de 2h le 9 juin à 14h") == (
        _june(9, 14), _june(9, 14, 1), "un cours de 2h")


@pytest.mark.parametrize("text,start,end,rest", [
    ("9h le 5 juin", _june(5, 9), _june(5, 9, 1), ""),
    ("réunion entre 9h et 11h le 5 juin", _june(5, 9), _june(5, 11, 1),
     "réunion"),
    ("après 9h le 5 juin", _june(5), _june(6), "après 9h"),
    ("à 9h le 5 juin pendant deux heures", _june(5, 9), _june(5, 11), ""),
    pytest.param("à 9h le 5 juin pendant 2h", _june(5, 9), _june(5, 11), "",
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
    ("cours : 2h le 9 juin à 14h", _june(9, 14), _june(9, 14, 1), "cours : 2h"),
    pytest.param("2h le 9 juin à 14h", _june(9, 14), _june(9, 14, 1), "2h",
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
    pytest.param("8h de travail le 5 mai", datetime(2027, 5, 5),
                 datetime(2027, 5, 6), "8h de travail",
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
])
def test_a_clock_at_the_start_of_its_text(text, start, end, rest):
    assert _read(text) == (start, end, rest)


@pytest.mark.parametrize("text,second", [
    ("ouvert de 9h le 5 juin à 18h le 7 juin", 7),
    ("ouvert de 9h30 le 5 juin à 18h30 le 7 juin", 7),
    ("absent le 5 juin à 18h le 7 juin", 7),
    ("départ le 5 juin, à 18h le 7 juin", 7),
])
def test_a_clock_between_two_dates_joins_none(text, second):
    got = extract_timespans(text, "fr", ANCHOR)
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] == [
        (_june(5), _june(6)), (_june(second), _june(second + 1))]


@pytest.mark.parametrize("text,start,end", [
    ("de 9h le 5 juin à 11h le 6 juin", _june(5, 9), _june(6, 11, 1)),
    ("de 9h30 le 5 juin à 11h30 le 6 juin", _june(5, 9, 30), _june(6, 11, 31)),
])
def test_a_range_between_two_dates_with_clocks(text, start, end):
    got = extract_timespans(text, "fr", ANCHOR)
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] == [
        (start, end)]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#2147")
@pytest.mark.parametrize("text,first", [
    ("absent demain à 18h le 7 juin", 2),
    ("appelle-moi demain, à 18h le 7 juin je pars", 2),
    ("absent aujourd'hui à 18h le 7 juin", 1),
    ("absent après-demain à 18h le 7 juin", 3),
])
def test_a_clock_between_a_relative_day_and_a_date(text, first):
    got = extract_timespans(text, "fr", ANCHOR)
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] == [
        (_june(first), _june(first + 1)), (_june(7), _june(8))]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#2147")
@pytest.mark.parametrize("text,start", [
    ("absent ce matin à 18h le 7 juin", _june(1, 4)),
    ("fermé demain 9h à 18h le 7 juin", _june(2, 9)),
])
def test_the_first_time_before_a_clock_and_a_date(text, start):
    got = extract_timespan(text, "fr", ANCHOR)
    assert got is not None and got.span.start_datetime == start


def test_a_range_of_two_dates_with_clocks():
    assert _read("de 9h le 5 juin à 11h le 6 juin") == (
        _june(5, 9), _june(6, 11, 1), "")


def test_the_clock_of_the_date_before_it_stays():
    assert _read("le 5 juin à 18h les 2 enfants partent") == (
        _june(5, 18), _june(5, 18, 1), "les 2 enfants partent")


@pytest.mark.xfail(strict=True, reason="#2112")
def test_a_range_before_a_weekday_and_its_date():
    assert _read("réunion de 9h à 18h le lundi 8 juin") == (
        _june(8, 9), _june(8, 18, 1), "réunion")


def test_two_bare_hours_leave_the_day_whole():
    assert _read("de 9 à 18 le 6 juin") == (_june(6), _june(7), "de 9 à 18")
