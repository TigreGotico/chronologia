"""Two bare hours after "from", with a day beside them.

"Tomorrow from 9 to 5" is a working day in each language.  Alone or with any
other word beside them, the two numbers can be a count: pl "od 10 do 12 stron"
(10 to 12 pages).  A clock end takes in its minute.  The day is Monday 1 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

#: language, the range, tomorrow, on friday
FRAMES = [
    ("ar", "من {} إلى {}", "غدا", "يوم الجمعة"),
    ("fa", "از {} تا {}", "فردا", "جمعه"),
    ("ca", "de {} a {}", "demà", "divendres"),
    ("fr", "de {} à {}", "demain", "vendredi"),
    ("gl", "das {} ás {}", "mañá", "o venres"),
    ("oc", "de {} a {}", "deman", "divendres"),
    ("pl", "od {} do {}", "jutro", "w piątek"),
    ("pt", "das {} às {}", "amanhã", "na sexta-feira"),
    ("pt", "entre as {} e as {}", "amanhã", "na sexta-feira"),
    ("sl", "od {} do {}", "jutri", "v petek"),
    ("sq", "nga {} deri në {}", "nesër", "të premten"),
    ("sv", "från {} till {}", "imorgon", "på fredag"),
]


def read(lang, text, hour):
    found = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    return found and (found.span.start.datetime(), found.span.end.datetime(),
                      found.remainder)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("first,last,start,end", [
    (9, 5, 9, 17), (10, 2, 10, 14), (8, 3, 8, 15), (9, 12, 9, 12)])
@pytest.mark.parametrize("lang,span,tomorrow,friday", FRAMES,
                         ids=[f"{f[0]}-{f[1][:5]}" for f in FRAMES])
def test_with_a_day_it_is_in_the_working_day(
        lang, span, tomorrow, friday, first, last, start, end, hour):
    span = span.format(first, last)
    rows = [(f"{tomorrow} {span}", 2), (f"{span} {tomorrow}", 2),
            (f"{friday} {span}", 5), (f"{span} {friday}", 5)]
    if lang == "gl":
        del rows[1]     # "mañá" behind an hour is the morning
    for text, day in rows:
        assert read(lang, text, hour) == (
            datetime(2026, 6, day, start), datetime(2026, 6, day, end, 1),
            ""), text


@pytest.mark.parametrize("lang,span", [
    pytest.param(lang, span, marks=() if span.startswith("das") or lang == "fr"
                 else pytest.mark.xfail(strict=True, raises=AssertionError,
                                        reason="https://github.com/TigreGotico/chronologia/issues/2302"))
    for lang, span, _tomorrow, _friday in FRAMES])
def test_alone_it_is_the_next_working_day(lang, span):
    """The article of the hours in "das" is a sign of a clock.  French has "a. m." and "p. m."."""
    text = span.format(9, 5)
    for hour, day in ((8, 1), (14, 2), (22, 2)):
        assert read(lang, text, hour) == (
            datetime(2026, 6, day, 9), datetime(2026, 6, day, 17, 1), "")


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("pl", "od 10 do 12 stron"),
    ("pl", "strony od 10 do 12"),
    ("sv", "från 10 till 12 kilo"),
    ("sl", "od 10 do 12 strani"),
    ("ar", "من 10 إلى 12 كتابا"),
    ("pl", "od 10 do 12"),
    ("pl", "od 3 do 1"),
    ("sv", "från 10 till 12"),
    ("sl", "od 10 do 12"),
])
def test_a_count_is_no_clock(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert extract_timespan(text, lang, anchor) is None
    assert extract_timespans(text, lang, anchor) == []


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("pl", "jutro od 10 do 12 stron"),
    ("pl", "strony od 10 do 12 jutro"),
    ("sv", "imorgon från 10 till 12 kilo"),
    ("sl", "jutri od 10 do 12 strani"),
    ("ar", "غدا من 10 إلى 12 كتابا"),
])
def test_a_count_leaves_the_day(lang, text, hour):
    assert read(lang, text, hour)[:2] == (
        datetime(2026, 6, 2), datetime(2026, 6, 3))


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,first,last", [
    ("pl", "w przyszłym tygodniu od 9 do 5", (6, 8), (6, 15)),
    ("sv", "nästa vecka från 9 till 5", (6, 8), (6, 15)),
    ("sl", "naslednji teden od 9 do 5", (6, 8), (6, 15)),
    ("fa", "هفته آینده از 9 تا 5", (6, 6), (6, 13)),
    ("pl", "w przyszłym miesiącu od 9 do 5", (7, 1), (8, 1)),
    ("sv", "nästa månad från 9 till 5", (7, 1), (8, 1)),
    ("pl", "w lipcu od 9 do 5", (7, 1), (8, 1)),
    ("sl", "v juliju od 10 do 12", (7, 1), (8, 1)),
    ("pl", "latem od 9 do 5", (6, 1), (9, 1)),
    ("pl", "w weekend od 9 do 5", (6, 6), (6, 8)),
    # no hours of work, but a score
    ("pl", "jutro od 3 do 1", (6, 2), (6, 3)),
    ("sv", "imorgon från 3 till 1", (6, 2), (6, 3)),
    ("pl", "jutro od 12 do 12", (6, 2), (6, 3)),
])
def test_only_one_day_beside_the_hours_holds_them(
        lang, text, first, last, hour):
    span = datetime(2026, *first), datetime(2026, *last)
    assert read(lang, text, hour)[:2] == span
    assert [(m.span.start.datetime(), m.span.end.datetime()) for m in
            extract_timespans(text, lang, datetime(2026, 6, 1, hour))] == [span]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,day", [
    ("pl", "za 2 dni od 9 do 5", 3),
    ("pl", "za trzy dni od 10 do 12", 4),
    ("sv", "om två dagar från 9 till 5", 3),
    ("sl", "čez dva dni od 9 do 5", 3),
    ("fa", "دو روز دیگر از 9 تا 5", 3),
    ("sq", "pas dy ditësh nga 9 deri në 5", 3),
])
def test_24_hours_from_now_are_no_calendar_day(lang, text, day, hour):
    first = datetime(2026, 6, day, hour)
    assert read(lang, text, hour)[:2] == (first, first + timedelta(days=1))
    assert first in [m.span.start.datetime() for m in extract_timespans(
        text, lang, datetime(2026, 6, 1, hour))]
