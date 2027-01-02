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
    ("pt", "de segunda-feira a sexta-feira em julho", JULY),
    pytest.param("en", "monday up to friday in july", JULY,
                 marks=pytest.mark.xfail(reason="#2264", strict=True)),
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


JUNE_1, JUNE_5, JUNE_8 = (datetime(2026, 6, d) for d in (1, 5, 8))
JULY_6, AUGUST = datetime(2026, 7, 6), datetime(2026, 8, 1)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,first,last", [
    # a weekday behind the month is a remark, not the end of the range
    ("en", "the road is closed from monday to july, except on sunday",
     JUNE_1, AUGUST),
    ("en", "from monday to july, closed on friday", JUNE_1, AUGUST),
    ("en", "i am away from friday to july, back on monday", JUNE_5, AUGUST),
    ("en", "from monday to next year, closed friday",
     JUNE_1, datetime(2028, 1, 1)),
    ("en", "from monday to the end of july, friday off", JUNE_1, AUGUST),
    ("es", "cerrado desde el lunes hasta julio, excepto el viernes",
     JUNE_1, AUGUST),
    ("de", "von montag bis juli, außer freitag", JUNE_1, AUGUST),
    ("fr", "de lundi à juillet, sauf le vendredi", JUNE_1, AUGUST),
    # the first day has words of its own
    ("en", "from monday 6 july to friday in july", JULY_6, AUGUST),
    ("en", "from monday, june 8 to friday in july", JUNE_8, AUGUST),
    ("en", "from next monday to friday in july", JUNE_8, AUGUST),
    ("en", "from monday the 1st to friday in july", JUNE_1, AUGUST),
    ("es", "del lunes 6 de julio al viernes en julio", JULY_6, AUGUST),
    ("de", "von montag dem 6. juli bis freitag im juli", JULY_6, AUGUST),
    # the last friday in july is the 31st
    ("en", "from monday to the last friday in july", JUNE_1, AUGUST),
    ("es", "desde el lunes hasta el último viernes de julio", JUNE_1, AUGUST),
    ("de", "von montag bis zum letzten freitag im juli", JUNE_1, AUGUST),
])
def test_only_two_bare_weekdays_take_the_month(lang, text, first, last, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour)).span
    assert (got.start.datetime(), got.end.datetime()) == (first, last)
