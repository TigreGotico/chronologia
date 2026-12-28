"""Clock ranges of ru, uk and be with a spoken part of the day: "с 9 утра до 6
вечера".

"3 дня" is also a count (three days), and "2 ночи" two nights.  Said on
Tuesday 27 June 2017.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_duration, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 14, 22)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def read(text, lang, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 0))
    return got and (got.span.start_datetime, got.span.end_datetime,
                    got.remainder)


# the day is said, or the range is not over at any of the three hours
DATED = [
    ("ru", "завтра с 10 утра до 2 часов дня", (28, 10), (28, 14, 1), ""),
    ("ru", "завтра с 10 утра до 2 дня", (28, 10), (28, 14, 1), ""),
    ("ru", "завтра с 1 до 3 дня", (28, 13), (28, 15, 1), ""),
    ("ru", "с 9 утра до 6 вечера завтра", (28, 9), (28, 18, 1), ""),
    ("ru", "в пятницу с 9 утра до 6 вечера", (30, 9), (30, 18, 1), ""),
    ("ru", "с 9 утра до 6 вечера в пятницу", (30, 9), (30, 18, 1), ""),
    ("ru", "встреча с классом в пятницу с 5 до 7 вечера", (30, 17),
     (30, 19, 1), "встреча с классом"),
    ("ru", "с 7 до 9 вечера в пятницу", (30, 19), (30, 21, 1), ""),
    ("ru", "между 6 и 8 вечера в пятницу", (30, 18), (30, 20, 1), ""),
    ("uk", "з 6 до 8 вечора завтра", (28, 18), (28, 20, 1), ""),
    ("uk", "завтра з дев'ятої до шостої вечора", (28, 9), (28, 18, 1), ""),
    ("uk", "завтра з 9 ранку до 6 вечора", (28, 9), (28, 18, 1), ""),
    ("be", "заўтра з 9 раніцы да 6 вечара", (28, 9), (28, 18, 1), ""),
    # other words between the day and its range
    ("ru", "встреча завтра по проекту с 6 до 8 вечера", (28, 18),
     (28, 20, 1), "встреча по проекту"),
    ("ru", "в пятницу магазин открыт с 9 утра до 9 вечера", (30, 9),
     (30, 21, 1), "магазин открыт"),
    ("uk", "зустріч завтра по телефону з 6 до 8 вечора", (28, 18),
     (28, 20, 1), "зустріч по телефону"),
    ("be", "сустрэча заўтра ў офісе з 6 да 8 вечара", (28, 18),
     (28, 20, 1), "сустрэча ў офісе"),
    # no "с" before the range, and a plain clock at its end
    ("ru", "завтра в 9 утра до 18:00", (28, 9), (28, 18, 1), ""),
    ("ru", "в пятницу в 9 утра до 18:00", (30, 9), (30, 18, 1), ""),
    ("ru", "9 утра до 18 часов завтра", (28, 9), (28, 18, 1), ""),
    ("ru", "завтра 10:30 утра до 18:00", (28, 10, 30), (28, 18, 1), ""),
    ("uk", "завтра о 9 ранку до 18:00", (28, 9), (28, 18, 1), ""),
    ("ru", "завтра 10 утра до 6 вечера", (28, 10), (28, 18, 1), ""),
    ("ru", "в пятницу 10 утра до 6 вечера", (30, 10), (30, 18, 1), ""),
    ("uk", "завтра 10 ранку до 6 вечора", (28, 10), (28, 18, 1), ""),
    ("be", "заўтра 10 раніцы да 6 вечара", (28, 10), (28, 18, 1), ""),
    # the other end is a clock, so "3 дня" is 15:00
    ("ru", "завтра с 11 утра до 3 дня", (28, 11), (28, 15, 1), ""),
    ("ru", "завтра с 11 утра до 1 дня", (28, 11), (28, 13, 1), ""),
    ("ru", "завтра с 13:00 до 3 дня", (28, 13), (28, 15, 1), ""),
    ("uk", "завтра з 11 ранку до 3 дня", (28, 11), (28, 15, 1), ""),
    ("be", "заўтра з 11 раніцы да 3 дня", (28, 11), (28, 15, 1), ""),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end,rest", DATED)
def test_range_with_a_day(lang, text, start, end, rest, hour):
    assert read(text, lang, hour) \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end), rest)


# (lang, text, start, end, rest): the clocks of the range, on any day
UNDATED = [
    ("ru", "с 9 утра до 6 вечера", (9, 0), (18, 1), ""),
    ("ru", "с девяти утра до шести вечера", (9, 0), (18, 1), ""),
    ("ru", "с 9 до 6 вечера", (9, 0), (18, 1), ""),
    ("ru", "между 9 утра и 6 вечера", (9, 0), (18, 1), ""),
    ("ru", "магазин открыт с 9 утра до 9 вечера", (9, 0), (21, 1),
     "магазин открыт"),
    ("ru", "с 10 до 12 дня", (10, 0), (12, 1), ""),
    ("ru", "с 2 до 5 дня", (14, 0), (17, 1), ""),
    ("ru", "с 7 до 9 вечера", (19, 0), (21, 1), ""),
    ("ru", "с 8 до 10 утра", (8, 0), (10, 1), ""),
    ("ru", "с 11 вечера до 2 ночи", (23, 0), (2, 1), ""),
    ("ru", "с 22 до 6 утра", (22, 0), (6, 1), ""),
    ("ru", "с 1 до 3 дня", (13, 0), (15, 1), ""),
    ("ru", "с 10 вечера до 6 утра", (22, 0), (6, 1), ""),
    ("uk", "з 9 ранку до 6 вечора", (9, 0), (18, 1), ""),
    ("uk", "з дев'ятої ранку до шостої вечора", (9, 0), (18, 1), ""),
    ("uk", "з 10 до 12 дня", (10, 0), (12, 1), ""),
    ("uk", "з дев'ятої до шостої вечора", (9, 0), (18, 1), ""),
    ("uk", "з другої до п'ятої дня", (14, 0), (17, 1), ""),
    ("uk", "з десятої вечора до шостої ранку", (22, 0), (6, 1), ""),
    ("uk", "з 10 вечора до 6 ранку", (22, 0), (6, 1), ""),
    ("be", "з 9 раніцы да 6 вечара", (9, 0), (18, 1), ""),
    ("be", "з 9 да 6 вечара", (9, 0), (18, 1), ""),
    ("ru", "встреча в 9 утра до 18:00", (9, 0), (18, 1), "встреча"),
    ("ru", "в 9 утра до 18 часов", (9, 0), (18, 1), ""),
    ("ru", "9 утра до 18 часов", (9, 0), (18, 1), ""),
    ("ru", "10 утра - 18 часов", (10, 0), (18, 1), ""),
    ("ru", "10:30 утра до 18:00", (10, 30), (18, 1), ""),
    ("ru", "с 11 утра до 3 дня", (11, 0), (15, 1), ""),
    ("ru", "с 11 утра до 1 дня", (11, 0), (13, 1), ""),
    ("ru", "13:00 до 3 дня", (13, 0), (15, 1), ""),
    ("ru", "с 3 дня до 6 вечера", (15, 0), (18, 1), ""),
    ("uk", "з 11 ранку до 3 дня", (11, 0), (15, 1), ""),
    ("be", "з 11 раніцы да 3 дня", (11, 0), (15, 1), ""),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end,rest", UNDATED)
def test_range_with_no_day(lang, text, start, end, rest, hour):
    first, last, left = read(text, lang, hour)
    assert ((first.hour, first.minute), (last.hour, last.minute), left) \
        == (start, end, rest)
    assert 0 < (last - first).total_seconds() < 86400


@pytest.mark.parametrize("lang,text,hours", [
    ("ru", "с 9 утра до 6 вечера", [(9, 18)]),
    ("ru", "магазин открыт с 9 утра до 9 вечера", [(9, 21)]),
    ("uk", "з 9 ранку до 6 вечора", [(9, 18)]),
    ("be", "з 9 раніцы да 6 вечара", [(9, 18)]),
    ("ru", "завтра в 9 утра до 18:00", [(9, 18)]),
    ("ru", "завтра 10 утра до 6 вечера", [(10, 18)]),
    ("ru", "в пятницу 10 утра до 6 вечера", [(10, 18)]),
    ("ru", "1 июля 10 утра до 6 вечера", [(10, 18)]),
    ("ru", "завтра по 2 дня", [(0, 0)]),
    ("ru", "4 дня и 3 ночи", []),
])
def test_all_spans(lang, text, hours):
    got = extract_timespans(text, lang, datetime(2017, 6, 27, 9, 0))
    assert [(m.span.start_datetime.hour, m.span.end_datetime.hour)
            for m in got] == hours


COUNTS = [
    ("ru", "3 дня"), ("ru", "у меня 3 дня"), ("ru", "осталось 3 дня"),
    ("ru", "болел 3 дня"), ("ru", "первые 3 дня"), ("ru", "на 3 дня"),
    ("ru", "отпуск на 3 дня"), ("ru", "3 дня до праздника"),
    ("ru", "за 2 дня до отпуска"), ("ru", "2 ночи"),
    ("ru", "две ночи в отеле"), ("ru", "номер на 2 ночи"),
    ("ru", "2 вечера подряд"), ("ru", "доставка до 1 дня"),
    ("ru", "с 10 до 12 человек"), ("ru", "с 5 до 10 рублей"),
    ("ru", "увеличь громкость с 10 до 20"),
    ("ru", "подняли цену с 10 до 20"), ("ru", "от 2 до 4 дней"),
    ("ru", "с 2 до 3 дней"), ("ru", "с 9 до 5"),
    ("ru", "2-3 дня"), ("ru", "на 2-3 дня"), ("ru", "через 2-3 дня"),
    # the third day, and not the third hour
    ("ru", "до третьего дня"), ("uk", "до третього дня"),
    ("uk", "з першого до третього дня"),
    ("be", "з першага да трэцяга дня"), ("be", "да пятага дня"),
    ("be", "з другога да чацвёртага дня"), ("be", "з трэцяга дня"),
    ("be", "канферэнцыя з першага да трэцяга дня"),
    ("uk", "залишилось 3 дні"), ("uk", "з 10 до 12 людей"),
    ("uk", "2 ночі"), ("be", "3 дня"), ("be", "2 ночы"),
    # "по 2 дня" is two days each
    ("ru", "каждую неделю по 2 дня"), ("ru", "принимать по 2 дня"),
    ("ru", "по 3 дня в неделю"), ("ru", "работаем по 3 дня"),
    ("ru", "каждый месяц по 3 дня"), ("ru", "дежурим по 2 ночи"),
    ("uk", "щотижня по 2 ночі"),
    ("ru", "до 3 дня рождения"), ("ru", "от 3 дня рождения"),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", COUNTS)
def test_count_is_no_clock(lang, text, hour):
    assert read(text, lang, hour) is None
    assert extract_timespans(text, lang, datetime(2017, 6, 27, hour, 0)) == []


@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("ru", "со 2 по 5 июля", (7, 2), (7, 6), ""),
    ("ru", "с 9 по 18 июля", (7, 9), (7, 19), ""),
    # five friends, and not five o'clock
    ("ru", "встреча с 5 друзьями завтра до 6 вечера", (6, 28),
     (6, 28, 18, 1), "встреча с 5 друзьями"),
    ("ru", "встреча с вечера завтра в 10 до 11", (6, 28, 10), (6, 28, 11, 1),
     "встреча с вечера"),
    ("ru", "в 3 дня до пятницы", (6, 27, 15), (7, 1), ""),
    ("ru", "1 июля 10 утра до 6 вечера", (7, 1, 10), (7, 1, 18, 1), ""),
    ("ru", "завтра по 2 дня", (6, 28), (6, 29), "по 2 дня"),
    ("ru", "с пятницы до 3 ночи субботы", (6, 30), (7, 1, 3, 1), ""),
    ("ru", "от 3 дня рождения до пятницы", (6, 30), (7, 1),
     "от 3 дня рождения до"),
    # three days, although a clock stands behind them
    ("ru", "завтра 3 дня до 18:00", (6, 28), (6, 28, 18, 1), "3 дня"),
    ("uk", "завтра 3 дня до 18:00", (6, 28), (6, 28, 18, 1), "3 дня"),
    ("be", "заўтра 3 дня да 18:00", (6, 28), (6, 28, 18, 1), "3 дня"),
    ("ru", "завтра 3 дня до 6 вечера", (6, 28), (6, 28, 18, 1), "3 дня"),
    ("ru", "в пятницу 3 дня до 6 вечера", (6, 30), (6, 30, 18, 1), "3 дня"),
    ("ru", "осталось 3 дня до 18 часов пятницы", (6, 30, 18),
     (6, 30, 18, 1), "осталось 3 дня до"),
    ("ru", "билет действует 3 дня до 18:00", (6, 27, 18), (6, 27, 18, 1),
     "билет действует 3 дня до"),
    # the second range has its own day
    ("ru", "завтра с 9 утра до 6 вечера, в пятницу с 10 утра до 3 дня",
     (6, 28, 9), (6, 28, 18, 1), "в пятницу с 10 утра до 3 дня"),
    ("uk", "завтра з 9 ранку до 6 вечора, у п'ятницю з 10 ранку до 3 дня",
     (6, 28, 9), (6, 28, 18, 1), "у п'ятницю з 10 ранку до 3 дня"),
    ("ru", "через 3 дня вечером", (6, 30, 18), (7, 1), ""),
    ("uk", "з 5 до 10 гривень завтра", (6, 28), (6, 29), "5 10 гривень"),
])
def test_other_readings_stay(lang, text, start, end, rest):
    assert read(text, lang, 9) \
        == (datetime(2017, *start), datetime(2017, *end), rest)


@pytest.mark.parametrize("text,seconds,rest", [
    ("в течение половины дня", 43200, ""),
    ("около половины часа", 1800, "около"),
])
def test_half_is_a_duration(text, seconds, rest):
    got = extract_duration(text, "ru")
    assert (got.duration.total_seconds(), got.remainder) == (seconds, rest)


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("ru", "завтра с 9 до 18", (28, 9), (28, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason=ISSUE + "2222")),
    pytest.param("uk", "завтра з 10 до 14", (28, 10), (28, 14, 1),
                 marks=pytest.mark.xfail(strict=True, reason=ISSUE + "2222")),
    pytest.param("ru", "завтра с 9 утра до примерно 6 вечера", (28, 9),
                 (28, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason=ISSUE + "2233")),
    pytest.param("ru", "завтра с половины десятого утра до 6 вечера",
                 (28, 9, 30), (28, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason=ISSUE + "2252")),
])
def test_known_failures(lang, text, start, end):
    got = read(text, lang, 9)
    assert got and got[:2] == (datetime(2017, 6, *start),
                               datetime(2017, 6, *end))


@pytest.mark.xfail(strict=True, reason=ISSUE + "2281")
@pytest.mark.parametrize("lang,text", [
    ("ru", "каждый день с 3 по 10 июля в 9 утра"),
    ("uk", "кожен день з 3 по 10 липня о 9 ранку"),
])
def test_days_with_a_clock_behind_them(lang, text):
    assert read(text, lang, 9)[:2] == (datetime(2017, 7, 3, 9),
                                       datetime(2017, 7, 10, 9, 1))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,month,day", [
    # days counted back from a date, with no "from" word
    ("ru", "3 дня до пятницы", 6, 27),
    ("ru", "2 дня до пятницы", 6, 28),
    ("ru", "три дня до пятницы", 6, 27),
    ("ru", "3 дня до 5 июля", 7, 2),
    ("ru", "4 дня до 1 сентября", 8, 28),
    ("ru", "за 3 дня до пятницы", 6, 27),
    ("ru", "осталось 3 дня до пятницы", 6, 27),
    # the first hour of a dash range is not read, and the day stays whole
    ("ru", "завтра 6-8 вечера", 6, 28),
    ("ru", "завтра 7-9 утра", 6, 28),
    ("uk", "завтра 6-8 вечора", 6, 28),
    ("uk", "у п'ятницю 6-8 вечора", 6, 30),
    ("uk", "завтра 7-9 ранку", 6, 28),
    ("uk", "3 липня 6-8 вечора", 7, 3),
    ("be", "заўтра 6-8 вечара", 6, 28),
])
def test_a_count_or_a_dash_leaves_the_whole_day(lang, text, month, day, hour):
    got = read(text, lang, hour)
    start = datetime(2017, month, day)
    assert got[:2] == (start, start + timedelta(days=1))


@pytest.mark.parametrize("lang,text", [
    ("uk", "2 ночі до п'ятниці"),
    ("be", "2 ночы да пятніцы"),
])
def test_nights_before_a_date_are_no_clock(lang, text):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 9))
    assert got is None or got.span.start_datetime.hour != 2


@pytest.mark.parametrize("lang,text,hours", [
    ("ru", "каждую неделю по 2 дня", None),
    ("ru", "каждую пятницу 3 дня подряд", None),
    ("uk", "щотижня 2 ночі", None),
    ("uk", "щомісяця 2 ночі", None),
    ("ru", "каждый день в 7 вечера", (19,)),
    ("ru", "каждый день в 2 часа дня", (14,)),
])
def test_a_count_gives_no_hour_to_a_rule(lang, text, hours):
    got = extract_recurrence(text, lang, datetime(2017, 6, 27, 9))
    assert (got.recurrence.byhour or None) == hours


@pytest.mark.parametrize("lang,text,hour", [
    ("ru", "осталось 2 дня до 6 вечера", 18),
    ("ru", "на 3 дня до 6 вечера", 18),
    ("ru", "за 3 дня до 9 утра", 9),
    ("ru", "болел 3 дня. до 6 вечера работаю", 18),
    ("ru", "гостиница на 2 ночи до 12 дня", 12),
    ("ru", "осталось 3 дня до 18 часов пятницы", 18),
    ("ru", "билет действует 3 дня до 18:00", 18),
])
def test_a_count_before_until_is_no_mention(lang, text, hour):
    got = extract_timespans(text, lang, datetime(2017, 6, 27, 8))
    assert [m.span.start_datetime.hour for m in got] == [hour]


@pytest.mark.parametrize("lang,text", [
    ("be", "з першай да трэцяй дня"), ("be", "з 1 да 3 дня"),
])
def test_the_ending_of_the_hour(lang, text):
    assert read(text, lang, 9) \
        == (datetime(2017, 6, 27, 13), datetime(2017, 6, 27, 15, 1), "")


@pytest.mark.xfail(strict=True, reason=ISSUE + "2326")
@pytest.mark.parametrize("lang,text", [
    ("ru", "завтра с 9 утра до 6 вечера, в пятницу с 10 утра до 3 дня"),
    ("uk", "завтра з 9 ранку до 6 вечора, у п'ятницю з 10 ранку до 3 дня"),
    ("en", "tomorrow from 9 am to 6 pm, on friday from 10 am to 3 pm"),
])
def test_two_ranges_with_their_days(lang, text):
    got = extract_timespans(text, lang, datetime(2017, 6, 27, 9))
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] == [
        (datetime(2017, 6, 28, 9), datetime(2017, 6, 28, 18, 1)),
        (datetime(2017, 6, 30, 10), datetime(2017, 6, 30, 15, 1))]


def test_the_hour_word_makes_a_clock_with_no_from():
    assert read("3 часа дня до пятницы", "ru", 9) == (
        datetime(2017, 6, 27, 15), datetime(2017, 7, 1), "")
