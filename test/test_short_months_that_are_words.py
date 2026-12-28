"""A date word that is a common word needs a cue, in extract_timespans too.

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
    return (datetime(year, n, 1),
            datetime(year + 1, 1, 1) if n == 12 else datetime(year, n + 1, 1))


def day(*date):
    return datetime(*date), datetime(*date[:2], date[2] + 1)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("cs", "starý dub"),
    ("cs", "led na chodníku"),
    ("cs", "lis na víno"),
    ("cs", "srp a kladivo"),
    ("sk", "jan príde neskoro"),
    ("hr", "pro i contra"),
    ("de", "unser Nachbar August züchtet Tomaten"),
    ("ro", "nu mai avem nimic"),
])
def test_the_common_word_is_no_date(lang, text, hour):
    assert spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,span", [
    ("cs", "5. dub 2027", day(2027, 4, 5)),
    ("cs", "5 dub 2027", day(2027, 4, 5)),
    ("cs", "dub 2027", month(2027, 4)),
    ("cs", "led", month(2027, 1)),
    ("sk", "5. jan 2027", day(2027, 1, 5)),
    ("sk", "jan 2027", month(2027, 1)),
    ("hr", "5. pro 2026", day(2026, 12, 5)),
    ("hr", "pro 2026", month(2026, 12)),
    ("da", "maj måned er dejlig", month(2027, 5)),
    ("de", "der August war heiß", month(2026, 8)),
    ("ro", "luna mai este frumoasă", month(2027, 5)),
    ("cs", "od led do bře 2027", (month(2027, 1)[0], month(2027, 3)[1])),
    ("hr", "od stu do pro", (month(2026, 11)[0], month(2026, 12)[1])),
])
def test_the_month_with_a_cue_stays(lang, text, span, hour):
    assert spans(lang, text, hour) == ([span], [span])


@pytest.mark.parametrize("lang,text,first,second", [
    ("cs", "led-bře 2027", month(2027, 1), month(2027, 3)),
    ("sk", "jan a feb", month(2027, 1), month(2027, 2)),
    ("de", "August und September", month(2026, 8), month(2026, 9)),
    ("da", "maj og juni", month(2027, 5), month(2026, 6)),
])
def test_a_month_beside_a_month_stays(lang, text, first, second):
    assert spans(lang, text, 9) == ([first], [first, second])


@pytest.mark.parametrize("lang,text,first,second", [
    ("da", "vi ses maj eller juni", month(2027, 5), month(2026, 6)),
    ("ro", "concediu mai sau iunie", month(2027, 5), month(2026, 6)),
    ("de", "Urlaub August oder September", month(2026, 8), month(2026, 9)),
    ("sv", "vår och höst", (datetime(2026, 3, 1), datetime(2026, 6, 1)),
     (datetime(2026, 9, 1), datetime(2026, 12, 1))),
])
def test_two_dates_beside_each_other_stay_mentions(lang, text, first, second):
    assert spans(lang, text, 9)[1] == [first, second]
