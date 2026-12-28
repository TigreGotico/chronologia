"""Romanian "după-amiaza" behind an hour is "pm", and the article "o" and an
ordinal in front of a part of the day are no hour."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)  # of Tuesday 27 June 2017


def read(text, hour):
    got = extract_timespan(text, "ro", datetime(2017, 6, 27, hour))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end,rest", [
    ("între opt dimineața și cinci după amiaza azi",
     (6, 27, 8), (6, 27, 17, 1), ""),
    ("evenimente care au loc între opt dimineața și cinci după amiază azi",
     (6, 27, 8), (6, 27, 17, 1), "evenimente care au loc"),
    ("de la 9 dimineața până la 5 după-amiaza mâine",
     (6, 28, 9), (6, 28, 17, 1), ""),
    ("la 3 după-amiaza în fiecare vineri", (6, 30, 15), (6, 30, 15, 1), ""),
    ("la 5 după-amiaza pe 3 iulie", (7, 3, 17), (7, 3, 17, 1), ""),
    ("vineri 5 după-amiaza", (6, 30, 17), (6, 30, 17, 1), ""),
    ("mâine la cinci dupa amiaza", (6, 28, 17), (6, 28, 17, 1), ""),
    # one o'clock is "unu"
    ("mâine la unu după-amiaza", (6, 28, 13), (6, 28, 13, 1), ""),
    ("mâine la ora unu după-amiaza", (6, 28, 13), (6, 28, 13, 1), ""),
    # a cardinal with no diacritics, beside the ordinal "a doua"
    ("maine la doua dupa-amiaza", (6, 28, 14), (6, 28, 14, 1), ""),
])
def test_the_hour_is_after_noon(text, start, end, rest, hour):
    assert read(text, hour) == (
        datetime(2017, *start), datetime(2017, *end), rest)


def test_until_an_hour_after_noon():
    assert read("până la 5 după-amiaza", 14) == (
        datetime(2017, 6, 27, 14), datetime(2017, 6, 27, 17, 1), "")


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end,rest", [
    ("o seara libera", 18, 22, "o libera"),
    ("o seară liberă", 18, 22, "o liberă"),
    ("prima seara", 18, 22, "prima"),
    ("a doua seara", 18, 22, "a doua"),
    ("a treia seara", 18, 22, "a treia"),
    ("a cincea seara din festival", 18, 22, "a cincea din festival"),
    ("a șasea seara", 18, 22, "a șasea"),
    ("a 2-a seara", 18, 22, "a 2"),
    ("a 2-a după-amiază", 12, 18, "a 2"),
    ("vreau o după-amiază liberă", 12, 18, "vreau o liberă"),
    ("vreau o dupa-amiaza libera", 12, 18, "vreau o libera"),
    ("prima după-amiază", 12, 18, "prima"),
    ("prima dupa-amiaza", 12, 18, "prima"),
    ("a doua după-amiază", 12, 18, "a doua"),
    ("a doua dupa-amiaza", 12, 18, "a doua"),
    ("a unsprezecea după-amiază", 12, 18, "a unsprezecea"),
    ("a unsprezecea dupa-amiaza", 12, 18, "a unsprezecea"),
    ("a douăsprezecea după-amiază", 12, 18, "a douăsprezecea"),
    ("a douasprezecea dupa-amiaza", 12, 18, "a douasprezecea"),
    # a count
    ("cinci zile după-amiaza", 12, 18, "cinci zile"),
])
def test_an_article_and_an_ordinal_are_no_hour(text, start, end, rest, hour):
    band = datetime(2017, 6, 27, start), datetime(2017, 6, 27, end)
    assert read(text, hour) == (*band, rest)
    assert [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, "ro", datetime(2017, 6, 27, hour))
            ] == [band]


@pytest.mark.parametrize("text,start,end", [
    ("mâine după-amiaza", (28, 12), (28, 18)),
    ("mâine după-amiaza de la 2 la 4", (28, 14), (28, 16, 1)),
    ("mâine la 8 seara", (28, 20), (28, 20, 1)),
])
def test_other_clocks_stay(text, start, end):
    assert read(text, 9) == (
        datetime(2017, 6, *start), datetime(2017, 6, *end), "")
