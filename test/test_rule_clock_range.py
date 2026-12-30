"""A rule with a range of clocks: "every friday evening 6:30 to 8:00".

The range starts where the event starts, also with no "from", and a part of the day beside
the weekday is its part of the day."""
from datetime import datetime, timedelta

import pytest

from chronologia import (
    extract_candidates, extract_event, extract_recurrence, extract_timespan,
    extract_timespans)

# Wednesday
AT_NINE = datetime(2026, 3, 4, 9)


def rule_of(text, lang, anchor=AT_NINE):
    got = extract_recurrence(text, lang, anchor)
    return got.recurrence.to_string().removeprefix("RRULE:"), got.remainder


@pytest.mark.parametrize("lang, text, rule, rest", [
    # two numbers that are a count
    ("en", "every monday 5 to 10 people", "FREQ=WEEKLY;BYDAY=MO", "5 to 10 people"),
    ("en", "every monday 10 to 15 euros", "FREQ=WEEKLY;BYDAY=MO", "10 to 15 euros"),
    ("en", "every day 5-10 minutes of yoga", "FREQ=DAILY", "5-10 minutes of yoga"),
    ("en", "every friday 3-2", "FREQ=WEEKLY;BYDAY=FR", "3-2"),
    ("de", "jeden Tag 2 bis 3 Tabletten", "FREQ=DAILY", "2 bis 3 Tabletten"),
    ("de", "jeden Montag 5 bis 10 Leute", "FREQ=WEEKLY;BYDAY=MO", "5 bis 10 Leute"),
    ("de", "jeden Tag 8 bis 10 Stunden schlafen", "FREQ=DAILY",
     "8 bis 10 Stunden schlafen"),
    ("de", "jeden Freitag Abend 2 bis 3 Bier", "FREQ=WEEKLY;BYDAY=FR",
     "Abend 2 bis 3 Bier"),
    ("nl", "elke dag 2 tot 3 pillen", "FREQ=DAILY", "2 tot 3 pillen"),
    ("nl", "elke maandag 5 tot 10 mensen", "FREQ=WEEKLY;BYDAY=MO", "5 tot 10 mensen"),
    ("fr", "tous les lundis 5 à 10 personnes", "FREQ=WEEKLY;BYDAY=MO",
     "5 à 10 personnes"),
    ("es", "todos los lunes 5 a 10 personas", "FREQ=WEEKLY;BYDAY=MO", "5 a 10 personas"),
    ("es", "todos los viernes por la noche 2 a 3 cervezas", "FREQ=WEEKLY;BYDAY=FR",
     "por la noche 2 a 3 cervezas"),
    # the number behind the clock is no clock
    ("en", "every monday 6:30 to 8 kids", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=6;BYMINUTE=30",
     "to 8 kids"),
    ("en", "every day at 8:30 to 9 people", "FREQ=DAILY;BYHOUR=8;BYMINUTE=30",
     "to 9 people"),
    ("en", "every monday at 8:00 to 2 friends", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=8",
     "to 2 friends"),
    # another word stands between the clocks
    ("en", "every monday 7:30 to boston", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=30",
     "to boston"),
    ("en", "train every monday 7:15 to paris 9:40",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=15", "train to paris 9:40"),
    ("en", "wake me every weekday at 6:30 to catch the 8 pm train",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=30",
     "wake me to catch the 8 pm train"),
    ("en", "every monday 7:00 to 8 gyms at 9 pm", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "to 8 gyms at 9 pm"),
    ("en", "every monday 7:00 to gym and home by 9 pm", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "to gym and home by 9 pm"),
    # a list
    ("fr", "tous les lundis à 9h, à 17h", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9,17", ""),
    # an earlier clock is the clock of the rule
    ("en", "every monday at 6:30 and wednesday 6:30 to 8 pm",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=6;BYMINUTE=30", "and wednesday 6:30 to 8 pm"),
    ("en", "every friday at 5 pm gym, dinner 6:30 to 8 pm",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=17", "gym, dinner 6:30 to 8 pm"),
    # minutes before the hour
    ("en", "every day ten to seven", "FREQ=DAILY;BYHOUR=6;BYMINUTE=50", ""),
    ("en", "every day 10 to 7", "FREQ=DAILY;BYHOUR=6;BYMINUTE=50", ""),
    ("en", "every monday ten to seven pm", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18;BYMINUTE=50",
     ""),
    ("en", "every monday at 10 to 7 pm", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18;BYMINUTE=50", ""),
    # each end has its own part of the day
    ("de", "jeden Freitag morgens von 6:30 bis 8 Uhr abends",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=6;BYMINUTE=30", "morgens"),
    ("de", "jeden Freitag morgens von 6 bis 8 Uhr abends",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=6", "morgens"),
    ("nl", "yoga elke vrijdag van 9 tot 6 uur 's avonds",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=9", "yoga"),
    ("de", "mittagessen jeden freitag von 12 bis 1 uhr",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=12", "mittagessen"),
    # "every" stands with the part of the day
    ("en", "every evening from 4 to 10", "FREQ=DAILY;BYHOUR=16", ""),
    ("en", "every night from 6 to 8", "FREQ=DAILY;BYHOUR=18", ""),
    ("en", "every afternoon from 7 to 9", "FREQ=DAILY;BYHOUR=19", ""),
    ("en", "every morning from 00:00 to 6:00", "FREQ=DAILY;BYHOUR=0", ""),
    ("en", "every day from 10 at night to 6 in the morning", "FREQ=DAILY;BYHOUR=22", ""),
    ("en", "every day from 11 at night until 5 in the morning", "FREQ=DAILY;BYHOUR=23",
     ""),
    ("es", "todas las noches de 7 a 9", "FREQ=DAILY;BYHOUR=19", ""),
    ("es", "todas las noches de 9 a 11", "FREQ=DAILY;BYHOUR=21", ""),
    ("es", "yoga todas las noches de las 7 a las 9", "FREQ=DAILY;BYHOUR=19", "yoga"),
    ("es", "todas las noches de las 11 a las 6", "FREQ=DAILY;BYHOUR=23", ""),
    ("es", "todas las tardes de 4 a 6", "FREQ=DAILY;BYHOUR=16", ""),
    ("es", "todas las tardes de 12 a 2", "FREQ=DAILY;BYHOUR=12", ""),
    ("fr", "tous les soirs entre 7 et 9", "FREQ=DAILY;BYHOUR=19", ""),
])
def test_no_new_range(lang, text, rule, rest):
    assert rule_of(text, lang) == (rule, rest)


FRIDAY = "FREQ=WEEKLY;BYDAY=FR;"
MONDAY = "FREQ=WEEKLY;BYDAY=MO;"
WEEKDAYS = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;"

#: The day in march 2026 and the clock of the first range from Wednesday the 4th at 09:00.
RANGES = [
    # with no "from"
    ("en", "every friday evening 6:30 to 8:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "every friday evening at 6:30 to 8:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "7:00 to 8:30 every tuesday evening", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=19", "",
     (10, 19, 0), (10, 20, 30)),
    ("en", "every friday 6:30 to 8 pm", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "6:30 to 8 pm every friday", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "every weekday 8:30 to 5 pm", WEEKDAYS + "BYHOUR=8;BYMINUTE=30", "",
     (4, 8, 30), (4, 17, 0)),
    ("en", "every friday 7 to 9 pm", FRIDAY + "BYHOUR=19", "", (6, 19, 0), (6, 21, 0)),
    ("en", "every friday evening 7 to 9 pm", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("en", "every monday 10 to 7 pm", MONDAY + "BYHOUR=10", "", (9, 10, 0), (9, 19, 0)),
    ("en", "every monday 9:00 to 17:00", MONDAY + "BYHOUR=9", "", (9, 9, 0), (9, 17, 0)),
    ("en", "every friday morning 6:30 to 8 pm", FRIDAY + "BYHOUR=6;BYMINUTE=30", "",
     (6, 6, 30), (6, 20, 0)),
    ("en", "every friday 8 pm to midnight", FRIDAY + "BYHOUR=20", "",
     (6, 20, 0), (7, 0, 0)),
    ("en", "every friday 7:00 to half past eight", FRIDAY + "BYHOUR=7", "",
     (6, 7, 0), (6, 8, 30)),
    ("en", "every day 7-9 pm", "FREQ=DAILY;BYHOUR=19", "", (4, 19, 0), (4, 21, 0)),
    ("en", "every day 19:00-21:00", "FREQ=DAILY;BYHOUR=19", "", (4, 19, 0), (4, 21, 0)),
    ("en", "every monday and friday 6:30 to 8 pm",
     "FREQ=WEEKLY;BYDAY=MO,FR;BYHOUR=18;BYMINUTE=30", "", (6, 18, 30), (6, 20, 0)),
    ("en", "the first monday of every month 6:30 to 8 pm",
     "FREQ=MONTHLY;BYDAY=1MO;BYHOUR=18;BYMINUTE=30", "", None, None),
    ("en", "every friday 2 to 3 pm meetings", FRIDAY + "BYHOUR=14", "meetings",
     (6, 14, 0), (6, 15, 0)),
    # a dose, too, is read as an end
    ("en", "every day 8:30 to 9:15 dose", "FREQ=DAILY;BYHOUR=8;BYMINUTE=30", "dose",
     (4, 8, 30), (4, 9, 15)),
    ("de", "jeden Freitag 6:30 bis 8 Uhr abends", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("de", "jeden Freitag Abend 7 bis 9 Uhr", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("de", "jeden Freitag 9 bis 17 Uhr", FRIDAY + "BYHOUR=9", "", (6, 9, 0), (6, 17, 0)),
    ("nl", "elke vrijdagavond 6:30 tot 8:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("nl", "elke vrijdag 9 tot 17 uur", FRIDAY + "BYHOUR=9", "", (6, 9, 0), (6, 17, 0)),
    ("fr", "tous les vendredis 9h à 17h", FRIDAY + "BYHOUR=9", "", (6, 9, 0), (6, 17, 0)),
    ("fr", "tous les vendredis soir 18h30 à 20h", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("es", "todos los viernes 6:30 a 8 de la tarde", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("es", "todos los viernes 9:00 a 17:00", FRIDAY + "BYHOUR=9", "",
     (6, 9, 0), (6, 17, 0)),
    ("es", "todos los viernes por la noche 9:30 a 11:00", FRIDAY + "BYHOUR=21;BYMINUTE=30",
     "", (6, 21, 30), (6, 23, 0)),
    ("es", "todos los viernes por la mañana de 6:30 a 8 de la tarde",
     FRIDAY + "BYHOUR=6;BYMINUTE=30", "", (6, 6, 30), (6, 20, 0)),
    # the part of the day beside a range with "from"
    ("en", "every friday evening from 7 to 9", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("en", "from 7 to 9 every friday evening", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("en", "every friday night from 11 to 2", FRIDAY + "BYHOUR=23", "",
     (6, 23, 0), (7, 2, 0)),
    ("en", "every weekday evening from 7 to 9", WEEKDAYS + "BYHOUR=19", "",
     (4, 19, 0), (4, 21, 0)),
    ("en", "every friday afternoon from 11 to 2", FRIDAY + "BYHOUR=11", "",
     (6, 11, 0), (6, 14, 0)),
    ("de", "jeden Freitag Abend von 7 bis 9 Uhr", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("nl", "elke vrijdagavond van 7 tot 9 uur", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("fr", "tous les vendredis soir de 7h à 9h", FRIDAY + "BYHOUR=19", "",
     (6, 19, 0), (6, 21, 0)),
    ("es", "todos los viernes por la tarde de 4 a 6", FRIDAY + "BYHOUR=16", "",
     (6, 16, 0), (6, 18, 0)),
    # a bound or an exception beside the range
    ("en", "every friday 6:30 to 8 pm until 5 june",
     "FREQ=WEEKLY;UNTIL=20260605T183000;BYDAY=FR;BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "every friday until 5 june 6:30 to 8 pm",
     "FREQ=WEEKLY;UNTIL=20260605T183000;BYDAY=FR;BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (6, 20, 0)),
    ("en", "every friday from june to august 6:30 to 8 pm",
     "FREQ=WEEKLY;UNTIL=20260901T000000;BYDAY=FR;BYHOUR=18;BYMINUTE=30", "", None, None),
    ("en", "every friday 6:30 to 8 pm except in august", FRIDAY + "BYHOUR=18;BYMINUTE=30",
     "except in august", (6, 18, 30), (6, 20, 0)),
    ("en", "every friday 8:00 to 10:00 and 14:00 to 16:00", FRIDAY + "BYHOUR=8",
     "and 14:00 to 16:00", (6, 8, 0), (6, 10, 0)),
    # a clock behind the range is no clock of the rule
    ("en", "every friday 6:30 to 8 pm, remind me at 5", FRIDAY + "BYHOUR=18;BYMINUTE=30",
     "remind me at 5", (6, 18, 30), (6, 20, 0)),
    ("en", "every friday 8:30 to 5 pm and every sunday 9:00 to 1 pm",
     FRIDAY + "BYHOUR=8;BYMINUTE=30", "and every sunday 9:00 to 1 pm",
     (6, 8, 30), (6, 17, 0)),
    ("en", "every tuesday in the evening 7:00 to 8:30", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=19",
     "", (10, 19, 0), (10, 20, 30)),
    ("fr", "tous les lundis après-midi 2:30 à 3:30", MONDAY + "BYHOUR=14;BYMINUTE=30", "",
     (9, 14, 30), (9, 15, 30)),
]


@pytest.mark.parametrize("lang, text, rule, rest, start, end", RANGES)
def test_a_range(lang, text, rule, rest, start, end):
    assert rule_of(text, lang) == (rule, rest)
    if start:
        span = extract_event(text, lang, AT_NINE).span
        # a range holds the minute of its last clock
        assert (span.start_datetime, span.end_datetime) == (
            datetime(2026, 3, *start), datetime(2026, 3, *end) + timedelta(minutes=1))


@pytest.mark.parametrize("day", [4, 6, 8])
@pytest.mark.parametrize("clock", [(0, 30), (9, 0), (14, 0), (19, 0), (22, 0)])
@pytest.mark.parametrize("lang, text", [
    ("en", "every friday evening 6:30 to 8:00"),
    ("en", "every friday 6:30 to 8 pm"),
    ("en", "every friday evening from 6:30 to 8:00"),
    ("de", "jeden Freitag 6:30 bis 8 Uhr abends"),
    ("nl", "elke vrijdagavond 6:30 tot 8:00"),
])
def test_the_readers_agree(lang, text, day, clock):
    """From a Wednesday, a Friday and a Sunday, before, in and after the range."""
    anchor = datetime(2026, 3, day, *clock)
    got = extract_recurrence(text, lang, anchor).recurrence
    assert (got.byhour, got.byminute) == ((18,), (30,))
    span = extract_event(text, lang, anchor).span
    spans = [extract_timespan(text, lang, anchor).span,
             extract_timespans(text, lang, anchor)[0].span,
             extract_candidates(text, lang, anchor)[0].span]
    for read in (span, *spans):
        assert read.start.weekday() == 4
        assert (read.start.hour, read.start.minute) == (18, 30)
        assert read.end - read.start == timedelta(minutes=91)
