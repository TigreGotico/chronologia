"""कल takes its tense from a verb in its own clause; a greeting is no date.

Issue chronologia#1541.  A comma, a danda or a clause conjunction (कि, लेकिन)
ends the clause of कल, so the verb after it does not place कल.  "नया साल
मुबारक" (Happy New Year) is a greeting and names no date.

The anchor is Friday 2026-11-27 10:00.  Yesterday is 26 November, tomorrow
is 28 November and the next New Year is 1 January 2027, counted by hand.
"""
from datetime import datetime

import pytest

from ._corpus import parse

ANCHOR = datetime(2026, 11, 27, 10, 0)
YESTERDAY = datetime(2026, 11, 26)
TOMORROW = datetime(2026, 11, 28)


def start(text):
    r = parse(text, ANCHOR)
    assert r is not None, f"{text!r} did not parse"
    return r[0].start.datetime()


@pytest.mark.parametrize("text,expected", [
    ("कल मैंने कहा कि वह आएगा", YESTERDAY),
    ("कल वह आया था, आज वह जाएगा", YESTERDAY),
    ("कल वह आया था। आज वह जाएगा", YESTERDAY),
    ("कल वह गया", YESTERDAY),
    ("कल आना, वह आया था", TOMORROW),
    ("कल आना लेकिन वह गया", TOMORROW),
])
def test_kal_tense_stays_in_its_clause(text, expected):
    assert start(text) == expected


def test_kal_with_two_tenses_in_one_clause_is_refused():
    assert parse("कल आना था", ANCHOR) is None


@pytest.mark.parametrize("text", [
    "नया साल मुबारक", "नए साल मुबारक", "क्रिसमस मुबारक"])
def test_greeting_is_no_date(text):
    assert parse(text, ANCHOR) is None


def test_holiday_with_a_postposition_is_still_a_date():
    assert start("नए साल पर मिलेंगे") == datetime(2027, 1, 1)
