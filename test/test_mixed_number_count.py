"""A whole number and a fraction before a unit are one count: "1 1/2 hours".

Every expected value is hand arithmetic on the text and the anchor.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_duration, extract_event, extract_recurrence,
                         extract_timespan)

A = datetime(2017, 6, 27, 13, 4)


def _length(text, lang):
    got = extract_duration(text, lang, anchor=A)
    return got.duration, got.remainder


def _span(text, lang):
    got = extract_timespan(text, lang, A)
    return str(got.span.start)[:16], got.remainder


@pytest.mark.parametrize("lang,unit", [
    ("en", "hours"), ("pt", "horas"), ("es", "horas"), ("fr", "heure"),
    ("it", "ore"), ("de", "Stunden"), ("nl", "uur"), ("da", "time"),
    ("ca", "hores"), ("gl", "horas"), ("sv", "timme"), ("pl", "godziny"),
    ("ru", "часа"), ("fi", "tuntia"), ("hu", "óra"), ("tr", "saat"),
    ("ar", "ساعة"), ("he", "שעות"), ("hi", "घंटे"), ("ja", "時間"),
])
@pytest.mark.parametrize("number,minutes", [
    ("1 1/2", 90), ("1½", 90), ("1 ½", 90), ("2 3/4", 165), ("1\u00a01/2", 90),
])
def test_a_mixed_number_is_one_count(lang, unit, number, minutes):
    assert _length(f"{number} {unit}", lang) == (
        timedelta(minutes=minutes), "")


@pytest.mark.parametrize("lang,text,length,remainder", [
    ("en", "bake for 3 1/4 hours", timedelta(hours=3, minutes=15), "bake"),
    ("en", "1 1/2 days", timedelta(days=1, hours=12), ""),
    ("en", "1 day 1 1/2 hours", timedelta(days=1, minutes=90), ""),
    ("en", "two days 1 1/2 hours", timedelta(days=2, minutes=90), ""),
    ("en", "a day 1 1/2 hours", timedelta(days=1, minutes=90), ""),
    ("de", "24. März 1 1/2 Stunden", timedelta(minutes=90), "24. März"),
    ("en", "the 5 of may 1 1/2 hours", timedelta(minutes=90),
     "the 5 of may"),
    ("en", "1 1/2-hour meeting", timedelta(minutes=90), "meeting"),
    ("en", "1 1/2 to 2 1/2 hours", timedelta(minutes=150), ""),
    ("en", "1 1/2 thousand days", timedelta(days=1500), ""),
    ("en", "every 1 1/2 hours", timedelta(minutes=90), "every"),
    ("es", "a 1 1/2 horas de Madrid", timedelta(minutes=90), "a de Madrid"),
    # the count stands after its unit
    ("sw", "saa 1 1/2", timedelta(minutes=90), ""),
    # 2017-06-27 to 2267-06-27: 62 years divisible by 4, less 2100 and 2200
    ("en", "2 1/2 centuries", timedelta(days=250 * 365 + 60), ""),
])
def test_the_whole_part_is_not_left_over(lang, text, length, remainder):
    assert _length(text, lang) == (length, remainder)


@pytest.mark.parametrize("lang,text,start", [
    ("en", "in 1 1/2 hours", "2017-06-27T14:34"),
    ("en", "in 1½ hours", "2017-06-27T14:34"),
    ("en", "1 1/2 hours ago", "2017-06-27T11:34"),
    ("en", "2 1/2 years ago", "2014-12-27T13:04"),
    ("en", "1 1/2 hours after noon", "2017-06-28T13:30"),
    ("pt", "daqui a 1 1/2 horas", "2017-06-27T14:34"),
    ("es", "hace 2 1/2 años", "2014-12-27T13:04"),
    ("fr", "dans 1 1/2 heure", "2017-06-27T14:34"),
    ("it", "2 1/2 anni fa", "2014-12-27T13:04"),
    ("de", "vor 1 1/2 Stunden", "2017-06-27T11:34"),
    ("nl", "over 1 1/2 uur", "2017-06-27T14:34"),
    ("da", "om 1 1/2 time", "2017-06-27T14:34"),
    ("ca", "fa 2 1/2 anys", "2014-12-27T13:04"),
])
def test_an_offset_counts_the_mixed_number(lang, text, start):
    assert _span(text, lang) == (start, "")


def test_an_event_lasts_the_mixed_number():
    event = extract_event("meeting tomorrow for 1 1/2 hours", "en", A)
    assert event.summary == "meeting"
    assert event.duration == timedelta(minutes=90)


@pytest.mark.parametrize("lang,text,length", [
    ("en", "march 24 1/2 day off", timedelta(hours=12)),
    ("en", "sept. 5 1/2 day off", timedelta(hours=12)),
    ("en", "may 2027 1/2 hour", timedelta(minutes=30)),
    ("en", "at 5 1/2 hour meeting", timedelta(minutes=30)),
    ("da", "kl. 5 1/2 time", timedelta(minutes=30)),
    ("da", "møde halv 3 1/2 time", timedelta(minutes=30)),
    ("da", "møde ti over 5 1/2 time", timedelta(minutes=30)),
    ("da", "møde klokken 10 over 5 1/2 time", timedelta(minutes=30)),
    ("nb", "møte ti på 5 1/2 time", timedelta(minutes=30)),
    ("nl", "vergadering kwart voor 5 1/2 uur", timedelta(minutes=30)),
    ("de", "Meeting halb 3 1/2 Stunde", timedelta(minutes=30)),
    ("en", "quarter past 5 1/2 hour meeting", timedelta(minutes=30)),
    ("en", "call at ten past 5 1/2 hour", timedelta(minutes=30)),
    ("es", "a las 5 1/2 hora", timedelta(minutes=30)),
    ("en", "day 5 1/2 hour session", timedelta(minutes=30)),
    ("en", "1, 1/2 hour", timedelta(minutes=30)),
    ("pt", "dia 5 1/2 hora de reunião", timedelta(minutes=30)),
    ("en", "5/6 hours", timedelta(minutes=50)),
])
def test_a_date_an_hour_or_a_list_item_is_no_whole_part(lang, text, length):
    assert _length(text, lang)[0] == length


@pytest.mark.parametrize("lang,text,start,remainder", [
    ("en", "room 1 1/2/2027", "2027-01-02T00:00", "room 1"),
    ("en", "march 24 1/2", "2018-03-24T00:00", "1/2"),
    ("en", "march 24 1/2 day off", "2018-03-24T00:00", "1/2 day off"),
    ("pt", "dia 5 1/2 hora de reunião", "2017-07-05T00:00",
     "1/2 hora de reunião"),
    ("en", "2 1/2 cups of flour tomorrow", "2017-06-28T00:00",
     "2 1/2 cups of flour"),
])
def test_a_date_beside_a_fraction_keeps_its_reading(lang, text, start,
                                                    remainder):
    assert _span(text, lang) == (start, remainder)


@pytest.mark.parametrize("text", [
    "at 7 1/4 hours", "by 5 1/2 hour", "by 5.5 hour", "2½ million years ago",
])
def test_a_count_with_a_fraction_is_no_hour_and_no_day(text):
    assert extract_timespan(text, "en", A) is None


@pytest.mark.parametrize("text", ["am 1 1/2", "um ½ 8"])
def test_a_fraction_with_no_unit_is_unread(text):
    assert extract_timespan(text, "de", A) is None
    assert extract_duration(text, "de", anchor=A) is None


@pytest.mark.parametrize("text", [
    "every 1 1/2 hours", "every 2 1/2 days", "every 2½ weeks",
    "every 2.5 days", "every 1 1/2 years on christmas",
])
def test_an_interval_with_a_fraction_gives_no_rule(text):
    # an RRULE interval is a whole number (RFC 5545, 3.3.10)
    assert extract_recurrence(text, "en", A) is None


def test_a_minute_and_a_day_are_whole_numbers():
    assert _span("at 9 1 1/2 hours", "en") == (
        "2017-06-27T21:00", "1 1/2 hours")
    assert _span("in may, 1 1/2 hours daily", "en")[0] == "2018-05-01T00:00"


@pytest.mark.parametrize("lang,text,remainder", [
    ("en", "per day 1 1/2 hours", "per day"),
    ("en", "every day 1 1/2 hours", "every day"),
    ("en", "this week 1 1/2 hours", "this week"),
    ("fr", "par jour 1 1/2 heure", "par jour"),
    ("es", "al día 1 1/2 horas", "al día"),
    ("de", "pro Woche 1 1/2 Stunden", "pro Woche"),
    ("de", "am Tag 1 1/2 Stunden", "am Tag"),
    ("it", "al giorno 1 1/2 ore", "al giorno"),
    ("en", "next week 1 1/2 hours", "next week"),
    ("en", "every other week 1 1/2 hours", "every other week"),
    ("en", "last month 1 1/2 hours", "last month"),
    ("es", "al mes 1 1/2 horas", "al mes"),
])
def test_a_rate_or_a_period_owns_no_number(lang, text, remainder):
    assert _length(text, lang) == (timedelta(minutes=90), remainder)


@pytest.mark.parametrize("lang,text", [
    ("en", "one day 1 1/2 hours"), ("es", "un día 1 1/2 horas"),
    ("fr", "un jour 1 1/2 heure"), ("nl", "een dag 1 1/2 uur"),
])
def test_a_spelled_one_counts_the_day_1984(lang, text):
    assert _length(text, lang) == (timedelta(days=1, minutes=90), "")


@pytest.mark.parametrize("lang,text,length", [
    ("en", "day 5 1/2 hours", timedelta(minutes=30)),
    ("pt", "dia 5 1/2 hora", timedelta(minutes=30)),
    ("pt", "reunião no dia 5 1/2 hora", timedelta(minutes=30)),
    ("pt", "reunião dia 5 1/2 hora", timedelta(minutes=30)),
    ("pt", "ao dia 5 1/2 hora", timedelta(minutes=30)),
    ("it", "riunione giorno 5 1/2 ora", timedelta(minutes=30)),
    ("de", "Treffen Tag 5 1/2 Stunde", timedelta(minutes=30)),
    ("en", "meeting day 5 1/2 hours", timedelta(minutes=30)),
    ("pt", "até dia 5 1/2 hora", timedelta(minutes=30)),
    ("en", "week 5 1/2 day off", timedelta(hours=12)),
    # half a year: 2017-06-27 to 2017-12-27
    ("en", "q2 1/2 year results", timedelta(days=183)),
    ("en", "ad 500 1/2 year", timedelta(days=183)),
    ("en", "minute 5 1/2 hour", timedelta(minutes=30)),
    ("pt", "ao dia 5 1/2 horas", timedelta(minutes=30)),
    ("en", "in month 5 1/2 day off", timedelta(hours=12)),
    ("en", "in year 5 1/2 hour exam", timedelta(minutes=30)),
    ("vi", "tháng 5 1/2 ngày", timedelta(hours=12)),
])
def test_a_number_with_an_owner_keeps_apart(lang, text, length):
    assert _length(text, lang)[0] == length


@pytest.mark.parametrize("lang,text,start,remainder", [
    ("en", "q2 1/2 year results", "2017-04-01T00:00", "1/2 year results"),
    ("en", "ad 500 1/2 year", "0500-01-01T00:00", "1/2 year"),
    ("pt", "reunião dia 5 1/2 hora", "2017-07-05T00:00",
     "reunião 1/2 hora"),
    # Monday of ISO week 5 of 2017
    ("en", "in week 5 1/2 day off",
     "2017-01-30T00:00", "in 1/2 day off"),
    ("en", "holiday in week 5 1/2 day off",
     "2017-01-30T00:00", "holiday in 1/2 day off"),
    ("en", "exam week 5 1/2 day off",
     "2017-01-30T00:00", "exam 1/2 day off"),
    ("de", "KW 5 1/2 Tag frei",
     "2017-01-30T00:00", "1/2 Tag frei"),
    ("de", "Kalenderwoche 5 1/2 Tag frei",
     "2017-01-30T00:00", "1/2 Tag frei"),
    ("de", "in Woche 5 1/2 Tag frei",
     "2017-01-30T00:00", "in 1/2 Tag frei"),
    ("nl", "in week 5 1/2 dag vrij",
     "2017-01-30T00:00", "in 1/2 dag vrij"),
    ("da", "i uge 5 1/2 dag fri",
     "2017-01-30T00:00", "i 1/2 dag fri"),
    ("sv", "i vecka 5 1/2 dag ledig",
     "2017-01-30T00:00", "i 1/2 dag ledig"),
    ("nb", "i uke 5 1/2 dag fri",
     "2017-01-30T00:00", "i 1/2 dag fri"),
    ("fr", "en semaine 5 1/2 jour de congé",
     "2017-01-30T00:00", "en 1/2 jour de congé"),
    ("es", "en la semana 5 1/2 día libre",
     "2017-01-30T00:00", "en la 1/2 día libre"),
    ("pt", "na semana 5 1/2 dia livre",
     "2017-01-30T00:00", "1/2 dia livre"),
    ("it", "nella settimana 5 1/2 giorno libero",
     "2017-01-30T00:00", "nella 1/2 giorno libero"),
    ("en", "week 5 1/2 day off", "2017-01-30T00:00", "1/2 day off"),
    ("da", "møde halv 3 1/2 time", "2017-06-27T14:30", "møde 1/2 time"),
    ("da", "møde ti over 5 1/2 time", "2017-06-27T17:10",
     "møde 1/2 time"),
    ("en", "quarter past 5 1/2 hour meeting", "2017-06-27T17:15",
     "1/2 hour meeting"),
    ("sv", "klockan 10 i 2 1/2 timmar", "2017-06-27T22:00", ""),
    ("sv", "klockan 19, över 2 1/2 timme", "2017-06-27T19:00",
     "över 2 1/2 timme"),
    ("nl", "vergadering over 1 1/2 uur", "2017-06-27T14:34",
     "vergadering"),
    ("en", "in year 5 1/2 hour exam", "0005-01-01T00:00", "1/2 hour exam"),
    ("en", "year 5 1/2 hour exam", "0005-01-01T00:00", "1/2 hour exam"),
    ("en", "the year 200 1/2 day", "0200-01-01T00:00", "1/2 day"),
    ("en", "the year 500 1/2 years ago", "0500-01-01T00:00",
     "1/2 years ago"),
    ("vi", "tháng 5 1/2 ngày", "2018-05-01T00:00", "1/2 ngày"),
    ("pt", "ao dia 5 1/2 horas", "2017-07-05T00:00", "1/2 horas"),
    ("en", "version 4.5 last weeks release", "2017-06-19T00:00",
     "version 4.5 release"),
    ("en", "the last 2 1/2 days of march", "2018-03-01T00:00",
     "the last 2 1/2 days of"),
    ("en", "the last 2.5 days of march", "2018-03-01T00:00",
     "the last 2.5 days of"),
    ("en", "rated 4.5 last week", "2017-06-19T00:00", "rated 4.5"),
])
def test_a_whole_number_slot_takes_no_fraction(lang, text, start, remainder):
    assert _span(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang,text", [
    ("en", "the past 1 1/2 years"), ("en", "the last 2.5 days"),
    ("en", "the next 2.5 quarters"), ("en", "the last 2.5 weekends"),
    ("es", "los últimos 2 1/2 años"), ("es", "los últimos 2,5 días"),
    ("pt", "os últimos 2,5 dias"), ("de", "die letzten 2 1/2 Tage"),
    ("de", "die letzten 2,5 Tage"), ("fr", "les 2,5 dernières semaines"),
    ("en", "ad 500.5"), ("en", "300.5 bc"), ("en", "week 5.5"),
])
def test_a_run_of_periods_and_a_year_are_whole(lang, text):
    assert extract_timespan(text, lang, A) is None


@pytest.mark.parametrize("lang,text,days,remainder", [
    ("en", "every month on the 5 1/2 day off", (5,), "1/2 day off"),
    ("en", "every month on the 15 1/2 hour call", (15,), "1/2 hour call"),
    ("es", "cada mes el 5 1/2 hora de pausa", (5,), "1/2 hora de pausa"),
    ("de", "jeden Monat am 5 1/2 Stunde Pause", (5,), "1/2 Stunde Pause"),
    ("pt", "todo mês no dia 5 1/2 hora de pausa", (5,),
     "1/2 hora de pausa"),
    # the fraction counts a unit, and the text names no day
    ("en", "every month on the 1.5 hour call", (), "on the 1.5 hour call"),
    ("en", "every month on the 5", (5,), ""),
])
def test_a_monthly_rule_takes_a_whole_day(lang, text, days, remainder):
    got = extract_recurrence(text, lang, A)
    assert got.recurrence.freq == "MONTHLY"
    assert got.recurrence.bymonthday == days
    assert got.remainder == remainder


@pytest.mark.parametrize("lang,text", [
    ("en", "every year on may 2.5"), ("en", "every year on 2.5 may"),
    ("en", "every year on the 2.5 of may"), ("en", "every month on the 5.5"),
    ("en", "the 5.5 of every month"), ("en", "every quarter on the 5.5"),
    ("en", "on the 5.5 every month"), ("en", "2.5 may every year"),
    ("en", "every year on may 2.5 pay rent"), ("it", "il 5,5 di ogni mese"),
    ("es", "todos los años el 2,5 de mayo"), ("es", "el 5,5 de cada mes"),
    ("pt", "todos os meses no dia 5,5"), ("fr", "tous les mois le 5,5"),
    ("de", "jeden Monat am 5,5"), ("it", "ogni mese il 5,5"),
])
def test_a_rule_with_a_fraction_for_its_day_is_no_rule(lang, text):
    assert extract_recurrence(text, lang, A) is None


@pytest.mark.parametrize("lang,text,clock,remainder", [
    ("en", "at quarter past 5 1/2 hours of rest", "17:15", "1/2 hours of rest"),
    ("en", "at half past 5 1/2 hours", "17:30", "1/2 hours"),
    ("en", "at quarter past 1 1/2 hours", "13:15", "1/2 hours"),
    ("en", "ten past 5 1/2 hour meeting", "17:10", "1/2 hour meeting"),
    ("en", "ten past 5 1/2 hours", "17:10", "1/2 hours"),
    ("en", "ten to 5 1/2 hour call", "16:50", "1/2 hour call"),
    ("en", "half 5 1/2 hour call", "17:30", "1/2 hour call"),
    ("de", "Viertel nach 5 1/2 Stunden", "17:15", "1/2 Stunden"),
    ("de", "halb 3 1/2 Stunden", "14:30", "1/2 Stunden"),
    ("de", "zehn vor halb 5 1/2 Stunde", "16:20", "1/2 Stunde"),
    ("sv", "kvart över 5 1/2 timmar", "17:15", "1/2 timmar"),
    ("da", "kvart over 5 1/2 timer", "17:15", "1/2 timer"),
    ("nl", "kwart over 5 1/2 uren", "17:15", "1/2 uren"),
    ("pl", "kwadrans po 5 1/2 godziny", "17:15", "1/2 godziny"),
    ("pl", "wpół do 3 1/2 godziny", "14:30", "1/2 godziny"),
    ("pl", "za kwadrans 5 1/2 godziny", "16:45", "1/2 godziny"),
    ("cs", "čtvrt po 5 1/2 hodiny", "17:15", "1/2 hodiny"),
    ("cs", "v půl 3 1/2 hodiny", "14:30", "1/2 hodiny"),
    ("cs", "čtvrt na 5 1/2 hodiny", "16:15", "1/2 hodiny"),
    ("sk", "štvrť na 5 1/2 hodiny", "16:15", "1/2 hodiny"),
    ("uk", "чверть на 5 1/2 години", "16:15", "1/2 години"),
    ("ru", "без четверти 5 1/2 часа", "16:45", "1/2 часа"),
    ("hr", "četvrt do 5 1/2 sata", "16:45", "1/2 sata"),
    ("hr", "pola 3 1/2 sata", "14:30", "1/2 sata"),
    ("sl", "ob pol 3 1/2 ure", "14:30", "1/2 ure"),
    ("ca", "dos quarts de 5 1/2 hora", "16:30", "1/2 hora"),
    ("ca", "un quart de 5 1/2 hora", "16:15", "1/2 hora"),
    ("ca", "tres quarts de 5 1/2 hora", "16:45", "1/2 hora"),
])
def test_a_whole_clock_phrase_owns_its_hour(lang, text, clock, remainder):
    assert _span(text, lang) == (f"2017-06-27T{clock}", remainder)
    assert _length(text, lang)[0] == timedelta(minutes=30)


@pytest.mark.parametrize("lang,text,length", [
    ("en", "from five to 10 1/2 hours", timedelta(hours=10, minutes=30)),
    ("de", "um 5 nach 1 1/2 Stunden", timedelta(minutes=90)),
    ("es", "a las 10 para 2 1/2 horas", timedelta(hours=2, minutes=30)),
    ("pl", "spotkanie o 5 1/2 godziny", timedelta(hours=5, minutes=30)),
    ("ru", "в 5 1/2 часа", timedelta(hours=5, minutes=30)),
])
def test_a_plural_after_an_open_joining_word_counts_the_number(lang, text,
                                                               length):
    assert _length(text, lang)[0] == length


@pytest.mark.xfail(strict=True, reason="#2045")
@pytest.mark.parametrize("lang,text,clock", [
    ("de", "um 5 nach 1 1/2 Stunden", "13:05"),
    ("it", "un quarto alle 5 1/2 ore", "16:45"),
])
def test_a_clock_with_an_open_joining_word_2045(lang, text, clock):
    assert _span(text, lang)[0] == f"2017-06-27T{clock}"


@pytest.mark.xfail(strict=True, reason="#2045")
@pytest.mark.parametrize("lang,text,clock", [
    # the clock words are two tokens
    ("ga", "cruinniú ag ceathrú tar éis 5 1/2 uair", "17:15"),
    ("cy", "cyfarfod am hanner awr wedi 5 1/2 awr", "17:30"),
    # no clock word before the minutes
    ("en", "10 past 5 1/2 hour meeting", "17:10"),
    ("en", "meeting 20 to 5 1/2 hour long", "16:40"),
    ("hr", "petnaest do 5 1/2 sata", "16:45"),
])
def test_a_clock_with_minutes_owns_its_hour_2045(lang, text, clock):
    got = extract_timespan(text, lang, A)
    assert got is not None
    assert str(got.span.start)[:16] == f"2017-06-27T{clock}"
    assert _length(text, lang)[0] == timedelta(minutes=30)


@pytest.mark.parametrize("lang,text,freq,month,day,remainder", [
    ("en", "take the 2.5 mg pill every month on the 5th", "MONTHLY", (),
     (5,), "take the 2.5 mg pill"),
    ("en", "every month on the 5th pay the 2.5 percent fee", "MONTHLY", (),
     (5,), "pay the 2.5 percent fee"),
    ("en", "the 1.5 km race every month on the 5th", "MONTHLY", (), (5,),
     "the 1.5 km race"),
    ("en", "every year on christmas run the 5.5 km race", "YEARLY", (12,),
     (25,), "run the 5.5 km race"),
    ("en", "every year on may 2 the 3.5 mile run", "YEARLY", (5,), (2,),
     "the 3.5 mile run"),
    ("en", "every january the 3.5 mile run", "YEARLY", (1,), (1,),
     "the 3.5 mile run"),
    ("en", "every january 1.5 mile run", "YEARLY", (1,), (1,),
     "1.5 mile run"),
    ("en", "every year on may the 3.5 mile run", "YEARLY", (5,), (1,),
     "the 3.5 mile run"),
    ("en", "monthly pay the 2.5 percent fee", "MONTHLY", (), (),
     "pay the 2.5 percent fee"),
    ("en", "every quarter pay the 7.5 percent tax", "MONTHLY", (), (),
     "pay the 7.5 percent tax"),
    ("es", "todos los meses el día 5 pagar el 2,5 por ciento", "MONTHLY", (),
     (5,), "pagar el 2,5 por ciento"),
    ("de", "jeden Monat am 5. die 2,5 Prozent zahlen", "MONTHLY", (), (5,),
     "die 2,5 Prozent zahlen"),
    ("de", "jedes Jahr am 2. Mai der 5,5 km Lauf", "YEARLY", (5,), (2,),
     "der 5,5 km Lauf"),
    ("fr", "chaque mois le 5 payer les 2,5 euros", "MONTHLY", (), (5,),
     "payer les 2,5 euros"),
    ("it", "ogni mese il 5 pagare i 2,5 euro", "MONTHLY", (), (5,),
     "pagare i 2,5 euro"),
    ("nl", "elke maand op de 5e de 2,5 euro betalen", "MONTHLY", (), (5,),
     "de 2,5 euro betalen"),
])
def test_a_fraction_elsewhere_leaves_the_rule(lang, text, freq, month, day,
                                              remainder):
    rule, rest = extract_recurrence(text, lang, A)
    assert (rule.freq, rule.bymonth, rule.bymonthday, rest) == (
        freq, month, day, remainder)


@pytest.mark.xfail(strict=True, reason="#1997")
def test_a_singular_after_a_rate_and_a_date_word_1997():
    assert _length("al giorno 1 1/2 ora", "it")[0] == timedelta(minutes=90)


@pytest.mark.xfail(strict=True, reason="#2021")
@pytest.mark.parametrize("lang,text", [
    ("pl", "na dzień 1 1/2 godziny"), ("ro", "pe zi 1 1/2 ore"),
    ("ru", "в день 1 1/2 часа"), ("bg", "на ден 1 1/2 часа"),
    ("ast", "al día 1 1/2 hores"), ("an", "al día 1 1/2 horas"),
    ("oc", "al jorn 1 1/2 oras"), ("mwl", "al die 1 1/2 horas"),
    ("pt", "ao dia 1 1/2 horas"),
])
def test_a_rate_word_with_no_list_2021(lang, text):
    assert _length(text, lang)[0] == timedelta(minutes=90)


@pytest.mark.xfail(strict=True, reason="#1996")
@pytest.mark.parametrize("text,start", [
    ("1 to 2 hours ago", "2017-06-27T11:04"),
    ("1 1/2 to 2 1/2 hours ago", "2017-06-27T10:34"),
])
def test_a_range_of_hours_ago_1996(text, start):
    assert _span(text, "en") == (start, "")


@pytest.mark.xfail(strict=True, reason="#1998")
@pytest.mark.parametrize("text", [
    "2.5 weekends ago", "in 2.5 business days", "2.5 mondays from now",
    "2.5 mondays ago", "the monday after the 5.5",
])
def test_a_count_of_named_days_is_whole_1998(text):
    assert extract_timespan(text, "en", A) is None


def test_a_repeated_fraction_is_no_interval():
    assert extract_recurrence("from 1.5 in 1.5 days", "en", A) is None


@pytest.mark.xfail(strict=True, reason="#1998")
def test_an_unread_day_gives_no_rule_1998():
    # the point is no decimal mark in Spanish, so "2.5" is not read at all
    assert extract_recurrence("todos los años el 2.5 de mayo", "es",
                              A) is None


@pytest.mark.xfail(strict=True, reason="#1998")
def test_a_million_and_a_half_years_1998():
    # 2017 - 1,500,000
    got = extract_timespan("a million and a half years ago", "en", A)
    assert got.span.start.year == -1497983
