# -*- coding: utf-8 -*-
"""it: "tre quarti" in a length, behind a digit hour, and beside a platform.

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
    # the unit of the quarters stands behind them
    ("un'ora e tre quarti d'ora", 1.75, ""),
    ("un giorno e tre quarti d'ora", 24.75, ""),
    ("due settimane e tre quarti d'ora", 336.75, ""),
    ("due giorni e tre quarti d'ora di viaggio", 48.75, "di viaggio"),
    # a share of a noun
    ("dura un'ora, e tre quarti dei presenti vanno via", 1, None),
    ("dopo due ore e tre quarti della squadra è fuori", 2, None),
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


@pytest.mark.parametrize("text,start,minutes", [
    ("riunione alle nove e tre quarti di due ore", (27, 21, 45), 120),
    ("riunione domani alle nove e tre quarti di due ore", (28, 9, 45), 120),
    ("lezione domani alle dieci e tre quarti di 90 minuti", (28, 10, 45), 90),
    ("lezione domani alle dieci e tre quarti di 40 minuti", (28, 10, 45), 40),
    ("riunione domani alle 9 e 3 quarti di due ore", (28, 9, 45), 120),
    ("riunione domani alle nove e tre quarti di un'ora e tre quarti",
     (28, 9, 45), 105),
])
def test_the_fraction_of_the_clock_before_a_length(text, start, minutes):
    event = extract_event(text, "it", ANCHOR)
    begin = datetime(2017, 6, *start)
    assert event.span.start_datetime == begin
    assert event.span.end_datetime == begin + timedelta(minutes=minutes)
    assert extract_duration(text, "it").duration == timedelta(minutes=minutes)


@pytest.mark.parametrize("anchor_hour,day,hour", [
    (9, 27, 9), (14, 27, 21), (22, 28, 9)])
@pytest.mark.parametrize("clock,minute", [
    ("alle 9", 0), ("alle nove e tre quarti", 45), ("alle 9 e 3 quarti", 45)])
def test_the_clock_beside_a_platform(clock, minute, anchor_hour, day, hour):
    now = datetime(2017, 6, 27, anchor_hour)
    start = datetime(2017, 6, day, hour, minute)
    text = f"il treno parte dal binario 3 {clock}"
    assert extract_timespan(text, "it", now).span.start_datetime == start
    assert extract_event(text, "it", now).span.start_datetime == start
    assert [m.span.start_datetime
            for m in extract_timespans(text, "it", now)] == [start]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2625")
@pytest.mark.parametrize("text", [
    # J. K. Rowling, Harry Potter e la pietra filosofale, the title of chapter 6
    "il binario nove e tre quarti",
    "al binario 9 e tre quarti",
])
def test_a_platform_is_no_time(text):
    assert extract_timespans(text, "it", ANCHOR) == []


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
    ("un'ora e un quarto d'ora", 1.25, ""),
    ("alle otto e tre quarti d'ora dopo", 0.75, "alle otto e dopo"),
])
def test_length_that_names_its_unit_again(text, hours, rest):
    found = extract_duration(text, "it")
    assert found is not None
    assert found.duration == timedelta(hours=hours)
    assert found.remainder == rest
