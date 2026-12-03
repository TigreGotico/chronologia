"""Strict xfails for known reading defects.

Each expected value comes from the issue text, not from the library output.
"""
from datetime import date, datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _span(text, lang):
    result = extract_timespan(text, lang=lang, anchor=ANCHOR)
    return None if result is None else result.span


@pytest.mark.xfail(strict=True, reason="#1333 'I woke at 3 last night' reads 03:00 the next day, not the night before")
def test_en_last_night_with_small_hour_reads_the_night_that_ended_this_morning():
    span = _span("I woke at 3 last night", "en")
    assert span is not None
    assert span.start == datetime(2017, 6, 27, 3, 0)


@pytest.mark.xfail(strict=True, reason="#1560 it 'da' before 'tennis' opens a range to 18:00")
def test_it_da_in_noun_phrase_is_not_a_range_start():
    span = _span("Ho prenotato il campo da tennis per oggi alle sei del pomeriggio", "it")
    assert span is not None
    assert span.start == datetime(2017, 6, 27, 18, 0)


@pytest.mark.xfail(strict=True, reason="#1713 fr 'quatre heures et quart de l'après-midi' reads the whole day")
def test_fr_quarter_past_four_in_the_afternoon():
    span = _span("ce jour à quatre heures et quart de l'après-midi", "fr")
    assert span is not None
    assert span.start == datetime(2017, 6, 27, 16, 15)


@pytest.mark.xfail(strict=True, reason="#1714 en 'twenty to nine in the evening' reads a range, not 20:40")
def test_en_twenty_to_nine_in_the_evening_is_2040():
    span = _span("twenty to nine in the evening", "en")
    assert span is not None
    assert span.start == datetime(2017, 6, 27, 20, 40)


@pytest.mark.xfail(strict=True, reason="#1715 en 'to' in 'go to the beach' joins a day word and a clock into a range")
def test_en_day_word_and_clock_across_to_are_not_a_range():
    span = _span("tomorrow we go to the beach at 10", "en")
    assert span is not None
    assert span.start == datetime(2017, 6, 28, 10, 0)


@pytest.mark.xfail(strict=True, reason="#1532 hi 'कल' with a perfective past verb reads today, not yesterday")
def test_hi_kal_with_past_verb_is_yesterday_evening():
    span = _span("कल शाम मैंने खाना खाया", "hi")
    assert span is not None
    assert span.start.date() == date(2017, 6, 26)
    assert span.start.hour >= 12


@pytest.mark.xfail(strict=True, reason="#1716 hi 'कल सुबह जाना है' reads today's morning, not tomorrow's")
def test_hi_kal_with_infinitive_and_hai_is_tomorrow_morning():
    span = _span("कल सुबह जाना है", "hi")
    assert span is not None
    assert span.start.date() == date(2017, 6, 28)
    assert span.start.hour < 12


@pytest.mark.xfail(strict=True, reason="#1717 de 'heute Nacht um 12 Uhr' reads midnight that has passed")
def test_de_tonight_at_noon_clock_is_next_midnight():
    span = _span("heute Nacht um 12 Uhr", "de")
    assert span is not None
    assert span.start == datetime(2017, 6, 28, 0, 0)


@pytest.mark.xfail(strict=True, reason="#1718 en modal 'may' reads May; expected no date")
def test_en_modal_may_is_not_a_date():
    assert _span("I may go there", "en") is None


@pytest.mark.xfail(strict=True, reason="#1718 en verb 'march' reads March; expected no date")
def test_en_verb_march_is_not_a_date():
    assert _span("march forward", "en") is None


@pytest.mark.xfail(strict=True, reason="#1718 en greeting 'good morning' reads 06:00-12:00; expected no date")
def test_en_good_morning_is_not_a_date():
    assert _span("good morning", "en") is None
