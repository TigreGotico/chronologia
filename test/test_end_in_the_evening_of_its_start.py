"""An evening and its end with no half of the day: "heute abend bis 9 uhr" ends
at 21:00.

An end at 7 or 8 stays on the next morning, because it can end a night shift.
So does an end with other words behind its clock, because they can name a day.
"now" is Wednesday 4 March 2026, 9:00.  Each value is worked out by
hand from the hours of the part of the day in the language: the evening starts
at 18:00, pt "à noite" at 19:00 and es "por la tarde" at 12:00.  An end holds
its last minute."""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

NOW = datetime(2026, 3, 4, 9)


def reads(text, lang, now=NOW):
    spans = [extract_timespan(text, lang, now).span, extract_event(text, lang, now).span,
             *(m.span for m in extract_timespans(text, lang, now))]
    return [(s.start_datetime, s.end_datetime) for s in spans]


def times(start, end):
    return [(datetime(2026, 3, *start), datetime(2026, 3, *end))] * 3


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "this afternoon the shop is open until 5:30", (4, 12), (4, 17, 31)),
    ("de", "heute abend bis 9 uhr", (4, 18), (4, 21, 1)),
    ("de", "von heute abend bis 9 uhr", (4, 18), (4, 21, 1)),
    ("nl", "vanavond tot 9 uur", (4, 18), (4, 21, 1)),
    ("fr", "ce soir jusqu'à 9 heures", (4, 18), (4, 21, 1)),
    ("fr", "ce soir jusqu'à 9h", (4, 18), (4, 21, 1)),
    ("pl", "dziś wieczorem do 9:00", (4, 18), (4, 21, 1)),
    ("cs", "dnes večer do 9 hodin", (4, 18), (4, 21, 1)),
    ("sv", "ikväll till klockan 9", (4, 18), (4, 21, 1)),
    ("de", "heute abend schauen wir einen film bis neun uhr", (4, 18), (4, 21, 1)),
    ("cs", "dnes večer se díváme na film do devíti hodin", (4, 18), (4, 21, 1)),
    ("hr", "sutra navečer gledamo film do devet sati", (5, 18), (5, 21, 1)),
    ("de", "heute abend bis halb zehn", (4, 18), (4, 21, 31)),
    ("en", "this evening until 9:30", (4, 18), (4, 21, 31)),
    ("en", "tomorrow evening i am home until 10:30", (5, 18), (5, 22, 31)),
    ("en", "this evening until 11:15", (4, 18), (4, 23, 16)),
    # an evening from 19:00, a Spanish "noche" from 20:00
    ("ca", "aquest vespre fins a les 9:30", (4, 19), (4, 21, 31)),
    ("es", "esta noche hasta las 9:30", (4, 20), (4, 21, 31)),
    ("sk", "dnes večer do 9 hodín", (4, 18), (4, 21, 1)),
    ("bg", "тази вечер до 9 часа", (4, 18), (4, 21, 1)),
    ("en", "this afternoon until 2:30", (4, 12), (4, 14, 31)),
    # the day of another clause
    ("de", "heute abend bis 9 uhr, der ganze tag war lang", (4, 18), (4, 21, 1)),
])
def test_a_bare_end_is_in_the_evening(lang, text, start, end):
    assert reads(text, lang) == times(start, end)


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2493: an end at "
                   "7 or 8, or a place behind the clock, stays on the next morning")
@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "tomorrow evening i am home until 7:30", (5, 18), (5, 19, 31)),
    ("en", "tomorrow evening until half past 8", (5, 18), (5, 20, 31)),
    ("en", "tomorrow evening until quarter past 8", (5, 18), (5, 20, 16)),
    ("de", "heute abend bis 9 uhr bei oma", (4, 18), (4, 21, 1)),
    ("de", "morgen abend bin ich bis halb acht da", (5, 18), (5, 19, 31)),
    ("nl", "morgenavond ben ik tot half acht thuis", (5, 18), (5, 19, 31)),
])
def test_an_evening_that_the_clock_alone_does_not_show(lang, text, start, end):
    assert reads(text, lang) == times(start, end)


