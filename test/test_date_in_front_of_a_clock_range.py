"""The one day in front of a clock range, in its clause, is the day of the
range: "in two days a meeting from 8:30 to 11".

A longer period, or a part of a day that starts after these hours, does not
take the range.

Said on Wednesday 3 June 2026.  Each expected value is counted by hand; a range
holds its last minute.
"""
from datetime import datetime

import pytest

from chronologia import extract_candidates, extract_event, extract_timespan

HOURS = (9, 14, 22)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def june(*parts):
    return datetime(2026, 6, *parts)


def read(text, lang, hour=9, day=3):
    got = extract_timespan(text, lang, june(day, hour))
    return got and (got.span.start_datetime, got.span.end_datetime,
                    got.remainder)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end,rest", [
    # a count of days
    ("en", "in two days a meeting from 8:30 to 11", (5, 8, 30), (5, 11, 1),
     "a meeting"),
    ("en", "in two days from 14:00 to 16:00", (5, 14), (5, 16, 1), ""),
    ("en", "tomorrow in the morning from 14:00 to 16:00", (4, 14), (4, 16, 1),
     ""),
    ("en", "friday evening from 8 to 24:00", (5, 20), (6, 0, 1), ""),
    ("ca", "des de les 2 fins a les 4 de la tarda", (3, 14), (3, 16, 1), ""),
    ("en", "two days ago he worked from 9 am to 5 pm", (1, 9), (1, 17, 1),
     "he worked"),
    ("fr", "dans deux jours réunion de 14h à 16h", (5, 14), (5, 16, 1),
     "réunion"),
    ("es", "en dos días reunión de 8:30 a 10:00", (5, 8, 30), (5, 10, 1),
     "reunión"),
    ("pt", "daqui a dois dias reunião das 14:00 às 16:00", (5, 14), (5, 16, 1),
     "reunião"),
    ("it", "tra due giorni riunione dalle 14:00 alle 16:00", (5, 14),
     (5, 16, 1), "riunione"),
    ("sv", "om två dagar möte från 14:00 till 16:00", (5, 14), (5, 16, 1),
     "möte"),
    ("ru", "через два дня встреча с 8:30 до 11", (5, 8, 30), (5, 11, 1),
     "встреча"),
    ("pl", "za dwa dni spotkanie od 14:00 do 16:00", (5, 14), (5, 16, 1),
     "spotkanie"),
    ("cs", "za dva dny schůzka od 14:00 do 16:00", (5, 14), (5, 16, 1),
     "schůzka"),
    # the part of the day beside the day
    ("en", "tomorrow in the afternoon a meeting from 14:00 to 16:00", (4, 14),
     (4, 16, 1), "a meeting"),
    ("fr", "vendredi soir dîner de 19h à 21h", (5, 19), (5, 21, 1), "dîner"),
    ("es", "el viernes por la noche cena de 19:00 a 21:00", (5, 19),
     (5, 21, 1), "cena"),
    ("ru", "в пятницу вечером ужин с 19:00 до 21:00", (5, 19), (5, 21, 1),
     "ужин"),
    ("pl", "w piątek wieczorem kolacja od 19:00 do 21:00", (5, 19), (5, 21, 1),
     "kolacja"),
    # the evening of the locale ends at 21:00
    ("en", "friday evening a party from 22:00 to 23:00", (5, 22), (5, 23, 1),
     "a party"),
    # the part of the day beside the range says its half
    ("ru", "завтра встреча вечером с 7:30 до 9", (4, 19, 30), (4, 21, 1),
     "встреча"),
    ("ru", "завтра приём утром с 8:30 до 10", (4, 8, 30), (4, 10, 1), "приём"),
    ("pl", "w piątek wizyta rano od 8:30 do 10", (5, 8, 30), (5, 10, 1),
     "wizyta"),
    ("sv", "på fredag möte på eftermiddagen från 14:00 till 16:00", (5, 14),
     (5, 16, 1), "möte"),
    # the "with" of ru and uk is their "from" too
    ("ru", "завтра встреча с Анной с 8:30 до 10", (4, 8, 30), (4, 10, 1),
     "встреча с Анной"),
    ("uk", "завтра зустріч з Анною з 14:00 до 16:00", (4, 14), (4, 16, 1),
     "зустріч з Анною"),
    # the clause of the range has its own day
    ("en", "tomorrow i am off, monday from 9 to 5", (8, 9), (8, 17, 1),
     "tomorrow i am off"),
    ("fr", "demain je suis libre, lundi de 9h à 17h", (8, 9), (8, 17, 1),
     "demain je suis libre"),
    ("pl", "jutro mam wolne, w poniedziałek od 9:00 do 17:00", (8, 9),
     (8, 17, 1), "jutro mam wolne"),
])
def test_the_range_is_on_the_day(lang, text, start, end, rest, hour):
    assert read(text, lang, hour) == (june(*start), june(*end), rest)


@pytest.mark.parametrize("text,start,end", [
    ("tomorrow a meeting in the evening from 7:30 to 9", (4, 19, 30),
     (4, 21, 1)),
    ("friday the shop in the morning from 9 to 11", (5, 9), (5, 11, 1)),
])
def test_the_part_of_the_day_of_the_range(text, start, end):
    assert read(text, "en")[:2] == (june(*start), june(*end))


