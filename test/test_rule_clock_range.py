"""A rule with a range of clocks: "every friday evening 6:30 to 8:00".

The range starts where the event starts, also with no "from", and a part of the day beside
the weekday is its part of the day."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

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
