"""A weekday with its time of day in front of a week or a month, and
two days that each have a part of the day.

Said on Wednesday 10 June 2026: the Fridays are 5, 12, 19 and 26 June.  The
bands are those of the Unicode CLDR 47 day-period rules that
chronologia/dayparts.py holds.
"""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import chronologia
from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)
from chronologia.extract.timespan import _glue_words, _timespan_engine

HOURS = (9, 14, 22)


def june(day, hour=0):
    return datetime(2026, 6, 1) + timedelta(days=day - 1, hours=hour)


def readings(text, lang, hour):
    """The span of each reader that gives one, and those of the candidates."""
    anchor = datetime(2026, 6, 10, hour)
    assert extract_recurrence(text, lang, anchor) is None
    one = [extract_timespan(text, lang, anchor).span,
           extract_event(text, lang, anchor).span]
    return ([(s.start_datetime, s.end_datetime) for s in one],
            [(c.span.start_datetime, c.span.end_datetime)
             for c in extract_candidates(text, lang, anchor)])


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
    one, candidates = readings(text, lang, hour)
    assert one == [want, want]
    assert want in candidates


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
    one, candidates = readings(text, lang, hour)
    assert one == [want, want]
    assert want in candidates


@pytest.mark.parametrize("text,lang,start,end,left", [
    ("friday evening in october", "en", (2026, 10), (2026, 11),
     "friday evening"),
    ("friday evening in june at 8", "en", (2026, 6), (2026, 7),
     "friday evening at 8"),
    ("Montag Abend im Januar", "de", (2027, 1), (2027, 2), "Montag Abend"),
    ("vendredi soir en octobre", "fr", (2026, 10), (2026, 11),
     "vendredi soir"),
    ("péntek este októberben", "hu", (2026, 10), (2026, 11), "péntek este"),
    ("в пятницу вечером в октябре", "ru", (2026, 10), (2026, 11),
     "в пятницу вечером"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_month_is_the_reading(text, lang, start, end, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (datetime(*start, 1),
                                              datetime(*end, 1))
    assert got.remainder == left


@pytest.mark.parametrize("text,day,start,end,left", [
    ("friday evening this month", 12, 18, 21, "this month"),
    ("friday evening next month", 12, 18, 21, "next month"),
    ("friday evening, next week we travel", 12, 18, 21, "next week we travel"),
    ("friday evening next month we move", 12, 18, 21, "next month we move"),
    ("friday evening and next week", 12, 18, 21, "and next week"),
    # a comma before a count leaves the part of the day unread
    ("friday evening, in two weeks we move", 12, 0, 24,
     "evening, in two weeks we move"),
    ("friday evening; in two weeks we move", 12, 18, 21, "in two weeks we move"),
    ("friday evening. in two weeks we move", 12, 18, 21, "in two weeks we move"),
    ("friday evening and in two weeks", 12, 18, 21, "and in two weeks"),
    ("friday evening then in two weeks", 12, 18, 21, "then in two weeks"),
    ("friday evening, two weeks ago we met", 12, 0, 24,
     "evening, two weeks ago we met"),
    ("friday evening, last week i worked", 12, 18, 21, "last week i worked"),
    ("friday evening; last week i worked", 12, 18, 21, "last week i worked"),
    ("friday evening, in week 26 we travel", 12, 18, 21, "in week 26 we travel"),
    ("friday evening, the week after we travel", 12, 18, 21,
     "the week after we travel"),
    ("friday at 8, in october we move", 12, 8, 8 + 1 / 60, "in october we move"),
    ("friday evening then in october", 12, 18, 21, "then in october"),
    ("friday evening not next week", 12, 18, 21, "not next week"),
    ("tomorrow evening next week", 11, 18, 21, "next week"),
    ("friday evening june 12", 12, 18, 21, ""),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_day_keeps_its_reading(text, day, start, end, left, hour):
    got = extract_timespan(text, "en", datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (june(day, start), june(day, end))
    assert got.remainder == left


@pytest.mark.parametrize("text,lang,start", [
    ("dinner friday at 8, in two weeks i have an exam", "en", (12, 8)),
    ("dinner friday evening at 8, in two weeks i have an exam", "en", (12, 20)),
    ("dinner friday at 8 pm, in three weeks we move", "en", (12, 20)),
    ("Essen Freitag um 20 Uhr, in zwei Wochen habe ich Prüfung", "de", (12, 20)),
    ("dinner friday evening, in two months i have an exam", "en", (12, 0)),
    ("dinner friday evening, in a year we marry", "en", (12, 0)),
    ("cena el viernes a las 9. en dos semanas examen", "es", (12, 9)),
    ("cena el viernes a las 9. la próxima semana examen", "es", (12, 9)),
    ("Essen Freitag Abend um 9. Nächste Woche Prüfung", "de", (12, 21)),
    ("venerdì alle 9, la prossima settimana partiamo", "it", (12, 9)),
    ("friday at 8 pm next week", "en", (19, 20)),
    # a weekday with no time takes the count
    ("dinner friday, in two weeks i have an exam", "en", (26, 0)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_count_behind_a_break(text, lang, start, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert got.span.start_datetime == june(*start)


@pytest.mark.parametrize("text,anchor,start", [
    ("exam in two days at 9, friday evening dinner", datetime(2026, 6, 14, 22),
     (16, 9)),
    ("exam in two weeks at 9, friday at 8 dinner", datetime(2026, 6, 10, 9),
     (24, 9)),
    ("in two days at 8 friday at 9 dentist", datetime(2026, 6, 10, 9), (12, 9)),
])
def test_a_count_in_front_has_the_clock(text, anchor, start):
    got = extract_timespan(text, "en", anchor)
    assert got.span.start_datetime == june(*start)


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


@pytest.mark.parametrize("text,lang,day,said,left", [
    ("tomorrow at 8 and friday evening in october", "en", 11, 8,
     "and friday evening in october"),
    ("dentist tomorrow at 3 pm, party friday evening in october", "en", 11, 15,
     "dentist party friday evening in october"),
    ("today at 9 i booked a table for friday evening in december", "en", 10, 9,
     "i booked a table for friday evening in december"),
    ("the meeting is on june 20 at 7 pm, not friday evening in july", "en",
     20, 19, "the meeting is not friday evening in july"),
    ("the shop is closed today at 5 pm and every friday evening in summer",
     "en", 10, 17,
     "the shop is closed and every friday evening in summer"),
    ("tomorrow at 8, and friday evening next year", "en", 11, 8,
     "and friday evening next year"),
    ("morgen um 8 und Freitag Abend im Oktober", "de", 11, 8,
     "und Freitag Abend im Oktober"),
    ("завтра в 8 часов и в пятницу вечером в октябре", "ru", 11, 8,
     "и в пятницу вечером в октябре"),
    ("amanhã às 8 e sexta à noite em outubro", "pt", 11, 8,
     "e sexta à noite em outubro"),
    ("segunda às 9 e sexta à noite em outubro", "pt", 15, 9,
     "e sexta à noite em outubro"),
    ("hoje às 17h e sexta à noite em julho", "pt", 10, 17,
     "e sexta à noite em julho"),
    ("amanhã às 15h e sexta à noite no mês que vem", "pt-BR", 11, 15,
     "e sexta à noite no mês que vem"),
    ("заўтра а 8 гадзіне і ў пятніцу вечарам у кастрычніку", "be", 11, 8,
     "і ў пятніцу вечарам у кастрычніку"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_another_day_keeps_its_clock(text, lang, day, said, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert got.span.start_datetime == june(day, said)
    assert got.span.end_datetime == june(day, said) + timedelta(minutes=1)
    assert got.remainder == left


@pytest.mark.parametrize("text,lang,month,left", [
    ("at 8 on friday evening in october", "en", 10, "at 8 on friday evening"),
    ("friday at 8 in the evening in october", "en", 10,
     "friday at 8 in the evening"),
    ("friday evening this june", "en", 6, "friday evening"),
    ("um 8 am Freitag Abend im Oktober", "de", 10, "um 8 am Freitag Abend"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_each_time_of_the_weekday_goes_with_it(text, lang, month, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (
        datetime(2026, month, 1), datetime(2026, month + 1, 1))
    assert got.remainder == left


SUNDAY = datetime(2026, 6, 14, 9)
CHRISTMAS = datetime(2026, 12, 23, 9)  # a Wednesday; 25 December is a Friday


@pytest.mark.parametrize("text,lang,anchor,start,end", [
    ("friday evening next week", "en", SUNDAY, (2026, 6, 19, 18),
     (2026, 6, 19, 21)),
    ("friday evening this week", "en", SUNDAY, (2026, 6, 12, 18),
     (2026, 6, 12, 21)),
    ("friday evening last week", "en", SUNDAY, (2026, 6, 5, 18),
     (2026, 6, 5, 21)),
    ("friday evening in two weeks", "en", SUNDAY, (2026, 6, 26, 18),
     (2026, 6, 26, 21)),
    ("Freitag Abend nächste Woche", "de", SUNDAY, (2026, 6, 19, 18),
     (2026, 6, 20, 0)),
    ("friday evening in june", "en", SUNDAY, (2026, 6, 1, 0),
     (2026, 7, 1, 0)),
    ("friday evening next week", "en", CHRISTMAS, (2027, 1, 1, 18),
     (2027, 1, 1, 21)),
    ("monday evening next week", "en", CHRISTMAS, (2026, 12, 28, 18),
     (2026, 12, 28, 21)),
    ("friday evening last week", "en", CHRISTMAS, (2026, 12, 18, 18),
     (2026, 12, 18, 21)),
    ("friday evening in two weeks", "en", CHRISTMAS, (2027, 1, 8, 18),
     (2027, 1, 8, 21)),
    ("vendredi soir la semaine prochaine", "fr", CHRISTMAS, (2027, 1, 1, 18),
     (2027, 1, 2, 0)),
    ("friday evening in january", "en", CHRISTMAS, (2027, 1, 1, 0),
     (2027, 2, 1, 0)),
    # a numbered week is a week of the current year
    ("friday evening in week 1", "en", CHRISTMAS, (2026, 1, 2, 18),
     (2026, 1, 2, 21)),
])
def test_on_a_sunday_and_at_the_end_of_the_year(text, lang, anchor, start, end):
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start_datetime, got.span.end_datetime) == (
        datetime(*start), datetime(*end))


WEDNESDAY = datetime(2026, 6, 10, 9)


@pytest.mark.parametrize("text,lang,anchor,start,end,left", [
    ("from friday evening to sunday evening next week", "en", WEDNESDAY,
     (12, 18), (14, 21), "next week"),
    ("friday evening to sunday evening last week", "en", WEDNESDAY,
     (12, 18), (14, 21), "last week"),
    ("from friday evening to sunday evening in week 26", "en", WEDNESDAY,
     (12, 18), (14, 21), "in week 26"),
    ("from friday evening next week to sunday", "en", WEDNESDAY,
     (12, 18), (15, 0), "next week"),
    ("i am away from friday evening to monday morning this week", "en",
     WEDNESDAY, (12, 18), (15, 12), "i am away this week"),
    ("from saturday evening to monday morning this week", "en", WEDNESDAY,
     (13, 18), (15, 12), "this week"),
    ("van vrijdagavond tot maandagochtend deze week", "nl", WEDNESDAY,
     (12, 18), (15, 12), "deze week"),
    ("we are away from friday evening to sunday evening and back next week",
     "en", SUNDAY, (19, 18), (21, 21), "we are away and back next week"),
    ("from friday evening to sunday evening, next week i work", "en", SUNDAY,
     (19, 18), (21, 21), "next week i work"),
    ("open from monday morning to friday evening every week", "en", WEDNESDAY,
     (15, 6), (19, 21), "open every week"),
    ("from monday morning to friday evening the whole week", "en", WEDNESDAY,
     (15, 6), (19, 21), "the whole week"),
    ("from friday evening to friday next week", "en", SUNDAY,
     (19, 18), (20, 0), ""),
    ("we booked the hotel from friday evening to sunday evening in the first"
     " week of july", "en", WEDNESDAY, (12, 18), (15, 0),
     "we booked the hotel evening in the first week of july"),
    ("von Freitag Abend bis Sonntag Abend nächste Woche mit dem Zug", "de",
     WEDNESDAY, (12, 18), (15, 0), "nächste Woche mit dem Zug"),
])
def test_a_range_leaves_the_week_unread(text, lang, anchor, start, end, left):
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start_datetime, got.span.end_datetime) == (
        june(*start), june(*end))
    assert got.remainder == left


def test_the_other_readers_leave_the_week_of_a_range():
    text = "from friday evening to sunday evening next week"
    assert [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, "en", WEDNESDAY)] == [
        (june(12, 18), june(14, 21)), (june(15), june(22))]
    first = extract_candidates(text, "en", WEDNESDAY)[0].span
    assert (first.start_datetime, first.end_datetime) == (
        june(12, 18), june(14, 21))
    rule = extract_recurrence("every day " + text, "en", WEDNESDAY)
    assert str(rule[0]) == "FREQ=DAILY;UNTIL=20260614T180000"


@pytest.mark.parametrize("text,lang,anchor,mentions", [
    ("meeting monday morning next week from 9 am to 11 am", "en", WEDNESDAY,
     [((15, 6), (15, 12)), ((15, 0), (22, 0)), ((10, 9), (10, 11, 1))]),
    ("book the room monday morning next week from 9:00 to 11:00", "en",
     WEDNESDAY, [((15, 6), (15, 12)), ((15, 0), (22, 0)), ((10, 9), (10, 11, 1))]),
    ("training on tuesday afternoon next week from 2 pm to 4 pm", "en",
     WEDNESDAY, [((16, 12), (16, 18)), ((15, 0), (22, 0)), ((10, 14), (10, 16, 1))]),
    ("friday evening next week from 8 pm to 9 pm", "en", SUNDAY,
     [((19, 18), (19, 21)), ((15, 0), (22, 0)), ((14, 20), (14, 21, 1))]),
    # one of the two clocks has no mark of a clock
    ("monday morning next week from 9 to 11 am", "en", WEDNESDAY,
     [((15, 6), (15, 12)), ((10, 9), (10, 11, 1))]),
    ("monday morning next week, from 9 am to 11", "en", WEDNESDAY,
     [((15, 6), (15, 12)), ((10, 9), (10, 11, 1))]),
    ("monday morning next week at the gym from 9 to 11 am", "en", WEDNESDAY,
     [((15, 6), (15, 12)), ((10, 9), (10, 11, 1))]),
    ("lunedì mattina la prossima settimana dalle 9 alle 11", "it", WEDNESDAY,
     [((15, 6), (15, 12)), ((10, 9), (10, 11, 1))]),
    ("mandag morgen næste uge fra klokken 9 til 11", "da", WEDNESDAY,
     [((15, 5), (15, 10)), ((10, 9), (10, 11, 1))]),
])
def test_a_clock_range_behind_the_week_keeps_the_day(text, lang, anchor, mentions):
    assert [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, lang, anchor)] == [
        (june(*start[:2]) + timedelta(minutes=sum(start[2:])),
         june(*end[:2]) + timedelta(minutes=sum(end[2:])))
        for start, end in mentions]


@pytest.mark.parametrize("text,start,end", [
    ("vergadering maandagochtend volgende week van 9 tot 11 uur", (15, 6), (15, 11)),
    ("vergadering dinsdagmiddag volgende week van 14 tot 16 uur", (16, 12), (16, 16)),
    # the weekday is that of this week, as a range leaves the week unread
    ("maandagochtend in week 26 van 9 tot 11 uur", (15, 6), (15, 11)),
    ("vergadering maandagochtend van volgende week van 9 tot 11 uur", (15, 6), (15, 11)),
    ("vergadering maandagochtend de volgende week van 9 tot 11 uur", (15, 6), (15, 11)),
    ("vrijdagavond volgende week van 20 tot 22 uur", (12, 18), (12, 22)),
    ("vergadering vrijdagochtend van deze week van 9 tot 11 uur", (12, 6), (12, 11)),
    ("vergadering vrijdagmiddag van deze week van 14 tot 16 uur", (12, 12), (12, 16)),
    ("vrijdagavond van deze week van 20 tot 22 uur", (12, 18), (12, 22)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_end_hour_is_no_length_of_the_event(text, start, end, hour):
    event = extract_event(text, "nl", datetime(2026, 6, 10, hour))
    assert (event.span.start_datetime, event.span.end_datetime) == (
        june(*start), june(*end) + timedelta(minutes=1))
    assert event.duration is None


@pytest.mark.parametrize("text,lang,day,hour", [
    ("at 8 in the cinema tuesday evening next week, at 9 in the bar", "en", 16, 20),
    ("at 8 in the cinema tuesday evening next week at 9 in the bar", "en", 16, 20),
    ("at 8 in the cinema friday evening this week; at 9 in the bar", "en", 12, 20),
    ("um 8 uhr im kino dienstag abend nächste woche dann um 9 uhr bei anna",
     "de", 16, 20),
    ("à 9 heures avec anna mardi soir la semaine prochaine, à 8 heures avec bob",
     "fr", 16, 21),
    ("às 8 no cinema terça à noite na próxima semana e às 9 com a ana", "pt",
     16, 20),
])
def test_the_first_of_two_clocks_is_that_of_the_evening(text, lang, day, hour):
    first = extract_timespans(text, lang, WEDNESDAY)[0].span
    assert first.start_datetime == june(day, hour)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2523")
@pytest.mark.parametrize("text,lang,day,hour", [
    ("friday evening next week", "en", 19, 18),
    ("friday evening next week at 8", "en", 19, 20),
    ("Freitag Abend nächste Woche", "de", 19, 18),
    ("vendredi soir la semaine prochaine", "fr", 19, 18),
    ("see you at 8 in the cinema friday evening next week", "en", 19, 20),
    ("see you at 1 in the club friday night next week", "en", 20, 1),
])
def test_the_list_gives_the_week_to_the_weekday(text, lang, day, hour):
    assert [m.span.start_datetime for m in extract_timespans(
        text, lang, WEDNESDAY)] == [june(day, hour)]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2523")
def test_the_list_gives_the_month_for_the_weekday():
    # 1 October 2026 is a Thursday
    first = extract_timespans("friday evening in october", "en", WEDNESDAY)[0].span
    assert first.start_datetime != datetime(2026, 10, 1, 18)


@pytest.mark.parametrize("text,said", [
    ("friday at 8 pm in october", datetime(2026, 10, 1, 20)),
    ("tomorrow at 8 and friday evening in october", june(11, 8)),
])
def test_the_list_keeps_the_clock_beside_a_month(text, said):
    assert extract_timespans(text, "en", WEDNESDAY)[0].span.start_datetime == said


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2526")
@pytest.mark.parametrize("text", [
    "friday evening at 8 tomorrow at 9 dentist",
    "friday evening this week at 8 pm tomorrow at 9 am dentist",
])
def test_the_clock_of_the_next_event_leaves_the_first_one(text):
    span = extract_timespan(text, "en", WEDNESDAY).span
    assert span.start_datetime == june(12, 20)


def test_a_length_behind_the_week_stays():
    event = extract_event("vergadering maandagochtend volgende week 2 uur",
                          "nl", WEDNESDAY)
    assert event.duration == timedelta(hours=2)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2507")
@pytest.mark.parametrize("text,lang", [
    ("segunda de manhã na próxima semana das 9 às 11", "pt"),
    ("lundi matin la semaine prochaine de 9 à 11 heures", "fr"),
    ("o luns pola mañá a próxima semana de 9 a 11", "gl"),
])
def test_a_clock_range_with_a_common_word_opens_at_its_first_hour(text, lang):
    spans = [m.span for m in extract_timespans(text, lang, WEDNESDAY)]
    assert june(15, 9) in [s.start_datetime for s in spans]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1453")
@pytest.mark.parametrize("text,start,end", [
    ("from friday evening to sunday evening next week", (19, 18), (21, 21)),
    ("from friday evening to sunday evening last week", (5, 18), (7, 21)),
    ("from friday evening to sunday evening in week 26", (26, 18), (28, 21)),
])
def test_the_week_behind_a_range_is_the_week_of_both_days(text, start, end):
    span = extract_timespan(text, "en", WEDNESDAY).span
    assert (span.start_datetime, span.end_datetime) == (june(*start), june(*end))


AND_IS_A_LINK_WORD = {
    "be": "заўтра а 8 гадзіне і ў пятніцу вечарам у кастрычніку",
    "it": "domani alle 8 e venerdì sera in ottobre",
    "kab": "azekka ɣef 8 d lǧemɛa tameddit tubeṛ",
    "pt": "amanhã às 8 e sexta à noite em outubro",
}


def test_locales_with_a_word_for_and_that_is_also_a_link_word():
    root = Path(chronologia.__file__).parent / "locale"
    found = set()
    for lang in sorted(p.name for p in root.iterdir() if p.is_dir()):
        try:
            spec = _timespan_engine(lang).spec
        except NotImplementedError:
            continue
        if spec.connectors.get("and", frozenset()) & _glue_words(spec):
            found.add(lang)
    assert found == set(AND_IS_A_LINK_WORD)


@pytest.mark.parametrize("lang", [
    "be", "pt",
    pytest.param("it", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="chronologia#2475")),
    pytest.param("kab", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="chronologia#2475")),
])
def test_and_does_not_join_a_clock_to_the_next_weekday(lang):
    got = extract_timespan(AND_IS_A_LINK_WORD[lang], lang,
                           datetime(2026, 6, 10, 9))
    assert got.span.start_datetime == june(11, 8)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2474")
@pytest.mark.parametrize("text", [
    "friday in october at 8 pm",
    "friday in october in the evening",
    "evening of friday in october",
    "at 8 on friday in october",
    "on friday evening, october",
    "in october on friday evening",
])
def test_a_time_apart_from_the_weekday_or_the_month(text):
    span = extract_timespan(text, "en", datetime(2026, 6, 10, 9)).span
    # 1 October 2026 is a Thursday
    assert span.start_datetime.weekday() == 4 or span.end_datetime == datetime(
        2026, 11, 1)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2476")
def test_a_swedish_clock_with_a_preposition_before_the_weekday():
    assert extract_timespan("klockan 8 på fredag kväll i oktober", "sv",
                            datetime(2026, 6, 10, 9)) is not None
