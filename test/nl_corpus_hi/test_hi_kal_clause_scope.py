"""कल takes its tense from a verb in its own clause; a greeting is no date.

Issue chronologia#1541.  A comma, a danda or a clause conjunction (कि, लेकिन)
ends the clause of कल, so the verb after it does not place कल.  A perfective
such as आया or गया does not place कल either: it is also conditional ("अगर
कल वह आया तो"), habitual ("आया करेगा") and presumptive ("हो गया होगा").
"नया साल मुबारक" (Happy New Year) is a greeting and names no date.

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
    ("कल वह आया था, आज वह जाएगा", YESTERDAY),
    ("कल वह आया था। आज वह जाएगा", YESTERDAY),
    ("कल, वह यहाँ था", YESTERDAY),
    ("कल आना, वह आया था", TOMORROW),
    ("कल आना लेकिन वह गया", TOMORROW),
    ("कल से वह आया करेगा", TOMORROW),
    ("कल तक काम हो गया होगा", TOMORROW),
    ("मुझे कल की बैठक के लिए अभी से तैयारी शुरू कर देनी चाहिए, वरना बॉस "
     "फिर नाराज़ हो जाएँगे।", TOMORROW),
])
def test_kal_tense_stays_in_its_clause(text, expected):
    assert start(text) == expected


@pytest.mark.parametrize("text", [
    "अगर कल वह आया तो मुझे बताना",
    "कल वह आया तो बताना",
    "कल आओ, उसने कहा",
    "कल मिलना, मैंने कहा",
    "कल जाना, वह गया",
])
def test_kal_without_a_listed_verb_in_its_clause_is_refused(text):
    assert parse(text, ANCHOR) is None


@pytest.mark.xfail(strict=True, reason="chronologia#1541: कहा is not in the "
                   "past list, because the perfective is also conditional")
def test_kal_with_said_that_is_yesterday():
    assert start("कल मैंने कहा कि वह आएगा") == YESTERDAY


def test_kal_with_two_tenses_in_one_clause_is_refused():
    assert parse("कल आना था", ANCHOR) is None


# मुबारक is an interjection of congratulation: McGregor, The Oxford
# Hindi-English Dictionary (1993), p. 823, "interj. blessings!
# congratulations!" (Papers: mcgregor-ohed-mc_mubarak.html); Platts, A
# Dictionary of Urdu, Classical Hindi, and English (1884), p. 988, "intj.
# congratulations" (Papers: platts-dsal-pl_mubarak.html).
@pytest.mark.parametrize("text", [
    "नया साल मुबारक", "नए साल मुबारक", "क्रिसमस मुबारक"])
def test_greeting_is_no_date(text):
    assert parse(text, ANCHOR) is None


def test_holiday_with_a_postposition_is_still_a_date():
    assert start("नए साल पर मिलेंगे") == datetime(2027, 1, 1)
