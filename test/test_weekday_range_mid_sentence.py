# -*- coding: utf-8 -*-
"""A weekday range led by a Romance particle lead ("de", "del") in the middle
of a sentence reads as the whole range, as it does at the start of the
utterance.

Gold is calendar arithmetic from the anchor (a Tuesday): the next week starts
on the Monday after the anchor, and a span ends at midnight after its last day.
"""
from datetime import date, datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
NEXT_MONDAY = ANCHOR.date() + timedelta(days=7 - ANCHOR.weekday())
MON, TUE, WED, THU, FRI, SAT, SUN = range(7)


def days(first, last):
    """[start, end) of NEXT_MONDAY's week from weekday ``first`` to ``last``."""
    return NEXT_MONDAY + timedelta(days=first), NEXT_MONDAY + timedelta(days=last + 1)


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None, text
    s, e = got.span.start, got.span.end
    return date(s.year, s.month, s.day), date(e.year, e.month, e.day), got.remainder


@pytest.mark.parametrize("lang,text,first,last,rest", [
    ("pt-PT", "a feira abre de segunda a quinta-feira da próxima semana", MON, THU, "a feira abre"),
    ("pt-PT", "o curso decorre de terça a sexta da próxima semana", TUE, FRI, "o curso decorre"),
    ("pt-BR", "a feira vai acontecer de segunda a quarta da semana que vem", MON, WED, "a feira vai acontecer"),
    ("pt-BR", "a exposição fica aberta de quinta a domingo da semana que vem", THU, SUN, "a exposição fica aberta"),
    ("es", "el taller se celebrará del jueves al viernes de la semana que viene", THU, FRI, "el taller se celebrará"),
    ("es", "la feria abre de lunes a jueves de la próxima semana", MON, THU, "la feria abre"),
    ("gl", "a feira abre de luns a xoves da próxima semana", MON, THU, "a feira abre"),
])
def test_mid_sentence_weekday_range(lang, text, first, last, rest):
    s, e, rem = read(text, lang)
    assert (s, e) == days(first, last)
    assert rem == rest


def test_habit_range_keeps_the_upcoming_week():
    # no week scope: the coming Monday to Friday, as at utterance start
    assert read("eu trabalho de segunda a sexta", "pt-PT") == (
        date(2017, 7, 3), date(2017, 7, 8), "eu trabalho")


def test_ordinal_segunda_does_not_read():
    assert extract_timespan("a segunda maior cidade de Portugal fica a norte", "pt-PT", ANCHOR) is None


def test_weekday_then_clock_preposition_is_not_a_range():
    # "a" before a non-weekday is the clock preposition: the afternoon of Monday
    got = extract_timespan("a reunião de segunda a meio da tarde", "pt-PT", ANCHOR).span
    assert (got.start.datetime(), got.end.datetime()) == (
        datetime(2017, 7, 3, 12), datetime(2017, 7, 3, 19))


@pytest.mark.parametrize("lang,text,rest", [
    ("nl", "het loopt volgende week van donderdag tot vrijdag", "het loopt volgende"),
    ("de", "es läuft nächste Woche von Donnerstag bis Freitag", "es läuft nächste"),
])
def test_week_phrase_before_an_unled_connector_stays_in_the_range(lang, text, rest):
    # "tot"/"bis" need no lead: the week phrase before "van"/"von" scopes the range
    s, e, rem = read(text, lang)
    assert (s, e) == days(THU, FRI)
    assert rem == rest


def test_date_before_the_lead_keeps_its_own_reading():
    # from Friday 30 January 2026, last week starts on Monday 19 January
    got = extract_timespan("la semaine dernière de lundi à vendredi", "fr", datetime(2026, 1, 30, 10, 0))
    s = got.span.start
    assert date(s.year, s.month, s.day) == date(2026, 1, 19)


def test_no_weekday_range_across_a_sentence_break():
    got = extract_timespan("le soir. De samedi à dimanche", "fr", datetime(2026, 11, 26, 10, 0))
    s, e = got.span.start, got.span.end
    assert (s.day, s.hour, e.day, e.hour) == (26, 18, 27, 0)
    assert got.remainder == "De samedi à dimanche"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/1010")
@pytest.mark.parametrize("lang,text,rest", [
    ("es", "avíseme de lunes a viernes por la mañana sobre las 7", "avíseme de lunes a viernes"),
    ("gl", "avísame de luns a venres pola mañá sobre as 7", "avísame de luns a venres"),
    ("pt-PT", "avise-me de segunda a sexta de manhã às 7", "avise-me de segunda a sexta"),
])
def test_a_clock_after_the_range_keeps_the_clock(lang, text, rest):
    # the next morning at 7 after the anchor (Tuesday 13:04)
    got = extract_timespan(text, lang, ANCHOR)
    s = got.span.start
    assert (s.year, s.month, s.day, s.hour, s.minute) == (2017, 6, 28, 7, 0)
    assert got.remainder == rest
