"""'this day' (fr "ce jour") takes a later clock like "today" does (#1713).

Anchor Tuesday 2017-06-27 13:04.  Each expected value is the clock time worked
out by hand: a bare hour with no am/pm that is already past today rolls to the
next occurrence, 3 -> 15:00.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _start(text, lang):
    result = extract_timespan(text, lang=lang, anchor=ANCHOR)
    return result.span.start.hour, result.span.start.minute, result.span.end.hour, result.remainder


@pytest.mark.parametrize("text,lang,hour,minute", [
    ("Rendez-vous chez le coiffeur ce jour à quatre heures et quart de l'après-midi, ne l'oublie pas.", "fr", 16, 15),
    ("ce jour à 15h", "fr", 15, 0),
    ("ce jour à quatre heures et quart", "fr", 16, 15),
    ("neste dia às 15h", "pt", 15, 0),
    ("este día a las 3", "es", 15, 0),
    ("questo giorno alle 15", "it", 15, 0),
    ("an diesem Tag um 15 Uhr", "de", 15, 0),
])
def test_this_day_takes_the_clock(text, lang, hour, minute):
    got = extract_timespan(text, lang=lang, anchor=ANCHOR).span
    assert (got.start.year, got.start.month, got.start.day) == (2017, 6, 27)
    assert (got.start.hour, got.start.minute) == (hour, minute)
    assert (got.end.hour, got.end.minute) == (hour, minute + 1)


@pytest.mark.parametrize("text,lang", [
    ("ce jour", "fr"),
    ("ce jour-là à 15h", "fr"),
    ("ce jour là à 15h", "fr"),
])
def test_this_day_alone_or_with_distal_particle_stays_the_day(text, lang):
    got = extract_timespan(text, lang=lang, anchor=ANCHOR).span
    assert (got.start.day, got.start.hour, got.end.day, got.end.hour) == (27, 0, 28, 0)


def test_the_clock_beside_this_week_is_the_next_one():
    # as en "at 10 this week": the clock of today is in the week
    got = extract_timespan("cette semaine à 15h", lang="fr", anchor=ANCHOR)
    assert got.span.start.datetime() == datetime(2017, 6, 27, 15)
    assert got.remainder == "cette semaine"
