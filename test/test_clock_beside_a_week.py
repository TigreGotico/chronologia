"""A clock beside a week, a month or a year that names no day for it.

"At 10 next week" reads as "next week at 10" does: next week, with the clock
left over.  The week must close its clause, because it can open the next one: "at
10 next week we travel".  Each sentence is said on Tuesday 27 June 2017 at 13:04, and each
expected span is computed by hand.  The sentences are written for this test.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2017, 6, 27, 13, 4)
LAST_WEEK = datetime(2017, 6, 19), datetime(2017, 6, 26)
NEXT_WEEK = datetime(2017, 7, 3), datetime(2017, 7, 10)
NEXT_MONTH = datetime(2017, 7, 1), datetime(2017, 8, 1)
WEEKEND = datetime(2017, 7, 1), datetime(2017, 7, 3)


def day(number, hour):
    start = datetime(2017, 6, number, hour)
    return start, start.replace(minute=1)


@pytest.mark.parametrize("lang,text,span,left", [
    ("en", "The dentist can see you at 10 next week.", NEXT_WEEK,
     "The dentist can see you at 10"),
    ("en", "next week at 10", NEXT_WEEK, "at 10"),
    ("en", "I called you at 10 last week.", LAST_WEEK, "I called you at 10"),
    ("en", "At 10 next week, please.", NEXT_WEEK, "At 10 please"),
    ("en", "at 10 am next month", NEXT_MONTH, "at 10 am"),
    ("de", "Wir treffen uns um 10 Uhr nächste Woche.", NEXT_WEEK,
     "Wir treffen uns um 10 Uhr"),
    ("pl", "Zadzwoń o 10 w weekend.", WEEKEND, "Zadzwoń o 10"),
    ("de", "um 10 Uhr am Wochenende", WEEKEND, "um 10 Uhr"),
    ("nl", "We spreken af om 10 uur volgende week.", NEXT_WEEK,
     "We spreken af om 10 uur"),
    ("fr", "Je passe à 10 heures la semaine prochaine.", NEXT_WEEK,
     "Je passe à 10 heures"),
    ("es", "Nos vemos a las 10 la próxima semana.", NEXT_WEEK,
     "Nos vemos a las 10"),
    ("pt", "A reunião é às 10 na próxima semana.", NEXT_WEEK,
     "A reunião é às 10"),
    ("it", "Ci vediamo alle 10 la prossima settimana.", NEXT_WEEK,
     "Ci vediamo alle 10 la"),
    ("pl", "Spotkamy się o 10 w przyszłym tygodniu.", NEXT_WEEK,
     "Spotkamy się o 10"),
    ("cs", "Sejdeme se v 10 příští týden.", NEXT_WEEK, "Sejdeme se v 10"),
    ("sk", "Stretneme sa o 10 budúci týždeň.", NEXT_WEEK,
     "Stretneme sa o 10"),
    ("ru", "Встретимся в 10 на следующей неделе.", NEXT_WEEK,
     "Встретимся в 10"),
    ("sv", "Vi ses klockan 10 nästa vecka.", NEXT_WEEK, "Vi ses klockan 10"),
    ("da", "Vi ses klokken 10 næste uge.", NEXT_WEEK, "Vi ses klokken 10"),
    ("nb", "Vi møtes klokka 10 neste uke.", NEXT_WEEK, "Vi møtes klokka 10"),
    ("fi", "Tavataan kello 10 ensi viikolla.", NEXT_WEEK,
     "Tavataan kello 10"),
    ("tr", "Toplantı saat 10 gelecek hafta.", NEXT_WEEK, "Toplantı saat 10"),
    ("ro", "Ne vedem la ora 10 săptămâna viitoare.", NEXT_WEEK,
     "Ne vedem la ora 10"),
])
def test_the_week_is_read_and_the_clock_is_left_over(lang, text, span, left):
    found = extract_timespan(text, lang, ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == span
    assert found.remainder == left
    first = extract_timespans(text, lang, ANCHOR)[0].span
    assert (first.start_datetime, first.end_datetime) == span


@pytest.mark.parametrize("lang,text,span", [
    # the week opens the next clause
    ("en", "call me at 10 next week we travel", day(27, 22)),
    ("en", "at 10 tonight next week I rest", day(27, 22)),
    ("en", "at 7 the second quarter report is due", day(27, 19)),
    ("en", "at 8 the 80s party starts", day(27, 20)),
    ("en", "play at 9 the 60s", day(27, 21)),
    ("sv", "i kväll klockan 22 nästa vecka reser jag", day(27, 22)),
    ("da", "i aften klokken 10 næste uge rejser jeg", day(27, 22)),
    ("nb", "i kveld klokka 10 neste uke reiser jeg", day(27, 22)),
    ("fi", "tänä iltana kello 10 ensi viikolla matkustan", day(27, 22)),
    ("tr", "bu akşam saat 10 gelecek hafta gidiyorum", day(27, 22)),
    ("ro", "diseară la ora 10 săptămâna viitoare plec", day(27, 22)),
    ("hr", "večeras u 10 sljedeći tjedan putujem", day(27, 22)),
    ("it", "stanotte alle 11 la prossima settimana viaggio", day(27, 23)),
    # the clock is the end of a range
    ("en", "from monday at 9 to 5 pm next week",
     (datetime(2017, 7, 3, 9), datetime(2017, 7, 3, 17, 1))),
])
def test_the_clock_stands(lang, text, span):
    found = extract_timespan(text, lang, ANCHOR).span
    assert (found.start_datetime, found.end_datetime) == span
    first = extract_timespans(text, lang, ANCHOR)[0].span
    assert (first.start_datetime, first.end_datetime) == span


@pytest.mark.parametrize("text,span,left", [
    # the clock of today is in the period
    ("at 10 this week", day(27, 22), "this week"),
    # a day joins the two
    ("at 10 on monday next week", (datetime(2017, 7, 3, 10),
                                   datetime(2017, 7, 3, 10, 1)), ""),
    ("at 10 in two weeks", (datetime(2017, 7, 11, 10),
                            datetime(2017, 7, 11, 10, 1)), ""),
    ("tomorrow at 10 next week's report", day(28, 10), "next week's report"),
    ("at 10 this morning", day(27, 10), ""),
    # a clause mark
    ("at 10, next week we travel", day(27, 22), "next week we travel"),
    ("Call me at 10. Next week we travel.", day(27, 22),
     "Call me Next week we travel"),
    ("at 10 next to the station", day(27, 22), "next to the station"),
    ("at 10 before next week", day(27, 22), "before next week"),
    ("at 10 every week", day(27, 22), "every week"),
])
def test_the_clock_is_read(text, span, left):
    found = extract_timespan(text, "en", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == span
    assert found.remainder == left
