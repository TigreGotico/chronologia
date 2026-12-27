# -*- coding: utf-8 -*-
"""ru/uk "from" words that also say "with" (#2218).

"с"/"со" (ru) and "з"/"із"/"зі" (uk) open a range only in front of a time
expression.  In front of a person they mean "with" and leave the clock range
alone; the long forms are consumed in front of a date.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)  # a Tuesday


def _span(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None, text
    return found


@pytest.mark.parametrize("lang,text,expected", [
    ("ru", "созвон с Петей завтра в 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
    ("ru", "созвон со Светой завтра в 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
    ("ru", "встреча со Светой в пятницу в 10 до 12",
     (AstroDate(2017, 6, 30, 10, 0), AstroDate(2017, 6, 30, 12, 1))),
    ("uk", "дзвінок із Олегом завтра о 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
])
def test_with_a_person_opens_no_range(lang, text, expected):
    found = _span(text, lang)
    assert (found.span.start, found.span.end) == expected


def test_long_from_form_is_consumed_before_a_date():
    found = _span("отпуск со среды по пятницу", "ru")
    assert found.span.start == AstroDate(2017, 6, 28)
    assert found.span.end == AstroDate(2017, 7, 1)  # end of Friday 30 June
    assert found.remainder == "отпуск"


@pytest.mark.parametrize("lang,text,expected", [
    ("ru", "каждый день с четверга", AstroDate(2017, 6, 29)),
    ("uk", "кожного дня з середи", AstroDate(2017, 6, 28)),
])
def test_every_day_from_a_weekday_starts_on_that_weekday(lang, text, expected):
    found = _span(text, lang)
    assert found.span.start == expected


@pytest.mark.parametrize("lang,text", [
    ("ru", "каждый день со среды в 9 утра"),
    ("uk", "кожного дня із середи о 9 ранку"),
])
def test_every_day_with_long_from_and_clock_keeps_clock(lang, text):
    found = _span(text, lang)
    assert found.span.start == AstroDate(2017, 6, 28, 9, 0)
    assert found.span.end == AstroDate(2017, 6, 28, 9, 1)


def test_with_person_and_later_from_range_uses_the_time_preposition():
    found = _span("отпуск со Светой с 5 по 10 июля", "ru")
    assert found.span.start == AstroDate(2017, 7, 5)
    assert found.span.end == AstroDate(2017, 7, 11)
