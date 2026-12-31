# -*- coding: utf-8 -*-
"""it: "tre quarti" in a length, behind a digit hour, and behind a number that
is no hour.

The sentences with a title come from Italian Wikisource.  "Verso le nove" is
"alle nove circa" (Treccani, Vocabolario, s.v. "verso").

Anchor: Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_duration, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

from ._corpus import ANCHOR, AstroDate, parse


@pytest.mark.parametrize("text,hours,rest", [
    ("un'ora e tre quarti", 1.75, ""),
    ("due ore e tre quarti", 2.75, ""),
    ("2 ore e 3 quarti", 2.75, ""),
    ("due e tre quarti ore", 2.75, ""),
    ("due ore e 3 quarti d'ora", 2.75, ""),
    ("tre quarti d'ora", 0.75, ""),
    ("3 quarti d'ora", 0.75, ""),
    ("il film dura due ore e tre quarti", 2.75, "il film dura"),
    ("timer di un'ora e tre quarti", 1.75, "timer"),
    # Guida illustrata di Montepiano e sue adiacenze
    ("Da Montepiano alla cima del Poggio delle Vecchiette occorre un’ora e "
     "tre quarti circa di cammino", 1.75, None),
    # Carlo Collodi, Occhi e nasi
    ("dopo un’ora e tre quarti, diventa atrabiliare", 1.75, None),
    # Lazzaro Spallanzani, Viaggi alle Due Sicilie
    ("dopo due ore e tre quarti di fuoco dileguossi", 2.75, None),
    # Crusca, consulenza 24272, quoting Zingarelli 2022
    ("è arrivato con tre quarti d’ora di ritardo", 0.75, None),
    # the other fractions
    ("un'ora e un quarto", 1.25, ""),
    ("un'ora e mezza", 1.5, ""),
])
def test_length(text, hours, rest):
    found = extract_duration(text, "it")
    assert found.duration == timedelta(hours=hours)
    if rest is not None:
        assert found.remainder == rest


@pytest.mark.parametrize("text,minutes", [
    ("riunione domani alle 9 di un'ora e tre quarti", 105),
    ("riunione di un'ora e tre quarti domani alle 9", 105),
    ("riunione domani alle 9 di 2 ore e 3 quarti", 165),
    ("riunione domani alle 9 per un'ora e tre quarti", 105),
    ("riunione domani alle 9 di tre quarti d'ora", 45),
])
def test_length_of_an_event(text, minutes):
    event = extract_event(text, "it", ANCHOR)
    start = datetime(2017, 6, 28, 9)
    assert event.summary == "riunione"
    assert event.duration == timedelta(minutes=minutes)
    assert event.span.start_datetime == start
    assert event.span.end_datetime == start + timedelta(minutes=minutes)


@pytest.mark.parametrize("anchor_hour,day,hour", [
    (9, 27, 9), (14, 27, 21), (22, 28, 9)])
@pytest.mark.parametrize("text,rest", [
    ("alle 9 e 3 quarti", ""),
    ("alle nove e 3 quarti", ""),
    ("verso le nove e tre quarti", "verso"),
    ("verso le 9 e tre quarti", "verso"),
    ("sono le nove e tre quarti", "sono"),
])
def test_quarter_to_ten(text, rest, anchor_hour, day, hour):
    found = extract_timespan(text, "it", datetime(2017, 6, 27, anchor_hour))
    assert found.span.start == AstroDate(2017, 6, day, hour, 45)
    assert found.remainder == rest


def test_rule_with_a_digit():
    rule, rest = extract_recurrence("ogni lunedì alle 9 e 3 quarti", "it", ANCHOR)
    assert rule.to_string() == "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9;BYMINUTE=45"
    assert rest == ""


@pytest.mark.parametrize("text", [
    # J. K. Rowling, Harry Potter e la pietra filosofale, the title of chapter 6
    "il binario nove e tre quarti",
    "al binario 9 e tre quarti",
    "binario nove e mezza",
    "il numero 9 e mezzo",
])
def test_a_named_number_is_no_time(text):
    assert parse(text) is None
    assert extract_timespans(text, "it", ANCHOR) == []


def test_the_clock_beside_a_platform():
    text = "il treno parte domani alle undici dal binario nove e tre quarti"
    assert [m.span.start for m in extract_timespans(text, "it", ANCHOR)] \
        == [AstroDate(2017, 6, 28, 11)]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/1967")
@pytest.mark.parametrize("text,start", [
    ("tra un'ora e tre quarti", (14, 49)),
    ("fra due ore e tre quarti", (15, 49)),
])
def test_offset_of_hours_and_a_fraction(text, start):
    found = parse(text)
    assert found.span.start == AstroDate(2017, 6, 27, *start)
    assert found.remainder == ""


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2622")
@pytest.mark.parametrize("text,hours,rest", [
    ("un'ora e tre quarti d'ora", 1.75, ""),
    ("un'ora e un quarto d'ora", 1.25, ""),
    ("alle otto e tre quarti d'ora dopo", 0.75, "alle otto e dopo"),
])
def test_length_that_names_its_unit_again(text, hours, rest):
    found = extract_duration(text, "it")
    assert found.duration == timedelta(hours=hours)
    assert found.remainder == rest
