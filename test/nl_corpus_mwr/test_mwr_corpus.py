"""Marwari (mwr) corpus.

Gold comes from ``datetime`` arithmetic on the anchor, never from the parser.
Every surface is cited in the ``.voc`` file that ships it.  काल and परसूं name
a day in either direction (issue #1484), so the bare forms are refused.
numtag reads the spelled numbers.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)  # a Tuesday


def start(text):
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s = r.span.start
    return datetime(s.year, s.month, s.day, s.hour, s.minute)




@pytest.mark.parametrize("text", [
    "काल", "परसूं", "परसू",
    "थोडा दिनां में ई पीजारी बरसां बढ़ हुयग्यौ",  # Bahal 1964, no number
    "ओ वो ही आदमी है जको काल मिलियो हो",  # Swami Narottamdas, two-way काल
    "म्हारी दादीसा मेळा सूं चूड़्यां लेय'र आई",
    "ब्याव में लुगायां मंगळ गीत गावै",
    "म्हारी भूआ काल सांझ गाँव सूं आवैली",  # काल before a day part
    "नयै साल रै दिन दिनूगै मंदिर जासी",  # रै before a day part
    "म्हारो भाई क्रिसमस रै तीन दिन पछै गांव पूगसी",  # counts from a noun
    "नयै साल सूं तीन दिन पछै म्हारी भाण रो ब्याव है",
])
def test_refuses(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="बजे waits on the native answer, #1484 Q6")
def test_digit_hour_with_baje_waits_on_a_source():
    assert start("4 बजे") == ANCHOR.replace(hour=16, minute=0)


# री is the feminine genitive (Lalas, Rājasthānī Sabad Kos 4-1, p. 4182,
# s.v. री, विभ.—की). A day part or a count after "<day> री" belongs to that
# day, so it gives the same outcome as after रै.
@pytest.mark.parametrize("text", [
    "इकतीस री रात",
    "इकतीस रै रात",
    "इण बार इकतीस री रात आपणै गांव जासां",
    "पछलै सनीचर री सांझ म्हे गोठ करी",
    "म्हारो भाई क्रिसमस री तीन दिन पछै गांव पूगसी",
])
def test_day_part_after_ri_attaches_to_its_day(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None


@pytest.mark.parametrize("text", ["पछलै सुकरवार री सांझ", "पछलै सुकरवार रै सांझ"])
def test_weekday_before_ri_reads_its_day(text):
    # Friday before the Tuesday anchor; सांझ is 18:00-21:00, as with नै.
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s, e = r.span.start, r.span.end
    assert (s.year, s.month, s.day, s.hour, s.minute) == (2017, 6, 23, 18, 0)
    assert (e.year, e.month, e.day, e.hour, e.minute) == (2017, 6, 23, 21, 0)


def test_date_before_ri_still_reads():
    assert start("इकतीस दिसंबर री रात") == datetime(2017, 12, 31)


# पछै "after" (Swami Narottamdas §270): a month before it opens an offset,
# so the month alone is not the date.
@pytest.mark.parametrize("text", [
    "नवंबर पछै",
    "नवंबर पछै आवण वाळी इकतीस री रात",
    "इण सियाळै नवंबर पछै आवण वाळी इकतीस री रात नै छत माथै गीत गावांला",
])
def test_month_before_pachhai_refuses(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None


# The next November after a June anchor starts on 2017-11-01.
@pytest.mark.parametrize("text", ["नवंबर", "नवंबर में", "नवंबर री इकतीस"])
def test_month_without_pachhai_still_reads(text):
    assert start(text) == datetime(2017, 11, 1)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="'the 31st that comes after November' has no reader "
                          "and no saved source for आवण वाळी, #1592")
def test_day_after_month_reads():
    assert start("नवंबर पछै आवण वाळी इकतीस री रात") == datetime(2017, 12, 31)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="a clock in a named city's time (रै टैम सूं) "
                          "reads in the anchor zone")
def test_city_time_frame_refuses():
    assert extract_timespan("मीटिंग टोक्यो रै टैम सूं दिनूगै आठ वज्या होसी",
                            "mwr", ANCHOR) is None
