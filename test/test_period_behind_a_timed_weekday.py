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


@pytest.mark.parametrize("text,lang,start,end", [
    ("from friday evening to sunday evening next week", "en",
     (19, 18), (21, 21)),
    ("friday evening to sunday evening next week", "en", (19, 18), (21, 21)),
    ("from friday evening to sunday next week", "en", (19, 18), (22, 0)),
    ("thursday 6 pm to friday 9 am next week", "en",
     (18, 18), (19, 9 + 1 / 60)),
    ("from friday evening to sunday evening last week", "en",
     (5, 18), (7, 21)),
    ("von Freitag Abend bis Sonntag Abend nächste Woche", "de",
     (19, 18), (22, 0)),
    ("de vendredi soir à dimanche soir la semaine prochaine", "fr",
     (19, 18), (22, 0)),
    ("from friday evening to monday evening last week", "en",
     (-2, 18), (1, 21)),
    ("from friday evening to monday evening in week 26", "en",
     (19, 18), (22, 21)),
    ("from friday evening to sunday evening in two weeks", "en",
     (26, 18), (28, 21)),
    ("de sexta à noite a domingo à noite na próxima semana", "pt",
     (19, 19), (22, 0)),
    # less than a week between them: the start stays this week
    ("from friday evening to monday evening next week", "en",
     (12, 18), (15, 21)),
    ("from friday evening to friday next week", "en", (12, 18), (20, 0)),
    ("from friday evening next week to sunday", "en", (19, 18), (22, 0)),
    ("from friday 12 june at 6 pm to sunday evening next week", "en",
     (12, 18), (21, 21)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_week_behind_a_range_of_timed_weekdays(text, lang, start, end, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (
        june(*start), june(*end))
    assert got.remainder == ""


@pytest.mark.parametrize("text,lang,start,end,left", [
    ("from friday evening to sunday evening next week with anna", "en",
     (19, 18), (21, 21), "with anna"),
    ("the hotel is booked from thursday evening to saturday morning next week"
     " for two", "en", (18, 18), (20, 12), "the hotel is booked for two"),
    ("from friday evening to sunday evening last week we were in rome", "en",
     (5, 18), (7, 21), "we were in rome"),
    ("von Freitag Abend bis Sonntag Abend nächste Woche mit dem Zug", "de",
     (19, 18), (22, 0), "mit dem Zug"),
    ("van vrijdag avond tot zondag avond volgende week met de trein", "nl",
     (19, 18), (22, 0), "met de trein"),
    ("från fredag kväll till söndag kväll nästa vecka med tåg", "sv",
     (19, 18), (22, 0), "med tåg"),
    ("de sexta à noite a domingo à noite na próxima semana com a Ana", "pt",
     (19, 19), (22, 0), "com a Ana"),
    ("from friday evening to sunday evening next week, back on monday", "en",
     (19, 18), (21, 21), "back on monday"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_words_behind_the_week_of_a_range(text, lang, start, end, left, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert (got.span.start_datetime, got.span.end_datetime) == (
        june(*start), june(*end))
    assert got.remainder == left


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
