# -*- coding: utf-8 -*-
"""Kabyle counted days, "last" and "the day after tomorrow", from the review of
native speaker @athmanemokraoui:
https://github.com/TigreGotico/chronologia/pull/1577#issuecomment-7648716622

Anchor Tuesday 2017-06-27 13:04.  Gold is calendar arithmetic from the anchor
with ``timedelta``.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

from ._corpus import ANCHOR, LANG

MIDNIGHT = ANCHOR.replace(hour=0, minute=0)
THIS_MONDAY = MIDNIGHT - timedelta(days=ANCHOR.weekday())
pending = pytest.mark.xfail(strict=True, raises=AssertionError,
                            reason="chronologia#1918")


def _start(text):
    r = extract_timespan(text, LANG, ANCHOR)
    return r and r.span.start.datetime()


@pending
@pytest.mark.parametrize("text,days", [
    # answer 1: "seld N wussan", "mbeɛd N wussan", "seld N n wussan"
    ("seld sin wussan", 2),
    ("seld kuz wussan", 4),
    ("Ad d-yas gma ɣer taddart seld tlata wussan.", 3),
    ("mbeɛd tlata wussan", 3),
    ("seld tlata n wussan", 3),
    # inferred from answer 1 with N = 1 (marker_future.voc)
    ("Ad d-yas seld yiwen wass.", 1),
    # answer 3: "N wussan ɣer deffir" is N days ago
    ("tlata wussan ɣer deffir", -3),
    ("sin n wussan ɣer deffir", -2),
])
def test_counted_days(text, days):
    assert _start(text) == ANCHOR + timedelta(days=days)


@pending
def test_counted_days_with_a_clock():
    assert _start("seld tlata wussan ɣef sebɛa n tmeddit") \
        == MIDNIGHT + timedelta(days=3, hours=19)


@pending
@pytest.mark.parametrize("text", ["seldazekka", "sellazekka"])
def test_day_after_tomorrow_in_one_word(text):
    # answer 2
    assert _start(text) == MIDNIGHT + timedelta(days=2)


@pending
@pytest.mark.parametrize("text", [
    # answer 2: "Not attested in normal Kabyle usage"
    "seld uzekka",
    "Ad nruḥ ɣer Tizi Wezzu seld uzekka",
    "seld uzekka ɣef sebɛa n tmeddit",
])
def test_seld_uzekka_is_no_day(text):
    assert _start(text) is None


@pending
@pytest.mark.parametrize("text,expected", [
    # answer 4: "yiɛeddan" is a misspelling of "iɛeddan"
    ("ddurt yiɛeddan", THIS_MONDAY - timedelta(days=7)),
    ("Laṛebɛa yiɛeddan", MIDNIGHT - timedelta(days=6)),
])
def test_misspelled_last(text, expected):
    assert _start(text) == expected


def test_seld_azekka_stays():
    assert _start("seld azekka") == MIDNIGHT + timedelta(days=2)


@pytest.mark.parametrize("text", ["i uzekka", "seg uzekka", "ar uzekka"])
def test_annexed_tomorrow_stays(text):
    # answer 2 names these three as the right use of "uzekka"
    assert _start(text) == MIDNIGHT + timedelta(days=1)


@pytest.mark.parametrize("noun,expected", [
    ("ddurt", THIS_MONDAY - timedelta(days=7)),
    ("ayyur", datetime(2017, 5, 1)),
    ("aseggas", datetime(2016, 1, 1)),
])
@pytest.mark.parametrize("last", ["iɛeddan", "yezrin"])
def test_last_is_invariable(noun, last, expected):
    # answer 4
    assert _start(f"{noun} {last}") == expected


@pytest.mark.parametrize("text", [
    # answer 3: "Bare deffir N wussan shouldn't be added as a future offset"
    "deffir tlata wussan",
    "Ad d-yas deffir yiwen wass.",
    # answer 3: N days after a mentioned event, which the text does not date
    "tlata wussan deffir-s",
    # "ɣer deffir" before a count is the adverb "back"
    "Yuɣal ɣer deffir sin wussan",
    # a preposition after a count does not govern it
    "sin wussan deg temdint",
    "Sin wussan seld ixf n useggas, ad nruḥ ɣer taddart.",
    # the answers give a count of days only
    "seld sin wayyuren",
    "sin wayyuren ɣer deffir",
    # "seld" is no cue that makes a homograph a date (lḥedd is also "limit")
    "seld lḥedd",
])
def test_no_reading(text):
    assert _start(text) is None


@pytest.mark.parametrize("text", [
    "Gma d nekk ad nesseɣ axxam n jeddi deg sebɛa wussan i d-yeqqimen i yennayer.",
    "deg sebɛa wussan i d-yeqqimen i yennayer",
    "seld sebɛa wussan i d-yeqqimen i yennayer",
])
def test_days_that_remain_until_yennayer_are_no_offset(text):
    # answer 5: "it refers to the 7-day period leading up to Yennayer, not a
    # +7 days offset".  The reader gives the month it can read.
    assert _start(text) == datetime(2018, 1, 1)
