"""The short Czech months "led", "dub", "srp" and "lis" are nouns behind "že".

The day is counted from Monday 2026-06-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def spans(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return ([(one.span.start.datetime(), one.span.end.datetime())] if one else [],
            [(m.span.start.datetime(), m.span.end.datetime())
             for m in extract_timespans(text, lang, anchor)])


def month(year, n):
    return datetime(year, n, 1), datetime(year + n // 12, n % 12 + 1, 1)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "zjistili, že led je už dost silný na bruslení",
    "vím, že dub je starý",
    "říká, že srp je tupý",
    "myslím, že lis nefunguje",
])
def test_the_noun_behind_that_is_no_month(text, hour):
    assert spans("cs", text, hour) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,span", [
    ("led", month(2027, 1)),
    ("dub 2027", month(2027, 4)),
    ("v měsíci led", month(2027, 1)),
    ("začátkem dub", month(2027, 4)),
    ("letošní dub", month(2027, 4)),
    ("celý led", month(2027, 1)),
    ("vím, že dub 2027 je volný", month(2027, 4)),
    ("vím, že v dubnu přijde", month(2027, 4)),
    ("vím, že 5. dub je volný", (datetime(2027, 4, 5), datetime(2027, 4, 6))),
    ("vím, že od led do bře prší", (month(2027, 1)[0], month(2027, 3)[1])),
])
def test_the_month_stays(text, span, hour):
    assert spans("cs", text, hour) == ([span], [span])


@pytest.mark.parametrize("text", ["dub nebo kvě", "vím, že dub a kvě jsou volné"])
def test_two_months_stay(text):
    one, mentions = spans("cs", text, 9)
    assert one == [month(2027, 4)]
    assert mentions == [month(2027, 4), month(2027, 5)]


@pytest.mark.parametrize("lang,text", [
    pytest.param(lang, text, marks=pytest.mark.xfail(strict=True, reason="#2286"))
    for lang, text in [
        ("cs", "starý dub"),
        ("cs", "led na chodníku"),
        ("cs", "lis na víno"),
        ("cs", "srp a kladivo"),
        ("sk", "jan príde neskoro"),
        ("hr", "pro i contra"),
    ]])
def test_the_word_with_no_cue(lang, text):
    assert spans(lang, text, 9) == ([], [])
