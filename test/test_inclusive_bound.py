"""A bound of several words that includes its day: "until and including
friday", sv "till och med fredag".

Said on Tuesday 27 June 2017.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan


def read(text, lang, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 0))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("lang, text", [
    ("sv", "till och med fredag är butiken öppen från klockan 9 till "
           "klockan 18"),
    ("sv", "till och med 5 juli är butiken öppen från klockan 9 till "
           "klockan 18"),
    ("da", "til og med fredag er butikken åben fra klokken 9 til klokken 18"),
    ("nb", "til og med fredag er butikken åpen fra klokken 9 til klokken 18"),
    ("en", "until and including friday the shop is open from 9 am to 6 pm"),
    ("en", "up to and including friday the shop is open from 9 am to 6 pm"),
    ("en", "until at least friday the shop is open from 9 am to 6 pm"),
])
def test_the_range_is_not_on_the_last_day(lang, text):
    assert read(text, lang, 8)[:2] == (datetime(2017, 6, 27, 9),
                                       datetime(2017, 6, 27, 18, 1))


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text", [
    ("sv", "från måndag till och med fredag"),
    ("da", "fra mandag til og med fredag"),
    ("nb", "fra mandag til og med fredag"),
    ("de", "von Montag bis einschließlich Freitag"),
    ("en", "from monday up to and including friday"),
])
def test_the_last_day_is_in_the_range(lang, text, hour):
    assert read(text, lang, hour) == (datetime(2017, 7, 3),
                                      datetime(2017, 7, 8), "")


def test_from_now_through_the_last_day():
    assert read("till och med fredag", "sv", 14) \
        == (datetime(2017, 6, 27, 14), datetime(2017, 7, 1), "")
