"""An evening and its end with no half of the day: "tomorrow evening i am home
until 7:30" ends at 19:30.

An end with a day of its own stays on that day: "from friday evening to monday
9:00".  "now" is Wednesday 4 March 2026, 9:00.  Each value is worked out by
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
    ("en", "tomorrow evening i am home until 7:30", (5, 18), (5, 19, 31)),
    ("en", "this afternoon the shop is open until 5:30", (4, 12), (4, 17, 31)),
    ("en", "tomorrow evening until half past 8", (5, 18), (5, 20, 31)),
    ("en", "tomorrow evening until quarter past 8", (5, 18), (5, 20, 16)),
    ("de", "heute abend bis 9 uhr", (4, 18), (4, 21, 1)),
    ("de", "heute abend bis 9 uhr bei oma", (4, 18), (4, 21, 1)),
    ("de", "von heute abend bis 9 uhr", (4, 18), (4, 21, 1)),
    ("de", "morgen abend bin ich bis halb acht da", (5, 18), (5, 19, 31)),
    ("nl", "vanavond tot 9 uur", (4, 18), (4, 21, 1)),
    ("nl", "morgenavond ben ik tot half acht thuis", (5, 18), (5, 19, 31)),
    ("fr", "ce soir jusqu'à 9 heures", (4, 18), (4, 21, 1)),
    ("fr", "ce soir jusqu'à 9h", (4, 18), (4, 21, 1)),
    ("pl", "dziś wieczorem do 9:00", (4, 18), (4, 21, 1)),
    ("cs", "dnes večer do 9 hodin", (4, 18), (4, 21, 1)),
    ("sv", "ikväll till klockan 9", (4, 18), (4, 21, 1)),
    ("sk", "dnes večer do 9 hodín", (4, 18), (4, 21, 1)),
    ("bg", "тази вечер до 9 часа", (4, 18), (4, 21, 1)),
    ("en", "this afternoon until 2:30", (4, 12), (4, 14, 31)),
    # the day of another clause
    ("de", "heute abend bis 9 uhr, der ganze tag war lang", (4, 18), (4, 21, 1)),
])
def test_a_bare_end_is_in_the_evening(lang, text, start, end):
    assert reads(text, lang) == times(start, end)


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
