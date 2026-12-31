"""The one day in front of a clock range, in its clause, is the day of the
range: "in two days a meeting from 8:30 to 11".

A longer period or a part of a day does not take the range.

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
    # the part of the day beside the range says its half
    ("ru", "завтра встреча вечером с 7:30 до 9", (4, 19, 30), (4, 21, 1),
     "встреча"),
    ("pt", "no dia 4 de junho reunião de manhã das 8:30 às 10:00", (4, 8, 30),
     (4, 10, 1), "reunião"),
    ("ru", "завтра приём утром с 8:30 до 10", (4, 8, 30), (4, 10, 1), "приём"),
    ("pl", "w piątek wizyta rano od 8:30 do 10", (5, 8, 30), (5, 10, 1),
     "wizyta"),
    # "Uhr" behind the range is no other words
    ("de", "morgen Besprechung nachmittags von 14:00 bis 16:00 Uhr", (4, 14),
     (4, 16, 1), None),
    ("sv", "på fredag möte på eftermiddagen från 14:00 till 16:00", (5, 14),
     (5, 16, 1), "möte"),
    # "om" stays in the remainder (issue 2590)
    ("da", "på fredag møde om eftermiddagen fra 14:00 til 16:00", (5, 14),
     (5, 16, 1), None),
    # a "from" of the event in front of the "from" of the range
    ("en", "tomorrow a call from paris from 9 am to 10 am", (4, 9),
     (4, 10, 1), None),
    ("en", "in two days a call from paris from 9 am to 10 am", (5, 9),
     (5, 10, 1), None),
    ("cs", "zítra kontrola od lékaře od 9:00 do 10:00", (4, 9), (4, 10, 1),
     None),
    ("pl", "jutro kontrola od lekarza od 9:00 do 10:00", (4, 9), (4, 10, 1),
     None),
    ("es", "mañana llamada desde París desde las 9:00 hasta las 10:00",
     (4, 9), (4, 10, 1), None),
    ("sv", "i morgon samtal från Paris från 9:00 till 10:00", (4, 9),
     (4, 10, 1), None),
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
    got = read(text, lang, hour)
    assert got[:2] == (june(*start), june(*end))
    assert rest is None or got[2] == rest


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
    # nor is a part of a day
    ("en", "last night i could not sleep the bar is open from 10 pm to 11 pm",
     22, 23),
    ("en", "yesterday evening i heard the pub is open from 8 pm to 11 pm", 20,
     23),
    ("en", "friday evening i watched a movie the shop is open from 9 pm to "
     "11 pm", 21, 23),
    ("en", "the party is tomorrow evening the shop is open from 6 pm to 8 pm",
     18, 20),
    ("en", "tomorrow morning i am off call bob from 9 to 10", 9, 10),
    ("en", "dentist tomorrow morning school from 9 am to 3 pm", 9, 15),
    ("en", "mom arrives friday evening i work from 8 pm to 10 pm", 20, 22),
    ("it", "ieri mattina ho dormito il negozio è aperto dalle 9:00 alle 11:00",
     9, 11),
    ("en", "yesterday i slept in the evening i work from 9 am to 5 pm", 9, 17),
    ("sv", "igår sov jag på kvällen jag jobbar från 9:00 till 17:00", 9, 17),
    ("it", "ieri sera ho dormito male lavoro dalle 9:00 alle 17:00", 9, 17),
])
def test_other_dates_leave_the_range_today(lang, text, start, end):
    assert read(text, lang)[:2] == (june(3, start), june(3, end, 1))


@pytest.mark.parametrize("lang,text,start,end", [
    (lang, f"{day}{mark} {rest}", start, end)
    for lang, marks, day, rest, start, end in [
        ("en", (",", ".", " and", " but"), "yesterday i got an email from ana",
         "she is free from 2 pm to 4 pm", 14, 16),
        ("en", (",", ".", " and", " but"), "tomorrow i return from paris",
         "i work from 9 am to 5 pm", 9, 17),
        ("en", (",", ".", " and", " but"), "two days ago i got mail from bob",
         "call him from 9 am to 10 am", 9, 10),
        ("en", (",", "."), "tomorrow i am between jobs",
         "call me between 9 am and 10 am", 9, 10),
        ("it", (",", "."), "domani torno da Parigi",
         "il negozio è aperto dalle 9:00 alle 17:00", 9, 17),
        ("sv", (",", ".", " och", " men"), "i morgon kommer jag från Paris",
         "jag jobbar från 9:00 till 17:00", 9, 17),
        ("da", (",", ".", " og", " men"), "i morgen kommer jeg fra Paris",
         "jeg arbejder fra 9:00 til 17:00", 9, 17),
        ("pl", (",", ".", " i", " ale"), "wczoraj dostałem list od Anny",
         "ona jest wolna od 14:00 do 16:00", 14, 16),
        ("pl", (",", ".", " i"), "jutro wracam z Paryża",
         "pracuję od 9:00 do 17:00", 9, 17),
        ("cs", (" a", " ale"), "zítra se vracím od babičky",
         "pracuji od 9:00 do 17:00", 9, 17),
    ] for mark in marks
])
def test_a_from_in_the_first_clause_does_not_open_the_range(lang, text, start,
                                                            end):
    assert read(text, lang)[:2] == (june(3, start), june(3, end, 1))


@pytest.mark.parametrize("lang,text,end", [
    ("de", "morgen komme ich aus Paris, ich arbeite von 9:00 bis 17:00",
     (4, 17, 1)),
    ("de", "morgen komme ich von der Arbeit, ich lese von 18:00 bis 20:00",
     (4, 20, 1)),
    ("nl", "morgen kom ik van Parijs, ik werk van 9:00 tot 17:00", (4, 17, 1)),
    ("fr", "demain je reviens de Paris, je travaille de 9h à 17h", (5, 0)),
    ("pt", "amanhã volto de Paris, trabalho das 9:00 às 17:00", (5, 0)),
])
def test_the_day_of_the_first_clause_does_not_take_the_hours(lang, text, end):
    assert read(text, lang)[:2] == (june(4, 0), june(*end))


@pytest.mark.parametrize("lang,text,start,end,rest", [
    # chronologia issue 2495: a period, and an evening with bare hours
    ("de", "nächste Woche arbeite ich von 9 bis 17 Uhr", (8, 0), (8, 17, 1),
     "arbeite ich von 9"),
    ("de", "diese Woche arbeite ich von 9 bis 17 Uhr", (1, 0), (3, 17, 1),
     "arbeite ich von 9"),
    ("nl", "volgende week vergadering van 9 tot 10 uur", (8, 0), (8, 10, 1),
     "vergadering van 9"),
    # a comma between the evening and the range
    ("en", "tomorrow i have yoga in the evening, from 7 to 9", (3, 19),
     (3, 21, 1), "tomorrow i have yoga in the"),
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
])
def test_known_ranges_without_their_day(lang, text, start):
    assert read(text, lang)[0] == june(*start)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2262")
def test_words_behind_the_range():
    text = "in two days a meeting from 14:00 to 16:00 with anna"
    assert read(text, "en")[0] == june(5, 14)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2536")
def test_a_length_until_the_present_is_no_day():
    # "for two days now", not "two days ago"
    text = "sedan två dagar jobbar jag från 9:00 till 17:00"
    assert read(text, "sv")[:2] == (june(3, 9), june(3, 17, 1))
