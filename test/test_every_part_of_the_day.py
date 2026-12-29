"""A part of every day with a clock is a daily rule: "every morning at 7" is "every day at
7 in the morning".  A range of hours starts the rule.  With no clock there is no hour to
give, and no rule.
"""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got if got is None else (
        got[0].to_string().removeprefix("RRULE:"), got[1])


@pytest.mark.parametrize("text, lang, hour", [
    ("every morning at seven", "en", 7),
    ("at seven every morning", "en", 7),
    ("every evening at 8", "en", 20),
    ("at 8 every evening", "en", 20),
    ("every night at 10", "en", 22),
    ("every night at 2", "en", 2),
    ("every night at 12", "en", 0),
    ("jeden Morgen um 7 Uhr", "de", 7),
    ("um 7 Uhr jeden Morgen", "de", 7),
    ("jeden Abend um 8 Uhr", "de", 20),
    ("elke ochtend om zeven uur", "nl", 7),
    ("elke avond om 8 uur", "nl", 20),
    ("tous les matins à 7 heures", "fr", 7),
    ("tous les soirs à 8 heures", "fr", 20),
    ("chaque matin à sept heures", "fr", 7),
    ("todas las mañanas a las siete", "es", 7),
    ("todas las noches a las 10", "es", 22),
    ("cada mañana a las 7", "es", 7),
    ("todas as manhãs às 8", "pt", 8),
    ("todas as noites às 10", "pt", 22),
    ("ogni mattina alle 7", "it", 7),
    ("ogni sera alle 8", "it", 20),
    ("каждое утро в 7", "ru", 7),
    ("varje morgon klockan sju", "sv", 7),
    ("hver morgen klokken syv", "nb", 7),
    ("hver morgen klokken syv", "da", 7),
    ("cada matí a les 7", "ca", 7),
    ("cada nit a les 10", "ca", 22),
    ("cada mañá ás 7", "gl", 7),
    ("každé ráno v 7", "cs", 7),
    ("minden reggel 7-kor", "hu", 7),
    ("minden reggel hétkor", "hu", 7),
    ("minden reggel hét órakor", "hu", 7),
    ("her sabah saat yedi", "tr", 7),
    ("her sabah yedide", "tr", 7),
    ("her akşam 8", "tr", 20),
    ("every morning seven o'clock", "en", 7),
    ("jeden Morgen sieben Uhr", "de", 7),
    ("elke avond om 8 uur", "nl", 20),
    ("tous les soirs à 8h", "fr", 20),
    # nobody sleeps 20 hours each evening
    ("tous les soirs 20h", "fr", 20),
    ("her akşam 8", "tr", 20),
    ("her sabah 7", "tr", 7),
    ("todas las noches 22h", "es", 22),
    ("elke avond 20 uur", "nl", 20),
    # "kl." has a full stop
    ("hver aften kl. 22", "da", 22),
    ("varje kväll kl. 8", "sv", 20),
    ("hver kveld kl. 8", "nb", 20),
    ("κάθε πρωί στις 7", "el", 7),
])
def test_a_part_of_every_day(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang", [
    ("every night at {}", "en"),
    ("ogni notte alle {}", "it"),
    ("elke nacht om {} uur", "nl"),
    ("varje natt klockan {}", "sv"),
    ("hver nat klokken {}", "da"),
    ("hver natt klokken {}", "nb"),
])
@pytest.mark.parametrize("said, hour", [(9, 21), (10, 22), (11, 23), (3, 3)])
def test_nine_to_eleven_of_the_night_is_the_evening(text, lang, said, hour):
    assert rule(text.format(said), lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, hour", [
    ("every morning at 7 am", "en", 7),
    ("every morning at 7am", "en", 7),
    ("every evening at 8 pm", "en", 20),
    ("tous les matins à 7 heures du matin", "fr", 7),
    ("cada mañana a las 7 de la mañana", "es", 7),
])
@pytest.mark.xfail(strict=True, reason="#2333: a clock with its own half of the day "
                                       "behind the part of the day gives no rule")