@pytest.mark.parametrize("lang, text, start, end", [
    # night work and night settings
    ("de", "nachtschicht heute abend bis 7 uhr", (4, 18), (5, 7, 1)),
    ("de", "ich habe morgen abend bis 7 uhr nachtschicht", (5, 18), (6, 7, 1)),
    ("de", "nachtdienst von heute abend bis 8 uhr", (4, 18), (5, 8, 1)),
    ("de", "bitte nicht stören von heute abend bis 7 uhr", (4, 18), (5, 7, 1)),
    ("de", "ich schlafe von heute abend bis 8 uhr", (4, 18), (5, 8, 1)),
    ("de", "alarmanlage heute abend bis 7 uhr einschalten", (4, 18), (5, 7, 1)),
    ("de", "wartung von freitag abend bis 7 uhr", (6, 18), (7, 7, 1)),
    ("nl", "nachtdienst vanavond tot 7 uur", (4, 18), (5, 7, 1)),
    ("nl", "niet storen van vanavond tot 7 uur", (4, 18), (5, 7, 1)),
    ("nl", "slapen van vanavond tot 8 uur", (4, 18), (5, 8, 1)),
    ("fr", "ne pas déranger de ce soir jusqu'à 7 heures", (4, 18), (5, 7, 1)),
    ("fr", "je dors de ce soir jusqu'à 8 heures", (4, 18), (5, 8, 1)),
    ("sv", "nattskift ikväll till klockan 7", (4, 18), (5, 7, 1)),
    ("en", "do not disturb from this evening until 7:30", (4, 18), (5, 7, 31)),
    ("en", "night shift from friday evening until 7:30", (6, 18), (7, 7, 31)),
    # the next day in words behind the clock
    ("fr", "ce soir jusqu'à 7 heures le lendemain", (4, 18), (5, 7, 1)),
    ("fr", "ce soir jusqu'à 9 heures le lendemain", (4, 18), (5, 9, 1)),
    ("fr", "ce soir jusqu'à 9 heures du lendemain", (4, 18), (5, 9, 1)),
    ("fr", "vendredi soir jusqu'à 9 heures le lendemain", (6, 18), (7, 9, 1)),
    ("fr", "ce soir jusqu'à 9 heures le lendemain matin", (4, 18), (5, 9, 1)),
    ("fr", "ce soir jusqu'à 9 heures au petit matin", (4, 18), (5, 9, 1)),
    ("de", "heute abend bis 7 uhr des folgenden tages", (4, 18), (5, 7, 1)),
    ("de", "heute abend bis 9 uhr tags darauf", (4, 18), (5, 9, 1)),
    ("de", "von freitag abend bis 8 uhr am samstagmorgen", (6, 18), (7, 8, 1)),
    ("de", "heute abend bis 7 uhr am nächsten morgen", (4, 18), (5, 7, 1)),
    ("de", "heute abend bis 9 uhr am nächsten morgen", (4, 18), (5, 9, 1)),
    ("de", "heute abend bis 9 uhr des nächsten tages", (4, 18), (5, 9, 1)),
    ("nl", "vanavond tot 9 uur vroeg in de ochtend", (4, 18), (5, 9, 1)),
    ("sv", "ikväll till klockan 9 dagen efter", (4, 18), (5, 9, 1)),
    ("da", "i aften til klokken 9:00 dagen efter", (4, 18), (5, 9, 1)),
    ("nb", "i kveld til klokken 9:00 dagen etter", (4, 18), (5, 9, 1)),
    ("nb", "i kveld til klokken 9:00 neste morgen", (4, 18), (5, 9, 1)),
    ("ca", "aquest vespre fins a les 9:00 de l'endemà", (4, 19), (5, 9, 1)),
    ("pl", "dziś wieczorem do 9:00 nazajutrz", (4, 18), (5, 9, 1)),
])
def test_an_end_on_the_next_morning_stays(lang, text, start, end):
    """``extract_timespans`` can also read the morning that stays unread."""
    expected = (datetime(2026, 3, *start), datetime(2026, 3, *end))
    span = extract_timespan(text, lang, NOW).span
    assert (span.start_datetime, span.end_datetime) == expected
    assert expected in [(m.span.start_datetime, m.span.end_datetime)
                        for m in extract_timespans(text, lang, NOW)]


