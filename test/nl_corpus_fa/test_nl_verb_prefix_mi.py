# -*- coding: utf-8 -*-
"""Persian "می" is May only where the verb prefix cannot stand.

"می" is May (Wiktionary, s.v. "می", Persian, etymology 2) and the prefix of
the continuous verb (Dehkhoda, s.v. "می"), written apart from its verb: the
OVOS utterance normalizer turns "می‌کشد" into "می کشد".  The prefix always
leads a verb, so a lone "می" is the month only after the month noun "ماه", at
the end of the text, or before a relative marker, "سال" (year), "until" or
"and".  A day or a year beside it always makes it the month.

Every date is worked out by hand from the anchor, Tuesday 2017-06-27 13:04.
The next May is May 2018 and the last May is May 2017.  Tomorrow is
2017-06-28 and the next Monday is 2017-07-03.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

from ._corpus import ANCHOR, LANG

MAY_2018 = (datetime(2018, 5, 1), datetime(2018, 6, 1))

VERB = [
    "این فیلم طول می کشد",
    "می خوام برم",
    "می خواهم بدانم الان رطوبت هوا چند درصد است",
    "این سرمای شدید هوا ادامه پیدا می کند",
    "بیرون باد می وزد یا هوا آرام است",
    "تا می توانی",
    "در می آورد",
]

MONTH = [
    ("می", MAY_2018),
    ("ماه می", MAY_2018),
    ("در ماه می به سفر می روم", MAY_2018),
    ("می آینده", MAY_2018),
    ("می سال آینده", MAY_2018),
    ("می گذشته", (datetime(2017, 5, 1), datetime(2017, 6, 1))),
    ("۵ می ۲۰۲۰", (datetime(2020, 5, 5), datetime(2020, 5, 6))),
    ("دهم می", (datetime(2018, 5, 10), datetime(2018, 5, 11))),
]


def _bounds(found):
    return found.span.start.datetime(), found.span.end.datetime()


@pytest.mark.parametrize("text", VERB)
def test_verb_prefix_names_no_month(text):
    assert extract_timespan(text, LANG, ANCHOR) is None
    assert extract_timespans(text, LANG, anchor=ANCHOR) == []


@pytest.mark.parametrize("text,bounds", MONTH)
def test_month_word_is_may(text, bounds):
    assert _bounds(extract_timespan(text, LANG, ANCHOR)) == bounds
    assert [_bounds(m) for m in extract_timespans(text, LANG, anchor=ANCHOR)] \
        == [bounds]


@pytest.mark.parametrize("text,day,word", [
    ("می خواهم بدانم هوای فردا قرار است چطور باشد", datetime(2017, 6, 28),
     "فردا"),
    ("دمای هوا صبح دوشنبه چند درجه می شود", datetime(2017, 7, 3), "دوشنبه"),
])
def test_the_date_beside_the_verb_prefix_wins(text, day, word):
    found = extract_timespan(text, LANG, ANCHOR)
    assert found.span.start.datetime().date() == day.date()
    assert word not in found.remainder.split()
    assert "می" in found.remainder.split()
    mentions = extract_timespans(text, LANG, anchor=ANCHOR)
    assert [m.span.start.datetime().date() for m in mentions] == [day.date()]


def test_until_may_at_the_end_is_may():
    found = extract_timespan("تا می", LANG, ANCHOR)
    assert _bounds(found) == (ANCHOR, datetime(2018, 6, 1))


def test_may_before_until_opens_a_range():
    found = extract_timespan("از می تا ژوئن", LANG, ANCHOR)
    assert found.span.start.datetime().month == 5
    assert found.span.end.datetime().month == 7
    assert found.remainder == ""
