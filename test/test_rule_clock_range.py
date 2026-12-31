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
    ("fr", "tous les lundis 9h, à 17h", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9,17", ""),
    ("es", "todos los lunes 9:00, a las 17:00", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9,17", ""),
    ("fr", "tous les jours à 7h30 à 19h30", "FREQ=DAILY;BYHOUR=7,19;BYMINUTE=30", ""),
    ("fr", "tous les jours à 8h à 12h à 18h et à 22h", "FREQ=DAILY;BYHOUR=8,12,18,22", ""),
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
    ("en", "wake me up every weekday 10 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=50", "wake me up"),
    ("en", "every weekday 20 to 8 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7;BYMINUTE=40", ""),
    ("en", "every day 20 to 8 pm", "FREQ=DAILY;BYHOUR=19;BYMINUTE=40", ""),
    ("en", "every monday 10 to 7:00 am", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "10 to"),
    ("en", "every weekday morning 10 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=50", "morning"),
    ("en", "every monday evening 10 to 8 pm",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=19;BYMINUTE=50", "evening"),
    ("en", "every friday night 10 to 9 pm",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=20;BYMINUTE=50", "night"),
    # a 24-hour number and a part of the day are no two clocks
    ("en", "every day 20 to 9 pm", "FREQ=DAILY;BYHOUR=20;BYMINUTE=40", ""),
    ("en", "wake me every day 20 to 11 pm", "FREQ=DAILY;BYHOUR=22;BYMINUTE=40", "wake me"),
    ("en", "every day 20 to 9 in the evening", "FREQ=DAILY;BYHOUR=20;BYMINUTE=40", ""),
    ("en", "every friday starting june 5 7 to 9 pm",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=20;BYMINUTE=53", "starting june 5"),
    ("en", "every friday 20 to midnight", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=23;BYMINUTE=40",
     ""),
    ("en", "every friday 8 to 8 am", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=7;BYMINUTE=52", ""),
    ("en", "every friday 18 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=19;BYMINUTE=42", ""),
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


@pytest.mark.parametrize("anchor", [AT_NINE.replace(hour=h) for h in (9, 14, 22)])
@pytest.mark.parametrize("lang, text, hour, rest", [
    # a count
    ("en", "every friday table for 4 until 10 pm", 22, "table for 4 until"),
    ("en", "every friday take 2 until 10 pm", 22, "take 2 until"),
    ("en", "take 2 until 10 pm every friday", 22, "take 2 until"),
    ("en", "every friday party of 4 until 10 pm", 22, "party of 4 until"),
    ("en", "every friday with 3 until 10 pm", 22, "with 3 until"),
    ("en", "every friday no more than 2 until 10 pm", 22, "no more than 2 until"),
    ("en", "every friday $4 until 9 pm", 21, "4 until"),
    ("de", "jeden Freitag Tisch für 4 bis 22 Uhr", 22, "Tisch für 4 bis"),
    ("de", "jeden Freitag nimm 2 bis 22 Uhr", 22, "nimm 2 bis"),
    ("nl", "elke vrijdag neem 2 tot 22 uur", 22, "neem 2 tot"),
    ("sv", "varje fredag bord för 4 till 20:00", 20, "bord för 4 till"),
    ("sv", "varje fredag ta 2 till 20:00", 20, "ta 2 till"),
    ("da", "hver fredag bord til 4 til 20:00", 20, "bord til 4 til"),
    ("nb", "hver fredag bord til 6 til 19:00", 19, "bord til 6 til"),
    ("pl", "w każdy piątek weź 2 do 20:00", 20, "w weź 2 do"),
    ("ru", "каждую пятницу прими 2 до 20:00", 20, "прими 2 до"),
    # a name
    ("en", "every friday table 4 until 9 pm", 21, "table 4 until"),
    ("en", "bus 7 until 9 pm every friday", 21, "bus 7 until"),
    ("en", "every friday evening bus 7 until 9 pm", 21, "evening bus 7 until"),
    ("en", "every friday bus no. 7 until 9 pm", 21, "bus no. 7 until"),
    ("en", "#4 until 9 pm every friday", 21, "4 until"),
    ("en", "every friday gate B-4 until 9 pm", 21, "gate B-4 until"),
    ("de", "jeden Freitag Raum 4 bis 18 Uhr", 18, "Raum 4 bis"),
    ("fr", "tous les vendredis salle 4 jusqu'à 10h", 10, "salle 4 jusqu'à"),
    ("es", "todos los viernes sala 3 hasta las 10:00", 10, "sala 3 hasta"),
    ("pt", "todas as sextas sala 3 até às 10h", 10, "sala 3 até"),
])
def test_a_number_behind_another_word(lang, text, hour, rest, anchor):
    """Only the last clock is a clock."""
    assert rule_of(text, lang, anchor) == (f"FREQ=WEEKLY;BYDAY=FR;BYHOUR={hour}", rest)
    assert extract_event(text, lang, anchor).span.start_datetime == datetime(
        2026, 3, 6, hour)


@pytest.mark.parametrize("text, hour, minute", [
    ("every friday table 4 to 9 pm", 20, 56),
    ("table 4 to 9 pm every friday", 20, 56),
    ("every friday bus 7 to 9 pm", 20, 53),
    ("every friday for 4 to 9 pm", 20, 56),
])
def test_minutes_behind_another_word(text, hour, minute):
    assert rule_of(text, "en")[0] == (
        f"FREQ=WEEKLY;BYDAY=FR;BYHOUR={hour};BYMINUTE={minute}")


# an alarm rings once: "5 to 7 am" is five minutes to seven
@pytest.mark.parametrize("anchor", [AT_NINE.replace(hour=h) for h in (9, 14, 22)])
@pytest.mark.parametrize("lang, text, rule, rest", [
    ("en", "wake me up every weekday 5 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=55", "wake me up"),
    ("en", "wake me up every weekday morning 5 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=55", "wake me up morning"),
    ("en", "set an alarm every weekday 5 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=55", "set an alarm"),
    ("en", "alarm every monday 5 to 8 am", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=55", "alarm"),
    ("en", "wake me every saturday 10 to 11 am",
     "FREQ=WEEKLY;BYDAY=SA;BYHOUR=10;BYMINUTE=50", "wake me"),
    ("en", "remind me every friday 10 to 5 pm to go home",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=16;BYMINUTE=50", "remind me to go home"),
    ("en", "remind me every day 5 to 9 pm to take my pills",
     "FREQ=DAILY;BYHOUR=20;BYMINUTE=55", "remind me to take my pills"),
    ("en", "remind me every day 10 to 6 pm", "FREQ=DAILY;BYHOUR=17;BYMINUTE=50", "remind me"),
    ("en", "get me up every weekday 5 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=55", "get me up"),
    ("en", "get up and dance class every monday 5 to 7 pm",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17", "get up and dance class"),
    ("en", "remind me every weekday 5 to 7 o'clock",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=6;BYMINUTE=55", "remind me o'clock"),
    ("hr", "probudi me svaki dan 5 do 7 ujutro", "FREQ=DAILY;BYHOUR=6;BYMINUTE=55",
     "probudi me"),
    ("hr", "podsjeti me svaki petak 10 do 5 popodne",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=16;BYMINUTE=50", "podsjeti me"),
    ("hr", "podsjetnik svaki petak 5 do 7 navečer",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=55", "podsjetnik"),
    ("hr", "alarm svaki dan 5 do 7 ujutro", "FREQ=DAILY;BYHOUR=6;BYMINUTE=55", "alarm"),
    ("cs", "vzbuď mě každý den 5 do 7 ráno", "FREQ=DAILY;BYHOUR=6;BYMINUTE=55",
     "vzbuď mě"),
    ("cs", "probuď mě každé pondělí 10 do 8 ráno",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=50", "probuď mě"),
    ("cs", "připomeň mi každý pátek 10 do 5 odpoledne",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=16;BYMINUTE=50", "připomeň mi"),
    ("cs", "nastav budík každý den 5 do 7 ráno", "FREQ=DAILY;BYHOUR=6;BYMINUTE=55",
     "nastav budík"),
    ("cs", "připomínka každý pátek 5 do 7 večer",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=55", "připomínka"),
    # the rule reads no range here, so Irish has no list
    ("ga", "dúisigh mé gach lá 5 go dtí 7 r.n.", "FREQ=DAILY;BYHOUR=6;BYMINUTE=55",
     "dúisigh mé"),
    # nobody counts nine minutes, and 17:00 has no minutes before it
    ("en", "remind me every day 9 to 5 pm", "FREQ=DAILY;BYHOUR=9", "remind me"),
    ("en", "remind me every day 10 to 17:00", "FREQ=DAILY;BYHOUR=10", "remind me"),
    ("en", "remind me every day 5-9 pm", "FREQ=DAILY;BYHOUR=17", "remind me"),
    ("hr", "svaki petak 5 do 7 navečer", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=17", ""),
    ("cs", "každý pátek 5 do 7 večer", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=17", ""),
    ("cs", "připomeň mi každý den 9 do 5 odpoledne", "FREQ=DAILY;BYHOUR=9", "připomeň mi"),
    ("en", "gym every weekday 5 to 7 am",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=5", "gym"),
])
def test_an_alarm_rings_once(lang, text, rule, rest, anchor):
    assert rule_of(text, lang, anchor) == (rule, rest)


# one row for each word of clause_ring_once.voc that is not above
@pytest.mark.parametrize("anchor", [AT_NINE.replace(hour=h) for h in (9, 14, 22)])
@pytest.mark.parametrize("lang, text", [
    ("en", "i want to be woken every day 5 to 7 am"),
    ("en", "would you mind waking me up every day 5 to 7 am"),
    ("en", "i want to be reminded every day 5 to 7 am"),
    ("en", "would you mind reminding me every day 5 to 7 am"),
    ("en", "can you notify me every day 5 to 7 am"),
    ("en", "i want to be notified every day 5 to 7 am"),
    ("en", "send me a notification every day 5 to 7 am"),
    ("en", "send notifications every day 5 to 7 am"),
    ("en", "can you alert me every day 5 to 7 am"),
    ("en", "can you alert us every day 5 to 7 am"),
    ("en", "i want to be alerted every day 5 to 7 am"),
    ("en", "can you ring me every day 5 to 7 am"),
    ("en", "can you ring us every day 5 to 7 am"),
    ("en", "can you get me up every day 5 to 7 am"),
    ("en", "can you get us up every day 5 to 7 am"),
    ("hr", "možeš li me probuditi svaki dan 5 do 7 ujutro"),
    ("hr", "hoću da me probudiš svaki dan 5 do 7 ujutro"),
    ("hr", "budi me svaki dan 5 do 7 ujutro"),
    ("hr", "budi nas svaki dan 5 do 7 ujutro"),
    ("hr", "budite me svaki dan 5 do 7 ujutro"),
    ("hr", "budite nas svaki dan 5 do 7 ujutro"),
    ("hr", "možete li me buditi svaki dan 5 do 7 ujutro"),
    ("hr", "možeš li me podsjetiti svaki dan 5 do 7 ujutro"),
    ("hr", "hoću da me podsjetiš svaki dan 5 do 7 ujutro"),
    ("hr", "obavijesti me svaki dan 5 do 7 ujutro"),
    ("hr", "obavijesti nas svaki dan 5 do 7 ujutro"),
    ("hr", "molim vas obavijestite me svaki dan 5 do 7 ujutro"),
    ("hr", "možeš li me obavijestiti svaki dan 5 do 7 ujutro"),
    ("hr", "hoću da me obavijestiš svaki dan 5 do 7 ujutro"),
    ("hr", "pošalji mi obavijest svaki dan 5 do 7 ujutro"),
    ("hr", "upozori me svaki dan 5 do 7 ujutro"),
    ("hr", "upozorite me svaki dan 5 do 7 ujutro"),
    ("hr", "možeš li me upozoriti svaki dan 5 do 7 ujutro"),
    ("hr", "hoću da me upozoriš svaki dan 5 do 7 ujutro"),
    ("cs", "můžeš mě vzbudit každý den 5 do 7 ráno"),
    ("cs", "vzbudíš mě každý den 5 do 7 ráno"),
    ("cs", "vzbudíte mě každý den 5 do 7 ráno"),
    ("cs", "můžete mě probudit každý den 5 do 7 ráno"),
    ("cs", "probudíš mě každý den 5 do 7 ráno"),
    ("cs", "probudíte mě každý den 5 do 7 ráno"),
    ("cs", "buď mě každý den 5 do 7 ráno"),
    ("cs", "buďte mě každý den 5 do 7 ráno"),
    ("cs", "můžeš mě budit každý den 5 do 7 ráno"),
    ("cs", "můžeš mi připomenout každý den 5 do 7 ráno"),
    ("cs", "připomeneš mi každý den 5 do 7 ráno"),
    ("cs", "připomenete mi každý den 5 do 7 ráno"),
    ("cs", "upozorni mě každý den 5 do 7 ráno"),
    ("cs", "upozorněte mě každý den 5 do 7 ráno"),
    ("cs", "můžeš mě upozornit každý den 5 do 7 ráno"),
    ("cs", "upozorníš mě každý den 5 do 7 ráno"),
    ("cs", "upozorníte mě každý den 5 do 7 ráno"),
    ("cs", "pošli mi upozornění každý den 5 do 7 ráno"),
])
def test_each_form_of_a_request_rings_once(lang, text, anchor):
    assert rule_of(text, lang, anchor)[0] == "FREQ=DAILY;BYHOUR=6;BYMINUTE=55"


# the same words in another role: the range starts at 17:00
@pytest.mark.parametrize("anchor", [AT_NINE.replace(hour=h) for h in (9, 14, 22)])
@pytest.mark.parametrize("lang, text", [
    ("en", "ring training every day 5 to 7 pm"),
    ("en", "alert level meeting every day 5 to 7 pm"),
    ("en", "waking hours of the baby every day 5 to 7 pm"),
    ("hr", "budi kod kuće svaki dan 5 do 7 navečer"),
    ("hr", "čitanje obavijesti svaki dan 5 do 7 navečer"),
    ("cs", "buď doma každý den 5 do 7 večer"),
])
def test_the_word_of_a_request_in_another_role(lang, text, anchor):
    assert rule_of(text, lang, anchor)[0] == "FREQ=DAILY;BYHOUR=17"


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
    ("en", "yoga every friday 7 to 9 pm", FRIDAY + "BYHOUR=19", "yoga",
     (6, 19, 0), (6, 21, 0)),
    ("en", "every friday yoga, 7 to 9 pm", FRIDAY + "BYHOUR=19", "yoga",
     (6, 19, 0), (6, 21, 0)),
    ("en", "every friday yoga 7 pm to 9 pm", FRIDAY + "BYHOUR=19", "yoga",
     (6, 19, 0), (6, 21, 0)),
    ("en", "every friday: 7 to 9 pm", FRIDAY + "BYHOUR=19", "", (6, 19, 0), (6, 21, 0)),
    ("en", "every friday seven thirty to nine pm", FRIDAY + "BYHOUR=19;BYMINUTE=30", "",
     (6, 19, 30), (6, 21, 0)),
    ("en", "every friday 20 to 22:00", FRIDAY + "BYHOUR=20", "", (6, 20, 0), (6, 22, 0)),
    ("en", "every friday 9 until 5 pm", FRIDAY + "BYHOUR=9", "", (6, 9, 0), (6, 17, 0)),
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
    ("de", "Yoga jeden Freitag 18 bis 20 Uhr", FRIDAY + "BYHOUR=18", "Yoga",
     (6, 18, 0), (6, 20, 0)),
    ("sv", "varje fredag 18 till 20:00", FRIDAY + "BYHOUR=18", "",
     (6, 18, 0), (6, 20, 0)),
    ("ru", "каждую пятницу 9 до 17:00", FRIDAY + "BYHOUR=9", "", (6, 9, 0), (6, 17, 0)),
    ("fr", "tous les vendredis 9 jusqu'à 17h", FRIDAY + "BYHOUR=9", "",
     (6, 9, 0), (6, 17, 0)),
    ("es", "todos los viernes 9 hasta las 17:00", FRIDAY + "BYHOUR=9", "",
     (6, 9, 0), (6, 17, 0)),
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
    ("en", "every friday night from 10 to 6 am", FRIDAY + "BYHOUR=22", "",
     (6, 22, 0), (7, 6, 0)),
    ("en", "every friday evening from 10 to 1 am", FRIDAY + "BYHOUR=22", "",
     (6, 22, 0), (7, 1, 0)),
    ("de", "jeden Freitag Abend 10 bis 1 Uhr", FRIDAY + "BYHOUR=22", "",
     (6, 22, 0), (7, 1, 0)),
    ("nl", "elke vrijdagavond 10 tot 1 uur", FRIDAY + "BYHOUR=22", "",
     (6, 22, 0), (7, 1, 0)),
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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="chronologia#2548")
@pytest.mark.parametrize("text, hour", [
    ("every friday night 10 to 6 am", 22),
    ("every friday night 11 to 2 am", 23),
    ("every friday evening 10 to 1 am", 22),
])
def test_a_number_before_the_to_at_night(text, hour):
    assert rule_of(text, "en") == (FRIDAY + f"BYHOUR={hour}", "")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="chronologia#2558")
@pytest.mark.parametrize("lang, text, rule, rest", [
    ("en", "every friday yoga 7 to 9 pm", FRIDAY + "BYHOUR=19", "yoga"),
    ("en", "gym 6 to 8 pm every weekday", WEEKDAYS + "BYHOUR=18", "gym"),
    ("en", "every friday work 9 to 5 pm", FRIDAY + "BYHOUR=9", "work"),
    ("de", "jeden Freitag Yoga 18 bis 20 Uhr", FRIDAY + "BYHOUR=18", "Yoga"),
    ("nl", "elke vrijdag yoga 18 tot 20 uur", FRIDAY + "BYHOUR=18", "yoga"),
    ("sv", "varje fredag träning 18 till 20:00", FRIDAY + "BYHOUR=18", "träning"),
])
def test_an_hour_behind_an_activity(lang, text, rule, rest):
    """The form of "take 2 to 9 pm"."""
    assert rule_of(text, lang) == (rule, rest)


#: In these languages "to" is "at" too. The day in march 2026 and the clock where the event
#: starts, and the hours and the minutes that it lasts.
AT_AND_NOT_TO = [
    # a count before "at"
    ("fr", "tous les vendredis table pour 4 à 20h", FRIDAY + "BYHOUR=20", "table pour 4",
     (6, 20, 0), (1, 0)),
    ("fr", "tous les mardis ligne 5 à 8h", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=8", "ligne 5",
     (10, 8, 0), (1, 0)),
    ("es", "todos los viernes mesa para 4 a las 21:00", FRIDAY + "BYHOUR=21",
     "mesa para 4", (6, 21, 0), (1, 0)),
    ("es", "cada martes mesa para dos a las 9 de la noche",
     "FREQ=WEEKLY;BYDAY=TU;BYHOUR=21", "mesa para dos", (10, 21, 0), (1, 0)),
    ("it", "ogni sabato cena per 6 alle 20:00", "FREQ=WEEKLY;BYDAY=SA;BYHOUR=20",
     "cena per 6", (7, 20, 0), (1, 0)),
    ("pt", "todas as terças sala 3 às 10h", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=10", "sala 3",
     (10, 10, 0), (1, 0)),
    ("gl", "todos os venres mesa para 4 ás 21:00", FRIDAY + "BYHOUR=21", "mesa para 4",
     (6, 21, 0), (1, 0)),
    ("ro", "în fiecare vineri masă pentru 4 la 21:00", FRIDAY + "BYHOUR=21",
     "masă pentru 4", (6, 21, 0), (1, 0)),
    # a list of hours
    ("fr", "tous les jours à 8h à 14h et à 20h", "FREQ=DAILY;BYHOUR=8,14,20", "",
     (4, 8, 0), (1, 0)),
    ("es", "todos los días a las 8:00 a las 14:00 y a las 20:00",
     "FREQ=DAILY;BYHOUR=8,14,20", "", (4, 8, 0), (1, 0)),
    ("it", "ogni giorno alle 8:00 alle 14:00 e alle 20:00", "FREQ=DAILY;BYHOUR=8,14,20",
     "", (4, 8, 0), (1, 0)),
    ("pt", "todos os dias às 8h às 14h e às 20h", "FREQ=DAILY;BYHOUR=8,14,20", "",
     (4, 8, 0), (1, 0)),
    ("ca", "cada dia a les 8:00 a les 14:00 i a les 20:00", "FREQ=DAILY;BYHOUR=8,14,20",
     "", (4, 8, 0), (1, 0)),
    ("gl", "todos os días ás 8:00 ás 14:00 e ás 20:00", "FREQ=DAILY;BYHOUR=8,14,20", "",
     (4, 8, 0), (1, 0)),
    ("ro", "zilnic la 8:00 la 14:00 și la 20:00", "FREQ=DAILY;BYHOUR=8,14,20", "",
     (4, 8, 0), (1, 0)),
]
#: Two written clocks.
AT_AND_TO_RANGES = [
    ("fr", "tous les vendredis 18h30 à 20h", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("fr", "tous les vendredis midi à 14h", FRIDAY + "BYHOUR=12", "", (6, 12, 0), (2, 1)),
    ("es", "todos los viernes 18:30 a las 20:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("it", "ogni venerdì 18:30 alle 20:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("pt", "todas as sextas 18h30 às 20h", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("ca", "cada divendres 18:30 a les 20:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("gl", "todos os venres 18:30 ás 20:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
    ("ro", "în fiecare vineri 18:30 la 20:00", FRIDAY + "BYHOUR=18;BYMINUTE=30", "",
     (6, 18, 30), (1, 31)),
]


# before the first hour of each rule
AT_SEVEN = datetime(2026, 3, 4, 7)


@pytest.mark.parametrize("lang, text, rule, rest, start, length",
                         AT_AND_NOT_TO + AT_AND_TO_RANGES)
def test_a_to_that_is_an_at(lang, text, rule, rest, start, length):
    """The word joins two written clocks only, and not behind another "at"."""
    assert rule_of(text, lang, AT_SEVEN) == (rule, rest)
    span = extract_event(text, lang, AT_SEVEN).span
    hours, minutes = length
    assert span.start_datetime == datetime(2026, 3, *start)
    assert span.end - span.start == timedelta(hours=hours, minutes=minutes)


@pytest.mark.parametrize("lang, text, rule, start", [
    (lang, text, rule, start) for lang, text, rule, _, start, _ in AT_AND_NOT_TO])
def test_each_reader_has_the_hours(lang, text, rule, start):
    hours = [int(h) for h in rule.rsplit("=", 1)[1].split(",")]
    assert [m.span.start.hour for m in extract_timespans(text, lang, AT_SEVEN)] == hours
    for read in (extract_timespan(text, lang, AT_SEVEN),
                 extract_candidates(text, lang, AT_SEVEN)[0]):
        assert (read.span.start.hour, read.span.start.minute) == start[1:]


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
