"""hi: a bare part of the day in a clause that ends in a finished event.

The reader keeps the reading and gives it ``Reason.HABITUAL``; a consumer that
refuses the reason gets no date.  A day word, a weekday, a month or a number
in the text, and a clause with no past verb, keep a reading with no reason.
Anchor 2017-06-27 13:04: a bare evening is 16:00 to 20:00 of that day.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
EVENING = (datetime(2017, 6, 27, 16), datetime(2017, 6, 27, 20))
MORNING = (datetime(2017, 6, 27, 4), datetime(2017, 6, 27, 12))


def read(text, **kw):
    got = extract_timespan(text, "hi", ANCHOR, **kw)
    return got and (got.span.start, got.span.end)


# a bare part of the day, a verb of a finished event ends the clause
PAST = [
    "लगातार बैठकों और फ़ाइलों के बीच कार्यदिवस इतना लंबा लगा कि शाम तक सबकी आँखें थक गईं।",
    "शाम को बारिश हो गई।",
    "शाम को सब लोग घर चले गए।",
    "शाम को मेहमान चले गये।",
    "शाम को बच्ची सो गयी।",
    "शाम को दोनों बहनें हँस पड़ीं और घर चली गयीं।",
    "शाम को बाज़ार में बहुत भीड़ थी।",
    "शाम को वह बहुत थका हुआ था।",
    "शाम को बारिश हुई।",
    "रात को बिजली चली गई।",
    "रात को सब लोग सो गए।",
]

# the part of the day has started at the anchor time: a past event fits it
STARTED = [
    ("सुबह की ठंडी हवा में सब बाहर निकल गए।", ANCHOR),
    ("दोपहर को बच्चे खेलकर थक गए।", ANCHOR),
    ("शाम को बारिश हो गई।", datetime(2017, 6, 27, 18, 30)),
    ("शाम को बारिश हो गई।", datetime(2017, 6, 27, 22, 0)),
    ("रात को बिजली चली गई।", datetime(2017, 6, 27, 23, 0)),
    ("रात को बिजली चली गई।", datetime(2017, 6, 27, 2, 0)),
]

# a day word, a number or no past verb: the reading stays, with no reason
KEEP = [
    ("शाम को मिलते हैं", EVENING),
    ("आज शाम को आइए", EVENING),
    ("शाम को आना", EVENING),
    ("शाम को आइएगा", EVENING),
    ("शाम को बारिश होगी।", EVENING),
    ("शाम को हम बाज़ार जाएँगे।", EVENING),
    ("शाम को फ़ोन करना।", EVENING),
    ("शाम को बारिश हो सकती है।", EVENING),
    ("शाम को क्या कर रहे हो?", EVENING),
    ("आज शाम को बारिश हो गई।", EVENING),
    ("आज शाम सब लोग घर चले गए।", EVENING),
    ("सुबह मिलते हैं", MORNING),
    ("सुबह उठकर टहलना।", MORNING),
]
KEEP_START = [
    ("शाम को पाँच बजे बैठक है", datetime(2017, 6, 27, 17)),
    ("शाम को पाँच बजे बारिश हो गई।", datetime(2017, 6, 27, 17)),
]


@pytest.mark.parametrize("text", PAST)
def test_past_clause_has_reason(text):
    got = extract_timespan(text, "hi", ANCHOR)
    assert got is not None
    assert got.reasons == {Reason.HABITUAL}


@pytest.mark.parametrize("text", PAST)
def test_past_clause_refused(text):
    assert extract_timespan(text, "hi", ANCHOR, refuse=frozenset(Reason)) is None


@pytest.mark.parametrize("text,span", KEEP)
def test_keeps_reading_without_reason(text, span):
    got = extract_timespan(text, "hi", ANCHOR, refuse=frozenset(Reason))
    assert got is not None and (got.span.start, got.span.end) == span
    assert got.reasons == frozenset()


@pytest.mark.parametrize("text,start", KEEP_START)
def test_dated_clause_keeps_reading(text, start):
    got = extract_timespan(text, "hi", ANCHOR, refuse=frozenset(Reason))
    assert got is not None and got.span.start == start


@pytest.mark.parametrize("text,anchor", STARTED)
def test_started_part_of_day_keeps_reading(text, anchor):
    got = extract_timespan(text, "hi", anchor, refuse=frozenset(Reason))
    assert got is not None and got.reasons == frozenset()


def test_evening_not_started_is_refused_before_it_starts_only():
    text = "शाम को बारिश हो गई।"
    refuse = frozenset(Reason)
    assert extract_timespan(text, "hi", datetime(2017, 6, 27, 15, 59), refuse=refuse) is None
    assert extract_timespan(text, "hi", datetime(2017, 6, 27, 16, 0), refuse=refuse) is not None
