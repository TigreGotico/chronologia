"""Rows of #1345, #1382, #1509, #1571, #1591, #1592, #1630, #1839,
#1912 and #1914.  Each expected value is arithmetic on the anchor.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

TUE = datetime(2017, 6, 27, 13, 4)
WED = datetime(2026, 12, 9, 10, 0)


def _start(text, lang, anchor=TUE):
    got = extract_timespan(text, lang, anchor)
    return got and got.span.start.datetime()


@pytest.mark.parametrize("text, lang", [
    ("कल से दो हफ़्ते पहले", "hi"), ("परसों से दो दिन बाद", "hi"),
    ("কাল থেকে দুই দিন পরে", "bn"),
    ("পরশু থেকে দুই দিন পরে", "bn"), ("काल सूं दो दिन पछै", "mwr"),
])
def test_offset_with_an_unknown_base(text, lang):
    assert extract_timespan(text, lang, TUE) is None


@pytest.mark.parametrize("text", ["दो दिन बाद", "आज से दो दिन बाद"])
def test_offset_with_a_known_base(text):
    assert _start(text, "hi").date() == datetime(2017, 6, 29).date()


def test_bn_ghanta_spelling():
    assert extract_duration("দুই ঘন্টা", "bn").duration == timedelta(hours=2)


@pytest.mark.parametrize("text, hour, minute", [
    ("ساعت بیست و دو و چهل و پنج دقیقه", 22, 45),
    ("ساعت ده و پانزده دقیقه", 22, 15),
    ("ساعت ۲۲ و ۴۵ دقیقه", 22, 45),
])
def test_fa_clock_minutes(text, hour, minute):
    got = extract_timespan(text, "fa", TUE)
    assert got.span.start.datetime() == TUE.replace(hour=hour, minute=minute)
    assert got.remainder == ""


@pytest.mark.parametrize("text, start", [
    ("klokken 12 i aftes", datetime(2017, 6, 27, 0, 0)),
    ("klokken 24 i aftes", datetime(2017, 6, 27, 0, 0)),
    ("klokken 12 i aften", datetime(2017, 6, 28, 0, 0)),
    ("klokken 24 i aften", datetime(2017, 6, 28, 0, 0)),
])
def test_da_twelve_in_the_evening(text, start):
    assert _start(text, "da") == start


@pytest.mark.parametrize("text, hour, minute", [
    ("arton minuter över åtta på morgonen", 8, 18),
    ("klockan tre minuter i sex", 17, 57),
])
def test_sv_counted_minutes(text, hour, minute):
    got = _start(text, "sv")
    assert (got.hour, got.minute) == (hour, minute)


@pytest.mark.parametrize("text, hour, minute", [
    ("kvarter over fem", 5, 15), ("et kvarter over fem", 5, 15),
    ("kvarter i elleve", 10, 45),
])
def test_da_kvarter_on_the_clock(text, hour, minute):
    got = _start(text, "da", datetime(2026, 12, 9, 0, 5))
    assert got == datetime(2026, 12, 9, hour, minute)


@pytest.mark.parametrize("text, start", [
    ("om ein halvtime", WED + timedelta(minutes=30)),
    ("om eit kvarter", WED + timedelta(minutes=15)),
    ("om eit døgn", WED + timedelta(hours=24)),
    ("i morgon tidleg", datetime(2026, 12, 10, 6, 0)),
    ("i dag tidleg", datetime(2026, 12, 9, 6, 0)),
])
def test_nn_length_words_and_early_morning(text, start):
    assert _start(text, "nn", WED) == start


@pytest.mark.parametrize("text", [
    "دو شب پیش", "سه شب پیش", "سه روز و سه شب",
])
def test_fa_a_count_of_nights_is_no_clock(text):
    assert extract_timespan(text, "fa", TUE) is None


@pytest.mark.parametrize("text, hour", [
    ("ساعت دو شب", 2), ("هشت شب", 20), ("ساعت هشت شب پیش او رفتم", 20),
])
def test_fa_the_night_clock_stays(text, hour):
    assert _start(text, "fa").hour == hour


def test_mwr_feminine_genitive_before_a_day_part():
    got = extract_timespan("पछलै सुकरवार री सांझ", "mwr", TUE)
    assert got.span.start.datetime() == datetime(2017, 6, 23, 18, 0)
    assert extract_timespan("इकतीस री रात", "mwr", TUE) is None


@pytest.mark.parametrize("text", [
    "tre minuter i sex grader", "koka i fem minuter i två omgångar",
])
def test_sv_bare_minute_count_is_no_clock(text):
    assert extract_timespan(text, "sv", TUE) is None


@pytest.mark.parametrize("text", ["সোয়া দুই ঘণ্টা", "সাড়ে দুই ঘণ্টা"])
def test_bn_fraction_before_the_count(text):
    got = extract_duration(text, "bn")
    minutes = 135 if text.startswith("সোয়া") else 150
    assert got.duration == timedelta(minutes=minutes)
    assert got.remainder == ""
