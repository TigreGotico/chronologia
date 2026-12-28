"""An end bound "until the end of <month>" in a recurrence is the next such month.

Anchor: Sunday 2026-11-22 09:00, so the next end of August is in 2027.  The last
Monday of August 2027 is the 30th; any UNTIL from that day up to the day before
the next Monday gives the same dates.
"""
from datetime import datetime, timedelta

import pytest

from dateutil.rrule import rrulestr

from chronologia import extract_recurrence

ANCHOR = datetime(2026, 11, 22, 9, 0)


def test_en_until_the_end_of_august_is_next_august():
    result = extract_recurrence("every monday until the end of august", "en", ANCHOR)
    last_monday = datetime(2027, 8, 30)
    assert result.remainder == ""
    assert last_monday <= result.recurrence.until.datetime() < last_monday + timedelta(days=7)


# Monday 1 June 2026: 26 June is the last Friday of the month, 30 June is a Tuesday, and
# 25 December is the last Friday of the year.
@pytest.mark.parametrize("text, lang, last", [
    ("every friday at 9 until the end of june", "en", (2026, 6, 26, 9)),
    ("every friday morning at 9 until the end of june", "en", (2026, 6, 26, 9)),
    ("every weekday morning at 9 until the end of june", "en", (2026, 6, 30, 9)),
    # the night of the 30th goes on into 1 July
    ("every tuesday night at 1 until the end of june", "en", (2026, 7, 1, 1)),
    ("every friday morning at 9 until the end of the year", "en", (2026, 12, 25, 9)),
    ("jeden freitag vormittag um 9 bis ende juni", "de", (2026, 6, 26, 9)),
    ("chaque vendredi matin à 9h jusqu'à fin juin", "fr", (2026, 6, 26, 9)),
    ("todos los viernes por la mañana a las 9 hasta fin de mes", "es",
     (2026, 6, 26, 9)),
    ("ogni venerdì mattina alle 9 fino a fine giugno", "it", (2026, 6, 26, 9)),
    ("elke vrijdagochtend om 9 uur tot eind juni", "nl", (2026, 6, 26, 9)),
    ("каждую пятницу вечером в 20:00 до конца июня", "ru", (2026, 6, 26, 20)),
    ("todas as sextas às 9 até ao fim de junho", "pt", (2026, 6, 26, 9)),
    # ca "fins" is also a word for "late"
    ("cada divendres a les 9 fins al 19 de juny", "ca", (2026, 6, 19, 9)),
])
def test_the_end_of_a_period_is_its_last_day(text, lang, last):
    got = extract_recurrence(text, lang, datetime(2026, 6, 1, 9))
    dates = list(rrulestr(got[0].to_string().removeprefix("RRULE:"),
                          dtstart=datetime(2026, 6, 1, 0)))
    assert (dates[-1], got[1]) == (datetime(*last), "")
