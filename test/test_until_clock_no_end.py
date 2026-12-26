"""A clock with no day after "before" or "until" recurs with the rule: it never ends it.

Anchor: Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang,text,freq", [
    ("en", "every monday before 9 am", "WEEKLY"),
    ("en", "remind me every day before 9 am", "DAILY"),
    ("en", "every day until 5 pm", "DAILY"),
    ("en", "every wednesday at 8 am, before the shops open", "WEEKLY"),
    ("sq", "më kujto të shkoj në shtrat para orës një të natës çdo ditë", "DAILY"),
    ("sq", "çdo të hënë para orës 9 të mëngjesit", "WEEKLY"),
    ("sq", "çdo të mërkurë në orën tetë të mëngjesit, para se të hapen dyqanet", "WEEKLY"),
    ("es", "todos los miércoles a las ocho de la mañana, antes de que abran las tiendas", "WEEKLY"),
])
def test_a_clock_is_no_end(lang, text, freq):
    rec = extract_recurrence(text, lang, ANCHOR).recurrence
    assert (rec.freq, rec.until) == (freq, None)


@pytest.mark.parametrize("text", ["every wednesday at 8 am, before the shops open",
                                  "every wednesday at 8 am before the shops open"])
def test_the_clock_beside_the_clause_is_the_hour(text):
    assert extract_recurrence(text, "en", ANCHOR).recurrence.byhour == (8,)


@pytest.mark.parametrize("text,until", [
    ("every day until june 30 at 9", datetime(2017, 6, 30, 9)),
    ("every day before christmas", datetime(2017, 12, 25)),
    ("every day until 5 pm on 5 march", datetime(2018, 3, 5, 17)),
])
def test_a_clock_with_a_day_is_the_end(text, until):
    assert extract_recurrence(text, "en", ANCHOR).recurrence.until.datetime() == until
