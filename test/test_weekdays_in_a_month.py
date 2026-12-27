"""A range of weekdays with a month behind it reads the month.

"monday to friday in july" names the working days of July.  No reading holds
several weeks of days, so the span is July, as for "weekdays in july".
The anchors are on Monday 1 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

JULY = (datetime(2026, 7, 1), datetime(2026, 8, 1))


def spans(text, lang, hour):
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return [(got.span.start.datetime(), got.span.end.datetime())
            for got in [one, *extract_timespans(text, lang, anchor)]]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,month", [
    ("en", "monday to friday in july", JULY),
    ("en", "from monday to friday in july", JULY),
    ("en", "monday through friday during july", JULY),
    ("en", "between monday and friday in july", JULY),
    ("en", "we work monday to friday in may",
     (datetime(2027, 5, 1), datetime(2027, 6, 1))),
    ("en", "monday to friday in july 2027",
     (datetime(2027, 7, 1), datetime(2027, 8, 1))),
    ("en", "monday to friday in june", (datetime(2026, 6, 1), datetime(2026, 7, 1))),
    ("sv", "måndag till fredag i juli", JULY),
    ("es", "de lunes a viernes en julio", JULY),
    ("pt", "de segunda a sexta em julho", JULY),
    ("fr", "du lundi au vendredi en juillet", JULY),
    ("fr", "le musée est ouvert du mardi au dimanche en août",
     (datetime(2026, 8, 1), datetime(2026, 9, 1))),
    ("it", "da lunedì a venerdì a luglio", JULY),
    ("de", "montag bis freitag im juli", JULY),
    ("nl", "van maandag tot vrijdag in juli", JULY),
    ("pl", "od poniedziałku do piątku w lipcu", JULY),
    ("cs", "od pondělí do pátku v červenci", JULY),
    ("ru", "с понедельника по пятницу в июле", JULY),
])
def test_the_days_lie_in_the_month_behind_them(lang, text, month, hour):
    assert spans(text, lang, hour) == [month, month]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,first,last", [
    # the month is the end of the range, or the end is one day
    ("from monday to july", datetime(2026, 6, 1), datetime(2026, 8, 1)),
    ("monday to the end of july", datetime(2026, 6, 1), datetime(2026, 8, 1)),
    ("from monday to friday july 10", datetime(2026, 6, 1), datetime(2026, 7, 11)),
    ("from monday june 8 to friday june 12",
     datetime(2026, 6, 8), datetime(2026, 6, 13)),
    ("monday to friday next week", datetime(2026, 6, 8), datetime(2026, 6, 13)),
    ("monday to friday", datetime(2026, 6, 1), datetime(2026, 6, 6)),
])
def test_other_ends_stay(text, first, last, hour):
    assert spans(text, "en", hour) == [(first, last)] * 2