@pytest.mark.parametrize("lang,text,start,end", [
    # a week, a weekend and a month are no day
    ("en", "the weekend report from 9 to 10", 9, 10),
    ("en", "i work on the weekend report from 9 to 10", 9, 10),
    ("en", "plan next week from 9 to 11", 9, 11),
    ("en", "plan the weekend from 9 to 11", 9, 11),
    ("en", "remind me about next week from 9 to 10", 9, 10),
    ("en", "work on the july report from 9 to 11", 9, 11),
    ("it", "preparare la prossima settimana dalle 9:00 alle 10:00", 9, 10),
    ("en", "the exam is in july i study from 7 to 9 pm", 19, 21),
    ("en", "mom arrives next week i work from 9 am to 5 pm", 9, 17),
    ("en", "i am on vacation next week call me from 9 to 5", 9, 17),
    # a word that is a month in other sentences
    ("en", "may i work from 9 to 5", 9, 17),
    ("en", "i may work from 9 to 5", 9, 17),
    ("en", "you may call me from 9 to 5", 9, 17),
    ("en", "april works from 9 to 5", 9, 17),
    ("en", "call april about the shift from 9 to 5", 9, 17),
    ("en", "we march downtown from 9 to 11", 9, 11),
    ("en", "march with us from 9 to 11", 9, 11),
    ("en", "august is on duty from 9 to 5", 9, 17),
    # the hours are before the part of the day
    ("en", "i slept badly last night i work from 9 to 5", 9, 17),
    ("en", "yesterday evening i heard the shop is open from 9 am to 5 pm", 9,
     17),
    ("en", "the party is tomorrow evening i work from 9 to 5", 9, 17),
    ("en", "mom arrives tomorrow evening i work from 9 am to 5 pm", 9, 17),
    ("en", "book a table for tomorrow evening call them from 9 to 5", 9, 17),
    ("en", "the friday evening report from 9 to 10", 9, 10),
    ("en", "yesterday i slept in the evening i work from 9 am to 5 pm", 9, 17),
    ("sv", "igår sov jag på kvällen jag jobbar från 9:00 till 17:00", 9, 17),
    ("it", "ieri sera ho dormito male lavoro dalle 9:00 alle 17:00", 9, 17),
])
def test_other_dates_leave_the_range_today(lang, text, start, end):
    assert read(text, lang)[:2] == (june(3, start), june(3, end, 1))


@pytest.mark.parametrize("lang,text,start,end,rest", [
    # chronologia issue 2495: a period, and an evening with bare hours
    ("de", "nächste Woche arbeite ich von 9 bis 17 Uhr", (8, 0), (8, 17, 1),
     "arbeite ich von 9"),
    ("de", "diese Woche arbeite ich von 9 bis 17 Uhr", (1, 0), (3, 17, 1),
     "arbeite ich von 9"),
    ("nl", "volgende week vergadering van 9 tot 10 uur", (8, 0), (8, 10, 1),
     "vergadering van 9"),
    ("en", "friday evening dinner from 7 to 9", (4, 7), (4, 9, 1),
     "friday evening dinner"),
    ("en", "tomorrow afternoon a meeting from 2 to 4", (4, 2), (4, 4, 1),
     "tomorrow afternoon a meeting"),
])
def test_other_dates_change_nothing(lang, text, start, end, rest):
    assert read(text, lang) == (june(*start), june(*end), rest)


@pytest.mark.parametrize("text", [
    # two days in the clause
    "tomorrow i am off monday from 9 am to 5 pm",
    # the date is in another clause, or is a bound
    "friday is a holiday and the shop is open from 9 am to 5 pm",
    "i was born in june, the shop is open from 9 am to 5 pm",
    "closed on sunday, open from 9 am to 5 pm",
    "until next week we are open from 9 am to 5 pm",
    "except next week we are open from 9 am to 5 pm",
    "before next month the shop is open from 9 am to 5 pm",
    # a part of the day alone, a season and a decade name no day
    "the morning show from 9 am to 5 pm",
    "night shift from 9 am to 5 pm",
    "the winter market is open from 9 am to 5 pm",
    "the 1990s exhibition is open from 9 am to 5 pm",
])
def test_no_date_or_two_dates_leave_the_range_today(text):
    assert read(text, "en")[:2] == (june(3, 9), june(3, 17, 1))


def test_this_evening_is_a_second_day():
    assert read("friday i leave this evening from 7 to 9", "en") \
        == (june(3, 19), june(3, 21, 1), "friday i leave")


def test_the_other_readers():
    now = june(3, 9)
    text = "in two days a meeting from 14:00 to 16:00"
    event = extract_event(text, "en", now)
    assert (event.span.start_datetime, event.span.end_datetime) \
        == (june(5, 14), june(5, 16, 1))
    assert extract_candidates(text, "en", now)[0].span.start_datetime \
        == june(5, 14)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2495")
@pytest.mark.parametrize("lang,text,start", [
    ("en", "from 14:00 to 16:00 i have a meeting tomorrow", (4, 14)),
    # "om" opens a clause too
    ("da", "på fredag møde om eftermiddagen fra 14:00 til 16:00", (5, 14)),
])
def test_known_ranges_without_their_day(lang, text, start):
    assert read(text, lang)[0] == june(*start)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2262")
def test_words_behind_the_range():
    text = "in two days a meeting from 14:00 to 16:00 with anna"
    assert read(text, "en")[0] == june(5, 14)
