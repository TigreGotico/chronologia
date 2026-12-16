"""hi: a bare part of the day in a clause that ends in a finished event.

The reader keeps the reading and gives it ``Reason.HABITUAL``; a consumer that
refuses the reason gets no date.  A day word, a weekday, a month or a number
in the text, and a clause with no past verb, keep a reading with no reason.
Anchor 2017-06-27 13:04: a bare evening is 16:00 to 20:00 of that day.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan, extract_timespans

ANCHOR = datetime(2017, 6, 27, 13, 4)
EVENING = (datetime(2017, 6, 27, 16), datetime(2017, 6, 27, 20))
MORNING = (datetime(2017, 6, 27, 4), datetime(2017, 6, 27, 12))


def read(text, **kw):
    got = extract_timespan(text, "hi", ANCHOR, **kw)
    return got and (got.span.start, got.span.end)


# a bare part of the day with को or तक, a perfective of जाना ends the clause
PAST = [
    "लगातार बैठकों और फ़ाइलों के बीच कार्यदिवस इतना लंबा लगा कि शाम तक सबकी आँखें थक गईं।",
    "शाम को सब लोग घर चले गए।",
    "शाम को मेहमान चले गये।",
    "शाम को बच्ची सो गयी।",
    "शाम को दोनों बहनें हँस पड़ीं और घर चली गयीं।",
    "रात को बिजली चली गई।",
    "रात को सब लोग सो गए।",
    "शाम को हम सब थक गईं।",
]

# a conditional or temporal clause, a genitive or "for", a plan, a copula or
# a form of होना: the evening may be tonight, so no reason
NO_REASON = [
    "अगर शाम को बारिश हो गई, तो मैच रद्द होगा।",
    "अगर शाम को वह चला गया, तो मैं भी चला जाऊँगा।",
    "अगर शाम तक काम पूरा हो गया, तो हम फ़िल्म देखेंगे।",
    "जब शाम हो गई, तो हम निकलेंगे।",
    "यदि शाम को वह चला गया तो मैं रुकूँगा।",
    "शाम की मीटिंग कैंसल हो गई।",
    "शाम का प्रोग्राम रद्द हो गया।",
    "शाम की टिकट मिल गई।",
    "शाम का खाना बन गया।",
    "शाम के लिए सब तैयार हो गया।",
    "शाम के लिए टेबल बुक हो गया।",
    "शाम की मीटिंग तय हो गई।",
    "मीटिंग शाम को तय हो गई।",
    "शाम को बारिश हो गई।",
    "मुझे शाम को जाना था।",
    "शाम को मेरी मीटिंग थी।",
    "शाम को पार्टी थी।",
    "शाम को मिलना तय हुआ।",
    "शाम को आने का वादा हुआ।",
    "शाम को बाज़ार में बहुत भीड़ थी।",
    "शाम को वह बहुत थका हुआ था।",
    "शाम को बारिश हुई।",
]
NO_REASON_ANCHORS = [ANCHOR, datetime(2017, 6, 27, 7, 0)]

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


@pytest.mark.parametrize("text", PAST)
def test_extract_timespans_agrees(text):
    refuse = frozenset(Reason)
    assert extract_timespans(text, "hi", ANCHOR, refuse=refuse) == []
    assert extract_timespans(text, "hi", ANCHOR)[0].reasons == {Reason.HABITUAL}


@pytest.mark.parametrize("anchor", NO_REASON_ANCHORS)
@pytest.mark.parametrize("text", NO_REASON)
def test_no_reason(text, anchor):
    got = extract_timespan(text, "hi", anchor)
    assert got is not None
    assert got.reasons == frozenset()
    assert extract_timespan(text, "hi", anchor, refuse=frozenset(Reason)) is not None


# the part of the day has started at the anchor time: a past event fits it
STARTED = [
    ("सुबह की ठंडी हवा में सब बाहर निकल गए।", ANCHOR),
    ("सुबह को सब बाहर निकल गए।", ANCHOR),
    ("दोपहर को बच्चे खेलकर थक गए।", ANCHOR),
    ("शाम को सब लोग घर चले गए।", datetime(2017, 6, 27, 18, 30)),
    ("शाम को सब लोग घर चले गए।", datetime(2017, 6, 27, 22, 0)),
    ("रात को बिजली चली गई।", datetime(2017, 6, 27, 23, 0)),
    ("रात को बिजली चली गई।", datetime(2017, 6, 27, 2, 0)),
    ("रात हो गई, अब सो जाओ।", datetime(2017, 6, 27, 19, 30)),
]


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
    text = "शाम को सब लोग घर चले गए।"
    refuse = frozenset(Reason)
    assert extract_timespan(text, "hi", datetime(2017, 6, 27, 15, 59), refuse=refuse) is None
    assert extract_timespan(text, "hi", datetime(2017, 6, 27, 16, 0), refuse=refuse) is not None
