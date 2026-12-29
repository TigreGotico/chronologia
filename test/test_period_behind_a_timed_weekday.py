"""A weekday with its time of day in front of a week or a longer period, and
two days that each have a part of the day.

Said on Wednesday 10 June 2026: the Fridays are 5, 12, 19 and 26 June.  The
bands are those of the Unicode CLDR 47 day-period rules that
chronologia/dayparts.py holds.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 14, 22)


def june(day, hour=0):
    return datetime(2026, 6, 1) + timedelta(days=day - 1, hours=hour)


def readings(text, lang, hour):
    """The span of each reader that gives one, and the spans of the others."""
    anchor = datetime(2026, 6, 10, hour)
    assert extract_recurrence(text, lang, anchor) is None
    one = [extract_timespan(text, lang, anchor).span,
           extract_event(text, lang, anchor).span]
    lists = [[m.span for m in read(text, lang, anchor)]
             for read in (extract_timespans, extract_candidates)]
    return ([(s.start_datetime, s.end_datetime) for s in one],
            [[(s.start_datetime, s.end_datetime) for s in spans] for spans in lists])


@pytest.mark.parametrize("text,lang,day,start,end", [
    ("friday evening next week", "en", 19, 18, 21),
    ("friday evening of next week", "en", 19, 18, 21),
    ("on friday evening in the next week", "en", 19, 18, 21),
    ("friday night next week", "en", 19, 21, 30),
    ("friday evening this week", "en", 12, 18, 21),
    ("monday evening this week", "en", 8, 18, 21),
    ("wednesday morning this week", "en", 10, 6, 12),
    ("friday evening last week", "en", 5, 18, 21),
    ("friday evening in week 26", "en", 26, 18, 21),
    ("the plan for friday evening of the week before last", "en", -2, 18, 21),
    ("next week friday evening", "en", 19, 18, 21),
    ("friday next week in the evening", "en", 19, 18, 21),
    ("Freitag Abend nächste Woche", "de", 19, 18, 24),
    ("Freitag Abend letzte Woche", "de", 5, 18, 24),
    ("Montag Abend dieser Woche", "de", 8, 18, 24),
    ("vrijdagavond volgende week", "nl", 19, 18, 24),
    ("fredag kväll nästa vecka", "sv", 19, 18, 24),
    ("fredag kveld neste uke", "nb", 19, 18, 24),
    ("fredag aften næste uge", "da", 19, 18, 24),
    ("el viernes por la noche la próxima semana", "es", 19, 20, 24),
    ("vendredi soir la semaine prochaine", "fr", 19, 18, 24),
    ("venerdì sera la prossima settimana", "it", 19, 18, 24),
    ("sexta à noite na próxima semana", "pt", 19, 19, 24),
    ("в пятницу вечером на следующей неделе", "ru", 19, 18, 24),
    ("w piątek wieczorem w przyszłym tygodniu", "pl", 19, 18, 21),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_week_names_the_week_of_the_weekday(text, lang, day, start, end,
                                                hour):
    want = (june(day, start), june(day, end))
    one, lists = readings(text, lang, hour)
    assert one == [want, want]
    assert all(want in spans for spans in lists)


@pytest.mark.parametrize("text,lang,start,end", [
    ("friday evening in two weeks", "en", 18, 21),
    ("friday at 8 in two weeks", "en", 8, 8 + 1 / 60),
    ("Freitag Abend in zwei Wochen", "de", 18, 24),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_count_of_weeks(text, lang, start, end, hour):
    one, _ = readings(text, lang, hour)
    assert one == [(june(26, start), june(26, end))] * 2


@pytest.mark.parametrize("text,lang,hour_said", [
    ("friday evening next week at 8", "en", 20),
    ("friday evening at 8 next week", "en", 20),
    ("at 8 on friday evening next week", "en", 20),
    ("friday at 8 in the evening next week", "en", 20),
    ("friday at 8 next week", "en", 8),
    ("Freitag Abend nächste Woche um 8", "de", 20),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_clock_beside_the_week(text, lang, hour_said, hour):
    start = june(19, hour_said)
    want = (start, start + timedelta(minutes=1))
    one, lists = readings(text, lang, hour)
    assert one == [want, want]
    assert all(want in spans for spans in lists)


@pytest.mark.parametrize("text,lang,start,end,left", [
    ("friday evening in october", "en", (2026, 10), (2026, 11),
     "friday evening"),
    ("friday evening in june at 8", "en", (2026, 6), (2026, 7),
     "friday evening at 8"),
    ("friday evening next month", "en", (2026, 7), (2026, 8),
     "friday evening"),
    ("friday evening in 2027", "en", (2027, 1), (2028, 1),
     "friday evening"),
    ("Montag Abend im Januar", "de", (2027, 1), (2027, 2), "Montag Abend"),
    ("vendredi soir en octobre", "fr", (2026, 10), (2026, 11),
     "vendredi soir"),
    ("péntek este októberben", "hu", (2026, 10), (2026, 11), "péntek este"),
    ("в пятницу вечером в октябре", "ru", (2026, 10), (2026, 11),
     "в пятницу вечером"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_longer_period_is_the_reading(text, lang, start, end, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (datetime(*start, 1),
                                              datetime(*end, 1))
    assert got.remainder == left


@pytest.mark.parametrize("text,day,start,end,left", [
    ("friday evening this month", 12, 18, 21, "this month"),
    ("friday evening, next week we travel", 12, 18, 21, "next week we travel"),
    ("friday evening next month we move", 12, 18, 21, "next month we move"),
    ("friday evening and next week", 12, 18, 21, "and next week"),
    ("friday evening not next week", 12, 18, 21, "not next week"),
    ("tomorrow evening next week", 11, 18, 21, "next week"),
    ("friday evening june 12", 12, 18, 21, ""),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_day_keeps_its_reading(text, day, start, end, left, hour):
    got = extract_timespan(text, "en", datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (june(day, start), june(day, end))
    assert got.remainder == left


@pytest.mark.parametrize("text,lang,day,start,end,left", [
    ("monday morning or tuesday evening", "en", 15, 6, 12,
     "or tuesday evening"),
    ("yesterday evening and this morning", "en", 9, 18, 21,
     "and this morning"),
    ("tonight and tomorrow morning", "en", 10, 21, 30, "and tomorrow morning"),
    ("from friday evening to sunday morning", "en", 12, 18, 60, ""),
    ("yesterday evening and this morning at 8", "en", 9, 18, 21,
     "and this morning at 8"),
    ("Heute Abend um 8, nicht heute früh", "de", 10, 20, 20 + 1 / 60,
     "nicht heute früh"),
    ("friday evening and saturday evening next week", "en", 12, 18, 21,
     "and saturday evening next week"),
    # two parts of one day
    ("tomorrow morning and evening", "en", 11, 0, 24, "morning and evening"),
    ("Freitag Abend oder Samstag Vormittag", "de", 12, 18, 24,
     "oder Samstag Vormittag"),
    ("Montag Abend und Dienstag Vormittag", "de", 15, 18, 24,
     "und Dienstag Vormittag"),
    ("ayer por la noche y hoy por la mañana", "es", 9, 20, 24,
     "y hoy por la mañana"),
    ("hier soir et ce matin", "fr", 9, 18, 24, "et ce matin"),
    ("вчера вечером и сегодня утром", "ru", 9, 18, 24, "и сегодня утром"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_first_day_keeps_its_part(text, lang, day, start, end, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (june(day, start), june(day, end))
    assert got.remainder == left