def test_a_clock_with_its_own_half_of_the_day(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, expected", [
    ("wake me up every morning at 7:30",
     ("FREQ=DAILY;BYHOUR=7;BYMINUTE=30", "wake me up")),
    ("every morning at 7 until friday",
     ("FREQ=DAILY;UNTIL=20170630T070000;BYHOUR=7", "")),
    ("every morning at 7 until the end of june",
     ("FREQ=DAILY;UNTIL=20170630T070000;BYHOUR=7", "")),
    ("every morning on weekdays at 7",
     ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7", "every morning")),
    ("mornings at 8", ("FREQ=DAILY;BYHOUR=8", "")),
    ("evenings at 8", ("FREQ=DAILY;BYHOUR=20", "")),
    ("weekday mornings at 8", ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=8", "")),
    # the small hours of a night are the next day
    ("monday nights at 2", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
    ("at 2 monday nights", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
    ("weekday nights at 12", ("FREQ=WEEKLY;BYDAY=TU,WE,TH,FR,SA;BYHOUR=0", "")),
    ("monday evenings at 8", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=20", "")),
])
def test_a_rule_with_more_words(text, expected):
    assert rule(text, "en") == expected


@pytest.mark.parametrize("text, lang", [
    ("every morning", "en"),
    ("jeden Morgen", "de"),
    ("tous les matins", "fr"),
    ("every morning i run", "en"),
    ("every morning until friday", "en"),
    ("cada mañana", "es"),
    ("every morning at 7 pm", "en"),
    ("every morning and evening at 8", "en"),
    ("at 8 every morning and evening", "en"),
    ("every night until tonight at 8", "en"),
    ("i swim every morning, at 8 i eat", "en"),
    ("two mornings at 8", "en"),
    # a number word with no "at" and no clock word counts the next word
    ("her akşam bir film izlerim", "tr"),
    ("her sabah iki yumurta yerim", "tr"),
    ("Her akşam, bir bülbül bizim için şarkı söyledi.", "tr"),
    ("minden este egy film", "hu"),
    ("minden reggel két tojás", "hu"),
    # an hour word that is a unit of time, with no "at", can be a length
    ("elke nacht 8 uur slapen", "nl"),
    ("elke avond een uur lezen", "nl"),
    ("elke avond 8 uur", "nl"),
    ("tous les soirs 2 heures de télé", "fr"),
    ("je dors 8 heures toutes les nuits", "fr"),
    ("každý večer 2 hodiny čtení", "cs"),
    ("каждое утро 2 часа спорта", "ru"),
    ("her sabah 2 saat spor", "tr"),
    ("todas as noites 8h de sono", "pt"),
    # "9 to 11" can be nine minutes before 11
    ("every morning 9 to 11", "en"),
    ("mornings 9 to 11", "en"),
    ("every morning at 9 to 11", "en"),
    ("friday nights 8 to 10", "en"),
    # a count
    ("every evening 7-9 pills", "en"),
    ("tous les soirs 8h-10h de sommeil", "fr"),
    # the hours are in another part of the day
    ("every morning from 7 pm to 9 pm", "en"),
    ("every morning from monday to friday", "en"),
    ("je marche 1h15 tous les matins", "fr"),
    ("tous les soirs 1h30 de sport", "fr"),
    ("toutes les nuits 7h30 de sommeil", "fr"),
    ("durmo 7h30 todas as noites", "pt"),
    ("duermo 7h30 todas las noches", "es"),
    ("tous les matins 7h15", "fr"),
    ("her sabah 2 yumurta yerim", "tr"),
    ("her akşam 1 film izlerim", "tr"),
    ("minden reggel 2 tojást eszem", "hu"),
    # the night of a list of days has its small hours on other days
    ("todas las noches a las 2 de lunes a viernes", "es"),
    ("mornings and evenings at 8", "en"),
    ("mornings or evenings at 8", "en"),
    # the adverb opens the text or stands behind one weekday
    ("tuesday and thursday evenings at 7", "en"),
    ("monday, wednesday and friday evenings at 8", "en"),
    ("weekend mornings at 10", "en"),
    ("christmas mornings at 8", "en"),
    ("june mornings at 7", "en"),
    ("some mornings at 7", "en"),
    ("a few evenings at 8", "en"),
    ("we spent nights at 3 hotels", "en"),
    ("the hotel charges nights at 3 different rates", "en"),
    ("i work nights at 7 eleven", "en"),
    # one date
    ("abends um 8", "de"),
    ("'s avonds om 8 uur", "nl"),
])
def test_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.xfail(strict=True, reason="#2337: a night word before a clock puts the "
                                       "hours 1 to 5 in the afternoon")
def test_the_small_hours_of_a_catalan_night():
    assert rule("cada nit a les 2", "ca") == ("FREQ=DAILY;BYHOUR=2", "")


MONTH_BEHIND_A_PART = [
    ("en", "every morning in june at 7", 7),
    ("en", "every evening in june at 7", 19),
    ("en", "every night in june at 10", 22),
    ("de", "jeden Morgen im Juni um 7 Uhr", 7),
    ("de", "jeden Abend im Juni um 7 Uhr", 19),
    ("fr", "tous les matins en juin à 7h", 7),
    ("fr", "tous les soirs en juin à 7h", 19),
    ("es", "todas las mañanas en junio a las 7", 7),
    ("es", "todas las noches en junio a las 10", 22),
    ("pt", "todas as manhãs em junho às 7", 7),
    ("pt", "todas as noites em junho às 10", 22),
    ("it", "ogni mattina a giugno alle 7", 7),
    ("it", "ogni sera a giugno alle 7", 19),
    ("nl", "elke ochtend in juni om 7 uur", 7),
    ("nl", "elke avond in juni om 7 uur", 19),
    ("gl", "todas as mañás en xuño ás 7", 7),
    ("gl", "todas as noites en xuño ás 10", 22),
]


@pytest.mark.parametrize("lang, text, hour", MONTH_BEHIND_A_PART)
def test_a_part_of_every_day_in_a_month(lang, text, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYMONTH=6;BYHOUR={hour}", "")


@pytest.mark.xfail(strict=True, reason="#2443: a period between the part of the day and "
                                       "its clock is not read")
@pytest.mark.parametrize("text, until", [
    ("every morning until july at 7", "20170701"),
    ("every morning until december at 7", "20171201"),
    ("every morning from july to august at 7", "20170901"),
])
def test_a_part_of_every_day_up_to_a_month(text, until):
    assert rule(text, "en") == (f"FREQ=DAILY;UNTIL={until}T000000;BYHOUR=7", "")


@pytest.mark.parametrize("text, expected", [
    ("every june at 7", ("FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=1;BYHOUR=7", "")),
    ("every year in june at 7", ("FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=1;BYHOUR=7", "")),
    ("every june 5 at 7", ("FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=5;BYHOUR=7", "")),
    ("every year on june 5 in the morning",
     ("FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=5", "in the morning")),
    ("every first monday in june", ("FREQ=MONTHLY;BYDAY=1MO", "in june")),
])
def test_a_yearly_date_stays(text, expected):
    assert rule(text, "en") == expected


@pytest.mark.parametrize("now", [9, 14, 22])
@pytest.mark.parametrize("lang, text, month, day, hour", [
    ("en", "every morning in march at 7", 3, 1, 7),
    ("en", "wake me up every morning in august at 6", 8, 1, 6),
    ("en", "every evening in december at 7", 12, 1, 19),
    # "morgen", "mañana" and "mañá" also mean tomorrow
    ("de", "jeden Morgen im März um 7 Uhr", 3, 1, 7),
    ("de", "weck mich jeden Morgen im August um 6 Uhr", 8, 1, 6),
    ("nl", "elke morgen in maart om 7 uur", 3, 1, 7),
    ("es", "cada mañana de agosto a las 7", 8, 1, 7),
    ("gl", "cada mañá en decembro ás 7", 12, 1, 7),
    ("no", "hver morgen i mars kl. 7", 3, 1, 7),
    # the date names its day
    ("de", "jeden Abend am 24. Dezember um 18 Uhr", 12, 24, 18),
    ("es", "cada mañana del 6 de enero a las 8", 1, 6, 8),
])
def test_the_event_lies_in_the_month(lang, text, month, day, hour, now):
    start = extract_event(text, lang, datetime(2026, 6, 1, now)).span.start.datetime()
    assert start == datetime(2026 + (month < 6), month, day, hour)


@pytest.mark.parametrize("lang, text, month, day", [
    ("en", "every night of december 31", 12, 31),
    ("en", "every evening of the 4th of july", 7, 4),
    ("en", "every morning of june 5", 6, 5),
    ("de", "jeden Abend am 24. Dezember", 12, 24),
    ("fr", "chaque soir du 24 décembre", 12, 24),
    ("es", "cada noche del 31 de diciembre", 12, 31),
    ("pt", "todas as noites de 24 de dezembro", 12, 24),
    ("it", "ogni sera del 24 dicembre", 12, 24),
    ("nl", "elke avond op 5 december", 12, 5),
    ("gl", "todas as noites do 24 de decembro", 12, 24),
])
def test_a_part_of_one_day_is_yearly(lang, text, month, day):
    assert rule(text, lang) == (f"FREQ=YEARLY;BYMONTH={month};BYMONTHDAY={day}", "")


@pytest.mark.xfail(strict=True, reason="#2458: a month with no clock beside the part of "
                                       "the day is read as the first day of that month")
@pytest.mark.parametrize("lang, text", [
    ("en", "every morning in march"),
    ("de", "jeden Morgen im März"),
    ("fr", "tous les soirs en mars"),
    ("es", "cada mañana en marzo"),
    ("pt", "todas as noites em março"),
    ("it", "ogni sera a marzo"),
    ("nl", "elke morgen in maart"),
    ("gl", "cada mañá en marzo"),
])
def test_a_part_of_every_day_in_a_month_with_no_clock(lang, text):
    assert rule(text, lang) is None


def test_the_event_starts_at_the_hour():
    start = extract_event("yoga every evening at 8", "en", ANCHOR).span.start
    assert (start.month, start.day, start.hour) == (6, 27, 20)


@pytest.mark.parametrize("text, lang, hour, minute", [
    ("every morning ten to seven", "en", 6, 50),
    ("every evening at 10 past 7", "en", 19, 10),
    ("jeden Abend um 5 vor 8", "de", 19, 55),
    ("elke avond om 10 voor 8", "nl", 19, 50),
    ("tous les soirs 20h30", "fr", 20, 30),
    ("à 7h15 tous les matins", "fr", 7, 15),
])
def test_minutes_before_or_after_the_hour(text, lang, hour, minute):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour};BYMINUTE={minute}", "")


@pytest.mark.parametrize("text, lang, days, hour", [
    ("todas las noches a las 10 de lunes a viernes", "es", "MO,TU,WE,TH,FR", 22),
    ("a las 10 todas las noches de lunes a viernes", "es", "MO,TU,WE,TH,FR", 22),
    ("todas las tardes a las 5 de lunes a jueves", "es", "MO,TU,WE,TH", 17),
    ("todas las mañanas a las 7 de lunes a viernes", "es", "MO,TU,WE,TH,FR", 7),
    ("todas as noites às 10 de segunda a sexta", "pt", "MO,TU,WE,TH,FR", 22),
    ("cada tarde ás 5 de luns a venres", "gl", "MO,TU,WE,TH,FR", 17),
    ("every evening at 8 from monday to friday", "en", "MO,TU,WE,TH,FR", 20),
])
def test_a_part_of_the_day_on_a_range_of_days(text, lang, days, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYDAY={days};BYHOUR={hour}", "")


# the adverbs join no date to a clock
@pytest.mark.parametrize("text, start, rest", [
    ("summer evenings at 8", (2026, 6, 1, 20), "summer evenings"),
    ("june evenings at 8", (2026, 6, 1, 0), "evenings at 8"),
    ("winter evenings at 7", (2026, 12, 1, 0), "evenings at 7"),
    ("friday nights in june", (2026, 6, 5, 0), "nights in june"),
])
def test_the_span_of_an_adverb(text, start, rest):
    got = extract_timespan(text, "en", datetime(2026, 6, 1, 9))
    assert (got.span.start.datetime(), got.remainder) == (datetime(*start), rest)


def test_the_mentions_of_monday_evenings():
    got = extract_timespans("monday evenings at 8", "en", datetime(2026, 6, 1, 9))
    assert datetime(2026, 6, 1, 20) in [m.span.start.datetime() for m in got]


@pytest.mark.parametrize("text, lang, start, end", [
    ("every evening 19:00 to 21:00", "en", 19, 21),
    ("every evening 19:00 until 21:00", "en", 19, 21),
    ("every evening 19:00 - 21:00", "en", 19, 21),
    ("every evening at 7-9", "en", 19, 21),
    ("mornings at 9-11", "en", 9, 11),
    ("every morning 9:00 to 11:00", "en", 9, 11),
    ("jeden Abend 19:00 bis 21:00", "de", 19, 21),
    ("elke avond 19:00 tot 21:00", "nl", 19, 21),
    ("her akşam 19:00 - 21:00", "tr", 19, 21),
    ("varje kväll kl 19-21", "sv", 19, 21),
    ("hver aften kl 19-21", "da", 19, 21),
    ("hver kveld kl 19-21", "nb", 19, 21),
])
def test_a_range_of_hours_is_one_event(text, lang, start, end):
    anchor = datetime(2026, 6, 1, 8)
    got = extract_recurrence(text, lang, anchor)
    assert (got.recurrence.to_string(), got.remainder) == (f"FREQ=DAILY;BYHOUR={start}", "")
    # a range holds the minute of its last clock
    span = extract_event(text, lang, anchor).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2026, 6, 1, start), datetime(2026, 6, 1, end, 1))


@pytest.mark.parametrize("text, lang, start, minutes", [
    ("every morning from 7 to 9", "en", "BYHOUR=7", 120),
    ("from 7 to 9 every morning", "en", "BYHOUR=7", 120),
    ("every morning between 7 and 9", "en", "BYHOUR=7", 120),
    ("every morning from 7:30 to 9", "en", "BYHOUR=7;BYMINUTE=30", 90),
    ("every morning from 9 to 5", "en", "BYHOUR=9", 480),
    ("every morning 9:30 to 11", "en", "BYHOUR=9;BYMINUTE=30", 90),
    ("every afternoon from 12 to 3", "en", "BYHOUR=12", 180),
    # the evening opens at 18:00, and "from 5" is before it
    ("every evening from 5 to 7", "en", "BYHOUR=17", 120),
    ("every evening from 7 to 9", "en", "BYHOUR=19", 120),
    ("every evening from 7 pm to 9 pm", "en", "BYHOUR=19", 120),
    ("every evening from 8 to 12", "en", "BYHOUR=20", 240),
    ("every evening from 8 to 21:00", "en", "BYHOUR=20", 60),
    ("every evening 19:00-21:00", "en", "BYHOUR=19", 120),
    ("every evening 7-9", "en", "BYHOUR=19", 120),
    ("every night from 10 to 2", "en", "BYHOUR=22", 240),
    ("every night from 12 to 5", "en", "BYHOUR=0", 300),
    ("every night from 1 am to 5 am", "en", "BYHOUR=1", 240),
    ("every night from 01:00 to 05:00", "en", "BYHOUR=1", 240),
    ("cada madrugada de 2 a 4", "es", "BYHOUR=2", 120),
    ("every evening at 7:30 to 9:00", "en", "BYHOUR=19;BYMINUTE=30", 90),
    ("jeden Morgen von 7 bis 9", "de", "BYHOUR=7", 120),
    ("jeden Abend von 7 bis 9", "de", "BYHOUR=19", 120),
    ("jeden Nachmittag von 2 bis 4", "de", "BYHOUR=14", 120),
    ("jede Nacht von 10 bis 6", "de", "BYHOUR=22", 480),
    ("jeden Abend 19:00 – 21:00", "de", "BYHOUR=19", 120),
    ("19:00 – 21:00 jeden Abend", "de", "BYHOUR=19", 120),
    ("elke ochtend van 7 tot 9", "nl", "BYHOUR=7", 120),
    ("tous les matins de 7 à 9", "fr", "BYHOUR=7", 120),
    ("tous les soirs de 19h à 21h", "fr", "BYHOUR=19", 120),
    ("tous les soirs à 19h à 21h", "fr", "BYHOUR=19", 120),
    ("tous les soirs de 8h à 10h", "fr", "BYHOUR=20", 120),
    ("todas las mañanas de 7 a 9", "es", "BYHOUR=7", 120),
    ("todas las noches de 9 a 11", "es", "BYHOUR=21", 120),
    ("todas las noches a las 9-11", "es", "BYHOUR=21", 120),
    ("todas as manhãs das 7 às 9", "pt-PT", "BYHOUR=7", 120),
    ("todas as noites das 9 às 11", "pt-PT", "BYHOUR=21", 120),
    ("todas as tardes das 2 às 4", "pt-BR", "BYHOUR=14", 120),
    ("todas as mañás de 7 a 9", "gl", "BYHOUR=7", 120),
    ("cada matí de 7 a 9", "ca", "BYHOUR=7", 120),
    ("ogni mattina dalle 7 alle 9", "it", "BYHOUR=7", 120),
    ("ogni sera alle 7-9", "it", "BYHOUR=19", 120),
    ("varje morgon från 7 till 9", "sv", "BYHOUR=7", 120),
    ("hver morgen fra 7 til 9", "da", "BYHOUR=7", 120),
    ("hver morgen fra 7 til 9", "nb", "BYHOUR=7", 120),
    ("každé ráno od 7 do 9", "cs", "BYHOUR=7", 120),
    ("каждое утро с 7 до 9", "ru", "BYHOUR=7", 120),
    ("her akşam 19:00 - 21:00", "tr", "BYHOUR=19", 120),
])
def test_a_range_of_hours_in_a_part_of_every_day(text, lang, start, minutes):
    assert rule(text, lang) == (f"FREQ=DAILY;{start}", "")
    span = extract_event(text, lang, ANCHOR).span
    # a range holds the minute of its last clock
    assert span.end - span.start == timedelta(minutes=minutes + 1)


def rows(name):
    text = (Path(__file__).parent / name).read_text(encoding="utf-8")
    return [line.split("\t") for line in text.splitlines()[1:]]


@pytest.mark.parametrize("every, count, lang", rows("part_of_day_counts.tsv"))
def test_two_numbers_that_can_be_no_hours(every, count, lang):
    assert extract_recurrence(f"{every} {count}", lang, ANCHOR) is None
    assert extract_recurrence(f"{count} {every}", lang, ANCHOR) is None


@pytest.mark.parametrize("text, lang", [
    ("we lose every evening 2-1", "en"),
    ("the score every evening 3-2", "en"),
    ("take pills every evening 2-3, with water", "en"),
    ("do squats every morning 10-12", "en"),
    ("wir verlieren jeden Abend 2-1", "de"),
    ("nimm Tabletten jeden Abend 2-3", "de"),
    ("we verliezen elke avond 2-1", "nl"),
    ("on perd tous les soirs 2-1", "fr"),
    ("perdemos todas las noches 2-1", "es"),
    ("toma comprimidos todas as noites 2-3", "pt-PT"),
    ("prendi pastiglie ogni sera 2-3", "it"),
    # "from 1", "from 2" and "from 3" are no hours of an evening
    ("every evening from 1 to 3", "en"),
    ("every evening 3-5", "en"),
    ("every evening from 13 to 15", "en"),
    ("hver aften fra 13 til 15", "da"),
    # an alarm at 01:00 is worse than no answer
    ("rate your pain every morning from 1 to 10", "en"),
    ("every morning from 1 to 10", "en"),
    ("every morning from 1 to 3", "en"),
    ("every morning from 0 to 10", "en"),
    ("every morning from 3:30 to 5", "en"),
    ("read from 3:16 to 3:18 every morning", "en"),
    ("every night from 1 to 10", "en"),
    ("every night from 1 to 5", "en"),
    ("elke ochtend van 1 tot 2 uur", "nl"),
    # nobody opens at 05:00 for the night
    ("open every night from 5 to midnight", "en"),
    ("every night from 5:30 to midnight", "en"),
    ("every night 5-midnight", "en"),
    ("every night from 5 to 23:00", "en"),
    ("friday nights from 5 to midnight", "en"),
    ("todas las noches de las 5 a medianoche", "es"),
    ("todas as noites das 5 à meia-noite", "pt-PT"),
    ("toutes les nuits de 5h à minuit", "fr"),
    ("jede Nacht von 5 Uhr bis Mitternacht", "de"),
    ("ogni notte dalle 5 a mezzanotte", "it"),
    # the hours end before noon
    ("every afternoon from 9 to 11", "en"),
    ("every evening from 12 to 2", "en"),
    # a length of time
    ("duerme de 7 a 9 horas todas las noches", "es"),
    ("todas las noches de 7 a 9 horas", "es"),
    ("durma de 7 a 9 horas todas as noites", "pt-PT"),
    ("marcher de 1 à 2 heures tous les matins", "fr"),
    ("dormir de 7 à 9 heures toutes les nuits", "fr"),
    ("sleep every night from 7 to 9 hours", "en"),
    # an amount
    ("every evening from $7 to $9", "en"),
    ("sell from $7 to $9 every evening", "en"),
    ("every evening from 7% to 9%", "en"),
    ("sell from 7€ to 9€ every evening", "en"),
    ("every evening from 7th to 9th", "en"),
    ("clean from 7th to 9th floor every evening", "en"),
    ("von 7. bis 9. Klasse jeden Abend", "de"),
    ("jeden Abend von 7. bis 9.", "de"),
    ("jeden Abend von 7,5 bis 9,5", "de"),
    # a refused range has no clock at its end
    ("note mon humeur de 1 à 10 tous les soirs", "fr"),
    ("tous les soirs de 1 à 10", "fr"),
    ("valuta il dolore da 1 a 10 ogni sera", "it"),
    ("valora el dolor de 1 a 10 cada nit", "ca"),
    ("yoga 7-9 every morning", "en"),
    ("john 3:16-3:18 every morning", "en"),
])
def test_a_range_that_gives_no_rule(text, lang):
    assert extract_recurrence(text, lang, ANCHOR) is None


@pytest.mark.parametrize("text, lang, start, minutes", rows("part_of_day_ranges.tsv"))
def test_the_hours_of_a_part_of_every_day(text, lang, start, minutes):
    assert rule(text, lang) == (f"FREQ=DAILY;{start}", "")
    span = extract_event(text, lang, ANCHOR).span
    # a range holds the minute of its last clock, and "12-1" is a clock with its hour
    assert (span.end - span.start) // timedelta(minutes=1) - int(minutes) in (0, 1)


# a sign of a clock at one of the two numbers
@pytest.mark.parametrize("text, lang, expected, rest", [
    ("every morning i run from 7:00 to 9:00", "en", "BYHOUR=7", "i run"),
    ("lunch every afternoon from 11:45 to 12:30", "en", "BYHOUR=11;BYMINUTE=45", "lunch"),
    ("every evening i work from 7 pm to 9 pm", "en", "BYHOUR=19", "i work"),
    ("yoga 7-9 pm every evening", "en", "BYHOUR=19", "yoga"),
    ("open every morning 7:00-9:00", "en", "BYHOUR=7", "open"),
    ("every evening 19:00-21:00 yoga", "en", "BYHOUR=19", "yoga"),
    ("geöffnet jeden Abend 19:00-21:00", "de", "BYHOUR=19", "geöffnet"),
    ("yoga every evening from 7 to 9 o'clock", "en", "BYHOUR=19", "yoga"),
    ("run every morning from 7 to noon", "en", "BYHOUR=7", "run"),
    ("read every evening from 8 to midnight", "en", "BYHOUR=20", "read"),
    ("jeden Morgen von 7 bis 9 Uhr Sport", "de", "BYHOUR=7", "Sport"),
    ("elke avond van 7 tot 9 uur yoga", "nl", "BYHOUR=19", "yoga"),
    ("yoga tous les soirs de 7h à 9h", "fr", "BYHOUR=19", "yoga"),
    ("todas as manhãs das 7h às 9h ginásio", "pt-PT", "BYHOUR=7", "ginásio"),
    # the article of the hour
    ("yoga todas as noites das 7 às 9", "pt-PT", "BYHOUR=19", "yoga"),
    ("ioga todas as noites das 7 ás 9", "gl", "BYHOUR=19", "ioga"),
    ("yoga todas las noches de las 7 a las 9", "es", "BYHOUR=19", "yoga"),
    ("ioga cada vespre de les 7 a les 9", "ca", "BYHOUR=19", "ioga"),
    ("yoga ogni sera dalle 7 alle 9", "it", "BYHOUR=19", "yoga"),
])
def test_a_range_of_hours_beside_other_words(text, lang, expected, rest):
    assert rule(text, lang) == (f"FREQ=DAILY;{expected}", rest)


# The second number is no hour of a range, and the clock before it keeps its rule.
@pytest.mark.parametrize("text, lang, expected, rest", [
    ("yoga every evening 7:30-9", "en", "BYHOUR=19;BYMINUTE=30", "yoga 9"),
    ("remind me every evening at 7:30-9", "en", "BYHOUR=19;BYMINUTE=30", "remind me 9"),
    ("class every morning at 9:30 to 11", "en", "BYHOUR=9;BYMINUTE=30", "class to 11"),
    ("lunch every afternoon 12:30-2", "en", "BYHOUR=12;BYMINUTE=30", "lunch 2"),
    ("text every morning at 8:00 to 2 friends", "en", "BYHOUR=8", "text to 2 friends"),
    ("every evening at 7 - 10 minutes of yoga", "en", "BYHOUR=19", "10 minutes of yoga"),
    ("every morning at 6:30 - 5 km run", "en", "BYHOUR=6;BYMINUTE=30", "5 km run"),
    ("jeden Abend um 20:30 - 2 Tabletten", "de", "BYHOUR=20;BYMINUTE=30", "2 Tabletten"),
    ("yoga elke avond 7:30-9", "nl", "BYHOUR=19;BYMINUTE=30", "yoga 9"),
    ("envoie un message tous les soirs à 20h à 9 amis", "fr", "BYHOUR=20",
     "envoie un message à 9 amis"),
    ("cada noche a las 21:30 - 2 pastillas", "es", "BYHOUR=21;BYMINUTE=30", "2 pastillas"),
    ("todas as noites às 21:30 - 2 comprimidos", "pt-PT", "BYHOUR=21;BYMINUTE=30",
     "2 comprimidos"),
    ("ogni sera alle 21:30 - 2 pastiglie", "it", "BYHOUR=21;BYMINUTE=30", "2 pastiglie"),
])
def test_a_clock_before_a_second_number(text, lang, expected, rest):
    assert rule(text, lang) == (f"FREQ=DAILY;{expected}", rest)


# The hours of a rule are those of the event, but for these.  The event is in the first half
# of the day, and the part of the day is not.
@pytest.mark.parametrize("text, lang, event, hour", [
    # nobody says "evening" for the hours from 4 to 11
    ("every evening from 4 to 10", "en", 4, 16),
    ("every evening from 10 to 6", "en", 10, 22),
    ("tous les soirs entre 7 et 9", "fr", 7, 19),
    # nor "night" for the hours from 6 to 11
    ("every night from 6 to 8", "en", 6, 18),
    ("todas las noches de 7 a 9", "es", 7, 19),
    ("todas las noches de las 11 a las 6", "es", 11, 23),
    ("todas as noites das 11 às 6", "pt-PT", 11, 23),
    ("todas as noites das 9 ás 11", "gl", 9, 21),
    ("totes les nits de les 11 a les 6", "ca", 11, 23),
    ("ogni notte dalle 11 alle 6", "it", 11, 23),
    ("varje natt från 11 till 6", "sv", 11, 23),
    ("hver natt fra 11 til 6", "nb", 11, 23),
    # nor "afternoon" for the hours from 1 to 8
    ("every afternoon from 7 to 9", "en", 7, 19),
    ("todas las tardes de 4 a 6", "es", 4, 16),
    # 12 is noon in an afternoon, and midnight opens a morning
    ("todas las tardes de 12 a 2", "es", 0, 12),
    ("todas as tardes das 12 às 2", "pt-PT", 0, 12),
    ("every morning from midnight to 6", "en", 12, 0),
    ("every morning from 00:00 to 6:00", "en", 12, 0),
])
def test_the_hours_that_leave_the_event(text, lang, event, hour):
    assert extract_timespan(text, lang, ANCHOR).span.start.hour == event
    assert f"BYHOUR={hour}" in rule(text, lang)[0].split(";")
    assert extract_event(text, lang, ANCHOR).span.start.hour == hour


@pytest.mark.parametrize("text, hour, end", [
    ("every evening from 6 to 6", 18, (6, 1)),
    ("every evening from 8 to 21:00", 20, (21, 1)),
    ("every evening from 10 to 2", 22, (2, 1)),
    ("every evening from 11 to 1", 23, (1, 1)),
    ("every night from 11:30 to 5:30", 23, (5, 31)),
])
def test_the_range_starts_with_its_rule(text, hour, end):
    span = extract_timespan(text, "en", ANCHOR).span
    assert (span.start.hour, (span.end.hour, span.end.minute)) == (hour, end)
    assert timedelta(0) < span.end - span.start < timedelta(hours=13)
    assert f"BYHOUR={hour}" in rule(text, "en")[0].split(";")


@pytest.mark.parametrize("text, lang, hour", [
    ("yoga every morning from 7 to 9", "en", 7),
    ("every morning i run from 7 to 9", "en", 7),
    ("remind me every evening from 7 to 9", "en", 19),
    ("every evening from 7 to 9, dinner", "en", 19),
    ("lunch every afternoon from 11 to 2", "en", 11),
    ("every morning from 7 to 9 at the gym", "en", 7),
    ("every evening from 7 to 9 except friday", "en", 19),
    ("yoga todas las noches de 7 a 9", "es", 19),
])
@pytest.mark.xfail(strict=True, reason="#2429: a bare range of hours beside other words "
                                       "gives no rule")
def test_a_bare_range_beside_other_words(text, lang, hour):
    got = rule(text, lang)
    assert got and f"BYHOUR={hour}" in got[0].split(";")


@pytest.mark.parametrize("text, lang, expected", [
    ("todas as madrugadas das 2 às 4", "pt-PT", ("FREQ=DAILY;BYHOUR=2", "")),
    ("hver nat fra kl. 01 til 05", "da", ("FREQ=DAILY;BYHOUR=1", "")),
    ("every morning from 0:30 to 6:30", "en", ("FREQ=DAILY;BYHOUR=0;BYMINUTE=30", "")),
    ("note mon humeur de un à dix tous les soirs", "fr", None),
])
@pytest.mark.xfail(strict=True, reason="#2429: signs of a clock that are missed, and a "
                                       "scale in words that is read as a clock")
def test_the_signs_that_are_missed(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text", [
    "every night from 5 to 7", "every night from 5 to 8", "every night 5-7",
])
@pytest.mark.xfail(strict=True, reason="#2415: a night from 5 to 8 gives no rule")
def test_a_night_that_ends_in_the_evening(text):
    assert rule(text, "en") == ("FREQ=DAILY;BYHOUR=17", "")


@pytest.mark.parametrize("text, lang, hour, minutes", [
    ("every afternoon from 11:45 to 12:30", "en", 11, 45),
    ("sunday afternoons from 11:30 to 12:15", "en", 11, 45),
    ("jeden Nachmittag von 11:30 bis 13 Uhr", "de", 11, 90),
    ("every afternoon from 11 to 7", "en", 11, 480),
    ("every afternoon from 9 to 5", "en", 9, 480),
    ("ogni pomeriggio dalle 11 alle 19", "it", 11, 480),
    ("every night from 5 to 10", "en", 17, 300),
    ("every night from 5 to 12", "en", 17, 420),
    ("every night from 4 to 11", "en", 16, 420),
    ("every afternoon from 8 to 5", "en", 8, 540),
    ("every afternoon from 8 to 15:00", "en", 8, 420),
    ("tous les après-midi de midi à 2h", "fr", 12, 120),
    ("tous les après-midi de 12h à 2h", "fr", 12, 120),
    ("tous les après-midi de 11h à 13h", "fr", 11, 120),
])
def test_the_hours_of_the_event(text, lang, hour, minutes):
    at = extract_timespan(text, lang, ANCHOR).span
    span = extract_event(text, lang, ANCHOR).span
    assert f"BYHOUR={hour}" in rule(text, lang)[0].split(";")
    # a range holds the minute of its last clock
    assert at.start.hour == span.start.hour == hour
    assert at.end - at.start == span.end - span.start == timedelta(minutes=minutes + 1)


def test_the_end_of_an_afternoon():
    # the event ends at 01:30 on the next day
    span = extract_event("every afternoon from 11:30 to 1:30", "en", ANCHOR).span
    assert (span.start.hour, span.end - span.start) == (11, timedelta(minutes=121))


@pytest.mark.parametrize("text, expected", [
    ("friday evenings from 7 to 9", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=19"),
    # the small hours of a night are the next day (ruling 40)
    ("friday nights from 1 am to 3 am", "FREQ=WEEKLY;BYDAY=SA;BYHOUR=1"),
    ("weekday mornings 9:00-11:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9"),
    ("every morning from 7 to 9 until friday", "FREQ=DAILY;UNTIL=20170630T070000;BYHOUR=7"),
    ("every evening from 7 to 9 from monday to friday",
     "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=19"),
])
def test_a_range_of_hours_on_some_days(text, expected):
    assert rule(text, "en") == (expected, "")


@pytest.mark.parametrize("text, lang, expected", [
    ("tous les soirs 8h - 10h", "fr", "BYHOUR=20"),
    ("tous les soirs à 8h - 10h", "fr", "BYHOUR=20"),
    ("tous les soirs à 19h-21h", "fr", "BYHOUR=19"),
    ("todas as noites às 21h-23h", "pt-PT", "BYHOUR=21"),
    ("every day 7-9 pm", "en", "BYHOUR=19"),
    ("every day 19:00-21:00", "en", "BYHOUR=19"),
])
@pytest.mark.xfail(strict=True, reason="#2403: a range of hours with a hyphen behind "
                                       "\"every\" loses its end or gives no rule")
def test_a_range_of_hours_with_a_hyphen(text, lang, expected):
    assert rule(text, lang) == (f"FREQ=DAILY;{expected}", "")


@pytest.mark.parametrize("text, lang, hour", [
    ("każdego ranka o 7", "pl", 7),
    ("każdego ranka od 7 do 9", "pl", 7),
    ("joka aamu klo 7", "fi", 7),
    ("щоранку о 7", "uk", 7),
    ("каждый вечер в 7", "ru", 19),
    ("каждую ночь в 2", "ru", 2),
    ("κάθε πρωί από τις 7 έως τις 9", "el", 7),
    ("her gün 7 ile 9 arasında", "tr", 7),
    ("minden nap 7 és 9 között", "hu", 7),
    ("în fiecare dimineață de la 7 la 9", "ro", 7),
])
@pytest.mark.xfail(strict=True, reason="#2404: \"every\" with a clock gives no rule, or "
                                       "leaves words of the rule unread")
def test_the_hours_in_more_languages(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


def test_a_portuguese_range_of_hours_on_every_day():
    assert rule("todos os dias das 7 às 9", "pt-PT") == ("FREQ=DAILY;BYHOUR=7", "")


@pytest.mark.parametrize("text, expected", [
    ("every evening at 8 for 2 hours", ("FREQ=DAILY;BYHOUR=20", "for 2 hours")),
    ("every evening at 8 for 90 minutes", ("FREQ=DAILY;BYHOUR=20", "for 90 minutes")),
    ("every evening 19:00 and 21:00", ("FREQ=DAILY;BYHOUR=19,21", "")),
    ("every evening 19:00, 21:00", ("FREQ=DAILY;BYHOUR=19,21", "")),
    ("every evening at 8 until friday",
     ("FREQ=DAILY;UNTIL=20170630T200000;BYHOUR=20", "")),
    ("every evening at 8 until july 5",
     ("FREQ=DAILY;UNTIL=20170705T200000;BYHOUR=20", "")),
    ("every evening at 8 on friday", ("FREQ=DAILY;BYHOUR=20", "on friday")),
])
def test_no_range_of_hours(text, expected):
    assert rule(text, "en") == expected


UNREAD_RANGE = pytest.mark.xfail(strict=True, reason="#2370: a range of hours that starts "
                                                     "with minutes reads only its start")


@UNREAD_RANGE
@pytest.mark.parametrize("text, lang", [
    ("9:30 to 11", "en"),
    ("at 9:30 to 11", "en"),
    ("9:30 bis 11", "de"),
    ("9:30 tot 11", "nl"),
])
def test_the_span_of_a_range_from_half_past(text, lang):
    span = extract_timespan(text, lang, datetime(2026, 6, 1, 9)).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2026, 6, 1, 9, 30), datetime(2026, 6, 1, 11, 1))


@UNREAD_RANGE
@pytest.mark.parametrize("text, lang", [
    ("minden este 7-től 9-ig edzés", "hu"),
])
def test_a_range_that_the_reader_does_not_find(text, lang):
    assert rule(text, lang) is None
