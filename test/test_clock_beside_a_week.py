"""A clock or a part of the day beside a week, a month or a year.

"At 10 next week" reads as "next week at 10" does: next week, with the clock
left over, and so does "in the morning next week".  The week must close its
clause, or a preposition must follow it, because it can open the next clause:
"at 10 next week we travel".  Each sentence is said on Tuesday 27 June 2017 at 13:04, and each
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
    # a part of the day
    ("en", "Call me in the morning next week.", NEXT_WEEK,
     "Call me in the morning"),
    ("en", "I ran in the evening last week.", LAST_WEEK,
     "I ran in the evening"),
    ("en", "in the evening next month", NEXT_MONTH, "in the evening"),
    ("en", "in the morning on the weekend", WEEKEND, "in the morning"),
    ("de", "Wir treffen uns am Abend nächste Woche.", NEXT_WEEK,
     "Wir treffen uns am Abend"),
    ("nl", "We komen in de ochtend volgende week.", NEXT_WEEK,
     "We komen in de ochtend"),
    ("sv", "Vi ses på morgonen nästa vecka.", NEXT_WEEK, "Vi ses på morgonen"),
    ("da", "Vi ses om aftenen næste uge.", NEXT_WEEK, "Vi ses om aftenen"),
    ("nb", "Vi ses på kvelden neste uke.", NEXT_WEEK, "Vi ses på kvelden"),
    ("fr", "On se voit le soir la semaine prochaine.", NEXT_WEEK,
     "On se voit le soir"),
    ("es", "Nos vemos por la noche la próxima semana.", NEXT_WEEK,
     "Nos vemos por la noche"),
    ("pt", "Vemo-nos à noite na próxima semana.", NEXT_WEEK,
     "Vemo-nos à noite"),
    ("pl", "Spotkamy się wieczorem w przyszłym tygodniu.", NEXT_WEEK,
     "Spotkamy się wieczorem"),
    ("ru", "Встретимся вечером на следующей неделе.", NEXT_WEEK,
     "Встретимся вечером"),
    ("fi", "Tavataan illalla ensi viikolla.", NEXT_WEEK, "Tavataan illalla"),
    # a preposition after the week opens no clause
    ("en", "Let us meet at 10 next week in the office.", NEXT_WEEK,
     "Let us meet at 10 in the office"),
    ("en", "Call me in the morning next week on Zoom.", NEXT_WEEK,
     "Call me in the morning on Zoom"),
    ("de", "Wir treffen uns um 10 nächste Woche im Büro.", NEXT_WEEK,
     "Wir treffen uns um 10 im Büro"),
    ("nl", "We spreken af om 10 uur volgende week op kantoor.", NEXT_WEEK,
     "We spreken af om 10 uur op kantoor"),
    ("es", "Nos vemos a las 10 la próxima semana en la oficina.", NEXT_WEEK,
     "Nos vemos a las 10 en la oficina"),
    ("pt", "Encontro às 10 na próxima semana em Lisboa.", NEXT_WEEK,
     "Encontro às 10 em Lisboa"),
    ("pl", "Spotkamy się o 10 w przyszłym tygodniu w biurze.", NEXT_WEEK,
     "Spotkamy się o 10 w biurze"),
    ("ru", "Встретимся в 10 на следующей неделе в офисе.", NEXT_WEEK,
     "Встретимся в 10 в офисе"),
    ("ro", "Ne vedem la ora 10 săptămâna viitoare la birou.", NEXT_WEEK,
     "Ne vedem la ora 10 la birou"),
    *(pytest.param(*row, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason="https://github.com/TigreGotico/chronologia/issues/2206"))
      for row in [
          ("en", "at 10 next week please", NEXT_WEEK, "at 10 please"),
          ("en", "Lunch at 10 next week with Anna", NEXT_WEEK,
           "Lunch at 10 with Anna"),
          ("de", "Um 10 nächste Woche treffen wir uns.", NEXT_WEEK,
           "Um 10 treffen wir uns"),
          ("sv", "Vi ses klockan 10 nästa vecka på kontoret.", NEXT_WEEK,
           "Vi ses klockan 10 på kontoret"),
          ("fr", "Je passe à 10 heures la semaine prochaine au bureau.",
           NEXT_WEEK, "Je passe à 10 heures au bureau"),
      ]),
])
def test_the_week_is_read_and_the_clock_is_left_over(lang, text, span, left):
    found = extract_timespan(text, lang, ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == span
    assert found.remainder == left
    first = extract_timespans(text, lang, ANCHOR)[0].span
    assert (first.start_datetime, first.end_datetime) == span


@pytest.mark.parametrize("lang,text,span", [
    # the week opens the next clause
    pytest.param("en", "call me at 10 next week we travel", day(27, 22), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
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
    # "el" is the article of the next subject
    pytest.param("es", "llámame a las 10 la próxima semana el jefe viaja", day(27, 22), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    # the word behind the week is a verb
    pytest.param("fr", "réveille-moi à 7h la semaine prochaine a l'air chargée",
     day(28, 7), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    pytest.param("fr", "appelle-moi à 10h l'année prochaine a l'air bonne", day(28, 10), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    pytest.param("oc", "a 10 oras la setmana que ven a l'aire cargada", day(27, 22), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    pytest.param("is", "klukkan 10 í næstu viku á ég frí", day(27, 22), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    # tonight is a day of its own
    ("en", "tonight at 10 next week", day(27, 22)),
    ("fr", "ce soir à 10 heures la semaine prochaine", day(27, 22)),
    ("nl", "vanavond om 10 uur volgende week", day(27, 22)),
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
    pytest.param("at 10 before next week", day(27, 22), "before next week", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2206")),
    ("at 10 every week", day(27, 22), "every week"),
])
def test_the_clock_is_read(text, span, left):
    found = extract_timespan(text, "en", ANCHOR)
    assert (found.span.start_datetime, found.span.end_datetime) == span
    assert found.remainder == left


@pytest.mark.parametrize("text,start,left", [
    # ruling 28: the morning of the anchor day has ended
    ("in the morning this week", datetime(2017, 6, 28, 6), "in the this week"),
    ("this evening next week I rest", datetime(2017, 6, 27, 18),
     "next week I rest"),
    pytest.param("in the morning next week we travel", datetime(2017, 6, 28, 6),
                 "in the next week we travel", marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError, reason=
                     "https://github.com/TigreGotico/chronologia/issues/2206")),
    ("tomorrow morning next week's report", datetime(2017, 6, 28, 6),
     "next week's report"),
])
def test_the_part_of_the_day_is_read(text, start, left):
    found = extract_timespan(text, "en", ANCHOR)
    assert found.span.start_datetime == start
    assert found.remainder == left
