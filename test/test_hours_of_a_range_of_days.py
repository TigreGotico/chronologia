"""A range of days with a range of hours: "monday to friday from 9 to 5".

The span is the whole days and the hours stay in the remainder.  The values are
worked out by hand from Sunday 22 November 2026: that Monday is the 23rd and
the Friday the 27th.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)
WEEK = (datetime(2026, 11, 23), datetime(2026, 11, 28))
JUNE = (datetime(2027, 6, 5), datetime(2027, 6, 10))


def _read(text, lang="en"):
    got = extract_timespan(text, lang, ANCHOR)
    return (got.span.start_datetime, got.span.end_datetime), got.remainder


@pytest.mark.parametrize("lang,text,days,hours", [
    ("en", "monday to friday from 9 am to 5 pm", WEEK, "from 9 am to 5 pm"),
    ("en", "monday to friday from 9 to 5", WEEK, "from 9 to 5"),
    ("en", "monday to friday between 9 and 5", WEEK, "between 9 and 5"),
    ("en", "monday to friday, from 9 am to 5 pm", WEEK, "from 9 am to 5 pm"),
    ("en", "monday to friday from noon to 5 pm", WEEK, "from noon to 5 pm"),
    ("en", "open monday to friday from 9 to 5", WEEK, "open from 9 to 5"),
    ("en", "monday to friday next week from 9 to 5", WEEK, "from 9 to 5"),
    ("en", "monday to friday from 9 am to 5 pm, saturday from 10 am to 2 pm",
     WEEK, "from 9 am to 5 pm, saturday from 10 am to 2 pm"),
    ("en", "june 5 to june 9 from 9 am to 5 pm", JUNE, "from 9 am to 5 pm"),
    ("en", "from 5 to 9 june from 9 to 5", JUNE, "from 9 to 5"),
    ("en", "january to march from 9 am to 5 pm",
     (datetime(2027, 1, 1), datetime(2027, 4, 1)), "from 9 am to 5 pm"),
    ("es", "del 5 al 9 de junio de 9 a 17", JUNE, "de 9 a 17"),
    ("ca", "de dilluns a divendres de 9 a 17", WEEK, "de 9 a 17"),
    ("gl", "de luns a venres das 9 ás 17", WEEK, "das 9 ás 17"),
    ("pt", "de 5 a 9 de junho das 9 às 17", JUNE, "das 9 às 17"),
    ("it", "dal 5 al 9 giugno dalle 9 alle 17", JUNE, "dalle 9 alle 17"),
    ("de", "vom 5. bis 9. juni von 9 bis 17 uhr", JUNE, "von 9 bis 17 uhr"),
    ("de", "montag bis freitag zwischen 9 und 17 uhr", WEEK,
     "zwischen 9 und 17 uhr"),
    ("sv", "måndag till fredag från 9 till 17", WEEK, "från 9 till 17"),
    ("pl", "od poniedziałku do piątku od 9 do 17", WEEK, "od 9 do 17"),
    ("ru", "с понедельника по пятницу с 9 до 17", WEEK, "с 9 до 17"),
    ("ro", "luni până vineri de la 9 la 17", WEEK, "de la 9 la 17"),
])
def test_the_hours_stay_in_the_remainder(lang, text, days, hours):
    assert _read(text, lang) == (days, hours)


@pytest.mark.parametrize("text,start,end,rest", [
    # one clock ends the range
    ("from june 5 to june 9 at 9 am",
     datetime(2027, 6, 5), datetime(2027, 6, 9, 9, 1), ""),
    # one day has its hours
    ("monday from 9 to 5 and friday from 10 to 4",
     datetime(2026, 11, 23, 9), datetime(2026, 11, 23, 17, 1),
     "and friday from 10 to 4"),
    ("tuesday from 9 to 5",
     datetime(2026, 11, 24, 9), datetime(2026, 11, 24, 17, 1), ""),
])
def test_hours_of_one_day(text, start, end, rest):
    assert _read(text) == ((start, end), rest)


@pytest.mark.xfail(strict=True, reason="#2190")
@pytest.mark.parametrize("text,days,rest", [
    ("from 9 to 5 monday to friday", WEEK, "from 9 to 5"),
    ("this week from 9 to 5",
     (datetime(2026, 11, 16), datetime(2026, 11, 23)), "from 9 to 5"),
])
def test_days_that_are_no_range_before_the_hours(text, days, rest):
    assert _read(text) == (days, rest)