@pytest.mark.parametrize("lang, text, start, end", [
    ("de", "von heute abend bis morgen 9 uhr", (4, 18), (5, 9, 1)),
    ("en", "from friday evening to monday 9:00", (6, 18), (9, 9, 1)),
    ("fr", "du samedi soir au dimanche 11h", (7, 18), (8, 11, 1)),
    ("nl", "vanavond tot morgen 9 uur", (4, 18), (5, 9, 1)),
    ("es", "desde el viernes por la tarde hasta el lunes a las 9", (6, 12), (9, 9, 1)),
    ("pt", "desde sexta à noite até segunda às 9", (6, 19), (9, 9, 1)),
    ("pl", "od piątku wieczorem do poniedziałku 9:00", (6, 18), (9, 9, 1)),
    ("cs", "od pátku večer do pondělí 9:00", (6, 18), (9, 9, 1)),
    ("sv", "från fredag kväll till måndag klockan 9", (6, 18), (9, 9, 1)),
    ("da", "fra fredag aften til mandag klokken 9", (6, 18), (9, 9, 1)),
    ("nb", "fra fredag kveld til mandag klokken 9", (6, 18), (9, 9, 1)),
    ("ru", "сегодня вечером до завтра 9:00", (4, 18), (5, 9, 1)),
    ("uk", "сьогодні ввечері до завтра 9:00", (4, 18), (5, 9, 1)),
    ("ro", "de vineri seara până luni la 9", (6, 18), (9, 9, 1)),
    # the day behind the clock
    ("en", "from friday evening to 9:00 on monday", (6, 18), (9, 9, 1)),
    ("de", "von heute abend bis 9 uhr morgen", (4, 18), (5, 9, 1)),
    ("de", "von heute abend bis 9 uhr am nächsten tag", (4, 18), (5, 9, 1)),
    ("fr", "de ce soir jusqu'à 9h demain", (4, 18), (5, 9, 1)),
    ("nl", "van vanavond tot 9 uur morgen", (4, 18), (5, 9, 1)),
    ("de", "von heute abend bis 9 uhr am folgenden tag", (4, 18), (5, 9, 1)),
    ("en", "from this evening until 7:30 the day after", (4, 18), (5, 7, 31)),
    ("en", "from this evening until 7:30 the next morning", (4, 18), (5, 7, 31)),
    # a date
    ("en", "from this evening until march 5 at 9", (4, 18), (5, 9, 1)),
    # a word between "until" and the clock
    ("pl", "od dziś wieczorem do jutra do 9:00", (4, 18), (5, 9, 1)),
    # the half of the day is said
    ("en", "from this evening until 9 am", (4, 18), (5, 9, 1)),
    ("en", "from this evening until 09:00", (4, 18), (5, 9, 1)),
    ("de", "von heute abend bis 9 uhr früh", (4, 18), (5, 9, 1)),
    ("fr", "de ce soir jusqu'à 9h du matin", (4, 18), (5, 9, 1)),
    # an hour before the start
    ("en", "tomorrow evening i am out until 2:30", (5, 18), (6, 2, 31)),
])
def test_an_end_on_another_day_stays(lang, text, start, end):
    assert reads(text, lang) == times(start, end)


@pytest.mark.parametrize("text, end", [
    ("De vergadering over het nieuwe parkeerbeleid duurt vanmiddag van drie tot zes uur.",
     (4, 18, 1)),
    ("De vergadering over het nieuwe parkeerbeleid duurt vanmiddag van vier tot vijf uur.",
     (4, 17, 1)),
    ("Het zomerfeest in de buurttuin duurt vanmiddag van vier tot acht uur, dus neem "
     "gerust je buren mee.", (4, 20, 1)),
])
def test_the_end_of_an_afternoon_in_a_sentence(text, end):
    """Only the end: the start in words ("van drie") stays unread."""
    assert extract_timespan(text, "nl", NOW).span.end_datetime == datetime(2026, 3, *end)


def test_two_evenings():
    text = "heute abend bis 9 uhr und morgen abend bis 10 uhr"
    spans = [m.span for m in extract_timespans(text, "de", NOW)]
    assert [(s.start_datetime, s.end_datetime) for s in spans] == [
        (datetime(2026, 3, 4, 18), datetime(2026, 3, 4, 21, 1)),
        (datetime(2026, 3, 5, 18), datetime(2026, 3, 5, 22, 1))]
    assert extract_timespan(text, "de", NOW).span == spans[0]


@pytest.mark.parametrize("text", [
    "da stasera fino a domani alle 9", "da stasera fino alle 9 di domani",
])
def test_an_italian_end_tomorrow(text):
    span = extract_timespan(text, "it", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 3, 4, 18), datetime(2026, 3, 5, 9, 1))


@pytest.mark.parametrize("lang, text, start, end", [
    ("pt", "desde logo à noite até às 9:00 no Natal", (3, 4, 19), (12, 25, 9, 1)),
    ("en", "from christmas eve evening to 9:00 on christmas", (12, 24, 18), (12, 25, 9, 1)),
])
def test_an_end_on_a_holiday(lang, text, start, end):
    span = extract_timespan(text, lang, NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, *start), datetime(2026, *end))


@pytest.mark.parametrize("lang, text", [
    ("de", "heute abend bis 9 uhr"), ("nl", "vanavond tot 9 uur"),
    ("fr", "ce soir jusqu'à 9 heures"),
])
def test_an_hour_that_is_past_is_tomorrow(lang, text):
    assert reads(text, lang, NOW.replace(hour=22)) == times((4, 18), (5, 9, 1))
