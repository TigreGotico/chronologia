"""The international "am" and "pm" stand behind a clock in digits, and make no clock of two bare
numbers. Said on Wednesday 15 September 2027 at 09:00."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2027, 9, 15, 9)


@pytest.mark.parametrize("lang, day", [("pl", "jutro"), ("sv", "imorgon"), ("pt", "amanhã"),
                                       ("ru", "завтра")])
@pytest.mark.parametrize("clock, hour", [("9:30 am", 9), ("9:30 pm", 21)])
def test_the_half_of_a_clock_in_digits(lang, day, clock, hour):
    span, rest = extract_timespan(f"{day} {clock}", lang, ANCHOR)[:2]
    assert (span.start_datetime, rest) == (datetime(2027, 9, 16, hour, 30), "")


@pytest.mark.parametrize("lang, text", [("pl", "jutro o 9 pm"), ("ru", "завтра в 9 pm"),
                                        ("de", "morgen um 9 pm")])
def test_the_half_of_a_bare_hour(lang, text):
    span, rest = extract_timespan(text, lang, ANCHOR)[:2]
    assert (span.start_datetime, rest) == (datetime(2027, 9, 16, 21), "")


@pytest.mark.parametrize("lang, text", [
    ("pl", "przeczytaj od 10 do 12 stron"),
    ("pl", "potrzebuję od 10 do 12 jajek"),
])
def test_two_bare_numbers_are_a_count(lang, text):
    assert extract_timespans(text, lang, ANCHOR) == []
