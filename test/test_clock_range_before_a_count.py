"""A range of clocks in front of a counted day lies on that day.

The anchor is Monday 2026-06-01: the Fridays after it are 5, 12 and 19 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def bounds(found):
    return [(m.span.start.datetime(), m.span.end.datetime()) for m in found]


def day(month, n, first=0, last=None):
    if last is None:
        return datetime(2026, month, n), datetime(2026, month, n + 1)
    return datetime(2026, month, n, first), datetime(2026, month, n, last, 1)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,span", [
    ("en", "from 9 am to 11 am 3 fridays from now", day(6, 19, 9, 11)),
    ("en", "3 fridays from now from 9 am to 11 am", day(6, 19, 9, 11)),
    ("en", "from 9 am to 11 am 3 fridays ago", day(5, 15, 9, 11)),
    ("en", "a meeting from 1 pm to 2 pm two mondays from now", day(6, 15, 13, 14)),
    ("en", "lunch from 12 pm to 2 pm the friday after next", day(6, 12, 12, 14)),
    ("en", "from 9:00 to 11:00 3 fridays from now", day(6, 19, 9, 11)),
    ("en", "from 9 am to 11 am next friday", day(6, 5, 9, 11)),
    ("en", "from 9 am to 11 am the weekend after next", day(6, 20, 9, 11)),
])
def test_the_range_lies_on_the_counted_day(lang, text, span, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert bounds([extract_timespan(text, lang, anchor)]) == [span]
    assert bounds(extract_timespans(text, lang, anchor)) == [span]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,clock", [
    ("en", "the friday after next at 5 pm", day(6, 12, 17, 17)),
    ("en", "at 5 pm the friday after next", day(6, 12, 17, 17)),
    ("de", "der freitag nach dem nächsten um 17 uhr", day(6, 12, 17, 17)),
])
def test_a_clock_joins_the_friday_after_next(lang, text, clock, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert bounds([extract_timespan(text, lang, anchor)]) == [clock]
    assert bounds(extract_timespans(text, lang, anchor)) == [clock]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,quarter", [
    ("en", "the friday after next quarter", 7),
    ("en", "the weekend after next quarter", 7),
    ("en", "the weekend before last quarter", 1),
    ("es", "el viernes después del próximo trimestre", 7),
])
def test_a_quarter_behind_the_idiom_is_a_mention(lang, text, quarter, hour):
    mentions = bounds(extract_timespans(text, lang, datetime(2026, 6, 1, hour)))
    assert len(mentions) == 2
    assert (datetime(2026, quarter, 1), datetime(2026, quarter + 3, 1)) in mentions


@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("lang,text,span,rest", [
    ("en", "june 5 from 9 am to 11 am 2026", day(6, 5, 9, 11), ""),
    ("en", "the 5th of june from 9 to 11 am 2026", day(6, 5, 9, 11), ""),
    ("en", "friday from 9 to 11 am 2026", day(6, 5, 9, 11), ""),
    ("en", "tomorrow from 9 to 11 am 2026", day(6, 2, 9, 11), ""),
    ("en", "tomorrow from 9 am to 5 pm 2000 people came", day(6, 2, 9, 17),
     "2000 people came"),
    ("en", "tomorrow between 9 am and 11 am 1500 cars passed", day(6, 2, 9, 11),
     "cars passed"),
    ("en", "tomorrow from 9 am to 5 pm 500 people came", day(6, 2, 9, 17),
     "500 people came"),
    ("es", "el 5 de junio de 9 am a 11 am 2026", day(6, 5, 9, 11), ""),
    ("es", "mañana de 9 am a 3 pm 2000 personas", day(6, 2, 9, 15), "2000 personas"),
    ("it", "il 5 giugno dalle 9 di mattina alle 3 di pomeriggio 2026", day(6, 5, 9, 15), ""),
    ("pl", "5 czerwca od 9 rano do 6 wieczorem 2026", day(6, 5, 9, 18), ""),
    ("de", "von 9 uhr bis 17 uhr im juli", day(7, 1, 9, 17), ""),
])
def test_a_year_or_a_large_count_behind_the_range_is_no_day(lang, text, span, rest, hour):
    anchor = datetime(2026, 6, 1, hour)
    found = extract_timespan(text, lang, anchor)
    assert bounds([found]) == [span]
    assert found.remainder == rest
    assert bounds(extract_timespans(text, lang, anchor)) == [span]


@pytest.mark.parametrize("lang,text,span", [
    ("en", "from 9 am to 5 pm 2000 people came", day(6, 1, 9, 17)),
    ("en", "between 9 am and 11 am 1500 cars passed", day(6, 1, 9, 11)),
    ("de", "von 9 uhr morgens bis 3 uhr nachmittags 2000 besucher", day(6, 1, 9, 15)),
])
def test_a_large_count_leaves_the_range_on_today(lang, text, span):
    assert bounds([extract_timespan(text, lang, datetime(2026, 6, 1, 8))]) == [span]


@pytest.mark.parametrize("text,date", [
    ("from 7 pm 30 to 9 pm on the 5th", (6, 5)),
    ("from 7 pm 30 to 9 pm christmas day", (12, 25)),
])
def test_minutes_behind_pm_are_no_count(text, date):
    span = extract_timespan(text, "en", datetime(2026, 6, 1, 9)).span
    assert (span.start.month, span.start.day) == (span.end.month, span.end.day) == date
