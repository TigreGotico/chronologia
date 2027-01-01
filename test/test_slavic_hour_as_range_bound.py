# -*- coding: utf-8 -*-
"""The half hour in words behind a day and as the bound of a range in pl and ru.

"Half past two" is a phrase: pl "wpół do trzeciej", whose "do" also means "to",
and ru "половина третьего", whose noun changes behind a preposition: "до половины
третьего".  In pl, sk and cs a feminine ordinal in an oblique case is the hour:
"od pierwszej do trzeciej" (from one to three).

Anchor: Tuesday 27 June 2017, 14:04.  Each expected value is worked out by hand:
a range holds its last minute, so "do trzeciej" ends at 03:01.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_duration, extract_event,
                         extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHOR = datetime(2017, 6, 27, 14, 4)
NOW = (27, 14, 4)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def june(*parts):
    return datetime(2017, 6, *parts)


def read(text, lang, anchor=ANCHOR):
    found = extract_timespan(text, lang, anchor)
    return found and (found.span.start_datetime, found.span.end_datetime, found.remainder)


@pytest.mark.parametrize("text,start,end,rest", [
    ("dziś o wpół do trzeciej po południu", (27, 14, 30), (27, 14, 31), ""),
    ("Umówmy się dzisiaj o wpół do czwartej po południu",
     (27, 15, 30), (27, 15, 31), "Umówmy się"),
    ("w piątek o wpół do trzeciej po południu", (30, 14, 30), (30, 14, 31), ""),
    ("jutro o wpół do trzeciej", (28, 2, 30), (28, 2, 31), ""),
    ("jutro wpół do trzeciej", (28, 2, 30), (28, 2, 31), ""),
    ("wpół do dziewiątej rano", (28, 8, 30), (28, 8, 31), ""),
    ("o wpół do 9", (27, 20, 30), (27, 20, 31), ""),
    ("do wpół do szóstej", NOW, (28, 5, 31), ""),
    ("od wpół do dziesiątej do 11", (28, 9, 30), (28, 11, 1), ""),
    ("jutro od wpół do dziesiątej do 11", (28, 9, 30), (28, 11, 1), ""),
    ("od wpół do trzeciej do 5 po południu", (27, 14, 30), (27, 17, 1), ""),
    ("od wpół do dziewiątej do wpół do jedenastej", (28, 8, 30), (28, 10, 31), ""),
])
def test_pl_half_hour(text, start, end, rest):
    assert read(text, "pl") == (june(*start), june(*end), rest)


@pytest.mark.parametrize("lang,text,start,end", [
    # the end takes the evening or the afternoon of the start
    ("pl", "jutro od wpół do ósmej wieczorem do wpół do dziewiątej",
     (28, 19, 30), (28, 20, 31)),
    ("ru", "завтра с половины восьмого вечера до половины девятого",
     (28, 19, 30), (28, 20, 31)),
    ("ru", "завтра с двух дня до половины четвёртого", (28, 14), (28, 15, 31)),
    # with words between the day and the clock
    ("pl", "za dwa dni około wpół do dziesiątej rano", (29, 9, 30), (29, 9, 31)),
    ("pl", "w piątek spotkanie o wpół do trzeciej po południu",
     (30, 14, 30), (30, 14, 31)),
    # the clock takes the next half of the day, as "o trzeciej" does
    ("pl", "o wpół do dziewiątej", (27, 20, 30), (27, 20, 31)),
    ("pl", "jutro o wpół do trzeciej", (28, 2, 30), (28, 2, 31)),
    # the day behind the range
    ("pl", "od wpół do dziewiątej do 11 wczoraj", (26, 8, 30), (26, 11, 1)),
    ("ru", "с половины девятого до десяти вечера через два дня",
     (29, 20, 30), (29, 22, 1)),
    ("ru", "5 июля с половины девятого до одиннадцати",
     (35, 8, 30), (35, 11, 1)),
    ("pl", "5 lipca od wpół do dziewiątej do 11", (35, 8, 30), (35, 11, 1)),
    ("pl", "jutro od wpół do pierwszej do 3", (28, 12, 30), (28, 15, 1)),
    # nothing says which half of today is meant
    ("pl", "dziś od wpół do ósmej", (27, 0), (28, 0)),
    ("ru", "сегодня с половины восьмого", (27, 0), (28, 0)),
    # an end in the past, and a week, keep the reading with no hours
    ("ru", "до половины девятого вчера", (26, 0), (27, 0)),
    ("ru", "на следующей неделе с семи до половины девятого", (33, 0), (40, 0)),
    ("ru", "с половины десятого до одиннадцати утра на следующей неделе",
     (33, 0), (40, 0)),
])
def test_a_half_hour_reads_as_a_clock(lang, text, start, end):
    begin, last = (june(1) + timedelta(days=d - 1, hours=h, minutes=sum(m))
                   for d, h, *m in (start, end))
    assert read(text, lang)[:2] == (begin, last)


@pytest.mark.parametrize("text", ["dziś o wpół do domu", "na wpół do domu jutro"])
def test_pl_half_with_no_hour_is_no_clock(text):
    start, end, _ = read(text, "pl")
    assert (start.hour, start.minute, (end - start).days) == (0, 0, 1)


def test_pl_half_hour_behind_a_direction():
    # "kwadrans po ósmej" is past the hour
    assert read("kwadrans po ósmej", "pl")[0] == june(27, 20, 15)
    assert read("za kwadrans dziewiąta", "pl")[0] == june(27, 20, 45)


@pytest.mark.parametrize("lang,text,start,end", [
    ("pl", "od 1 do 3 po południu", (27, 13), (27, 15, 1)),
    ("pl", "od dziewiątej rano do piątej po południu", (28, 9), (28, 17, 1)),
    ("sk", "od jednej do tretej popoludní", (27, 13), (27, 15, 1)),
])
def test_hours_of_a_range(lang, text, start, end):
    assert read(text, lang) == (june(*start), june(*end), "")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2212")
@pytest.mark.parametrize("lang,text,start,end", [
    ("pl", "od pierwszej do trzeciej po południu", (27, 13), (27, 15, 1)),
    ("pl", "od dwunastej do trzeciej po południu", (27, 12), (27, 15, 1)),
    ("pl", "od 3 po południu do piątej", (27, 15), (27, 17, 1)),
    ("pl", "od pierwszej do trzeciej", (28, 1), (28, 3, 1)),
    ("pl", "jutro od ósmej do dziesiątej", (28, 8), (28, 10, 1)),
    ("pl", "od trzeciej w nocy do piątej", (28, 3), (28, 5, 1)),
    ("sk", "od jednej do tretej", (28, 1), (28, 3, 1)),
    ("sk", "od deviatej do jedenástej", (28, 9), (28, 11, 1)),
    ("sk", "zajtra od deviatej do jedenástej", (28, 9), (28, 11, 1)),
    ("sk", "od pol desiatej do jedenástej", (28, 9, 30), (28, 11, 1)),
    ("sk", "od druhej v noci do piatej", (28, 2), (28, 5, 1)),
    ("sk", "od ôsmej ráno do piatej", (28, 8), (28, 17, 1)),
    ("cs", "od druhé do páté", (28, 2), (28, 5, 1)),
    ("cs", "od třetí do páté", (28, 3), (28, 5, 1)),
    ("cs", "zítra od druhé do čtvrté", (28, 2), (28, 4, 1)),
    ("cs", "od druhé do čtvrté odpoledne", (27, 14), (27, 16, 1)),
    ("cs", "od osmé do páté", (28, 8), (28, 17, 1)),
    ("pl", "od wpół do dziesiątej do jedenastej", (28, 9, 30), (28, 11, 1)),
])
def test_ordinal_hours(lang, text, start, end):
    assert read(text, lang) == (june(*start), june(*end), "")


@pytest.mark.parametrize("lang,text,end", [
    ("pl", "Dzisiaj po południu warsztaty potrwają od piątej do ósmej", 18),
    ("sk", "zajtra popoludní stretnutie od štvrtej do piatej", 42),
    ("cs", "zítra odpoledne schůzka od druhé do čtvrté", 42),
])
def test_ordinal_hours_away_from_their_part_of_the_day(lang, text, end):
    """The afternoon stays: 02:00 to 04:00 is no reading of "in the afternoon"."""
    start, last, _ = read(text, lang)
    assert (start.hour, last) == (12, june(27) + timedelta(hours=end))


@pytest.mark.parametrize("text,start,end,rest", [
    ("до половины шестого", NOW, (28, 5, 31), ""),
    ("до половины шестого вечера", NOW, (27, 17, 31), ""),
    ("завтра до половины шестого", (28, 0), (28, 5, 31), ""),
    ("с половины десятого", (27, 9, 30), NOW, ""),
    ("с половины десятого до одиннадцати", (28, 9, 30), (28, 11, 1), ""),
    ("завтра с половины десятого до одиннадцати", (28, 9, 30), (28, 11, 1), ""),
    ("с половины десятого утра до 6 вечера", (28, 9, 30), (28, 18, 1), ""),
    ("от половины десятого до половины двенадцатого",
     (28, 9, 30), (28, 11, 31), ""),
    ("с половины восьмого утра до половины четвёртого дня",
     (28, 7, 30), (28, 15, 31), ""),
    ("завтра с половины десятого утра до 6 вечера", (28, 9, 30), (28, 18, 1), ""),
    ("с 9 утра до половины шестого вечера", (28, 9), (28, 17, 31), ""),
    ("около половины шестого", (27, 17, 30), (27, 17, 31), "около"),
    ("в половине шестого", (27, 17, 30), (27, 17, 31), ""),
])
def test_ru_half_hour(text, start, end, rest):
    assert read(text, "ru") == (june(*start), june(*end), rest)


def clocks(day, start, end):
    """From ``start`` to ``end`` on a day of June, the last minute included."""
    begin = june(1) + timedelta(days=day - 1)
    return (begin + timedelta(hours=start[0], minutes=start[1]),
            begin + timedelta(hours=end[0], minutes=end[1] + 1))


# ``event`` is the first day of the rule, and it can be today
@pytest.mark.parametrize("text,day,event,start,end,rule", [
    ("каждый понедельник с половины девятого до одиннадцати", 33, 33,
     (8, 30), (11, 0), "FREQ=WEEKLY;BYDAY=MO;BYHOUR=8;BYMINUTE=30"),
    ("ежедневно с половины девятого до одиннадцати", 28, 27,
     (8, 30), (11, 0), "FREQ=DAILY;BYHOUR=8;BYMINUTE=30"),
    ("каждый день с 9 утра до половины шестого вечера", 28, 27,
     (9, 0), (17, 30), "FREQ=DAILY;BYHOUR=9"),
])
def test_ru_half_hour_in_a_rule(text, day, event, start, end, rule):
    found = extract_recurrence(text, "ru", ANCHOR)
    assert (found.recurrence.to_string(), found.remainder) == (rule, "")
    assert read(text, "ru")[:2] == clocks(day, start, end)
    span = extract_event(text, "ru", ANCHOR).span
    assert (span.start_datetime, span.end_datetime) == clocks(event, start, end)
    assert clocks(day, start, end) in [
        (c.span.start_datetime, c.span.end_datetime)
        for c in extract_candidates(text, "ru", ANCHOR)]


@pytest.mark.parametrize("text,day,start,end", [
    pytest.param("каждый понедельник с половины девятого до одиннадцати",
                 33, (8, 30), (11, 0),
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason=ISSUE + "2506")),
    ("каждый день с 9 утра до половины шестого вечера", 28, (9, 0), (17, 30)),
])
def test_ru_rule_is_one_mention(text, day, start, end):
    assert [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, "ru", ANCHOR)] == [
        clocks(day, start, end)]


@pytest.mark.parametrize("text,rule", [
    # the end of the range is no part of the rule
    ("каждую пятницу с половины восьмого вечера до девяти",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=19;BYMINUTE=30"),
    ("каждый день с девяти до половины шестого", "FREQ=DAILY;BYHOUR=9"),
    ("каждый рабочий день с половины девятого до половины шестого",
     "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=8;BYMINUTE=30"),
    ("с половины девятого до одиннадцати каждый день",
     "FREQ=DAILY;BYHOUR=8;BYMINUTE=30"),
])
def test_ru_rule_has_the_first_hour_of_its_range(text, rule):
    found = extract_recurrence(text, "ru", ANCHOR)
    assert (found.recurrence.to_string(), found.remainder) == (rule, "")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2162")
@pytest.mark.parametrize("text,day", [
    ("созвон по проекту с половины девятого до одиннадцати", 28),
    ("по понедельникам с половины девятого до одиннадцати", 33),
])
def test_ru_half_hour_beside_po(text, day):
    """"По" can name a zone ("по Москве"), and it leaves the words unread."""
    found = read(text, "ru")
    assert found and found[:2] == clocks(day, (8, 30), (11, 0))


def test_ru_after_the_half_hour():
    found = extract_timespans("после половины шестого", "ru", ANCHOR)
    assert [f.span.start_datetime for f in found] == [june(27, 17, 30)]


@pytest.mark.parametrize("lang,text", [
    ("pl", "od pierwszego do trzeciego"),
    ("pl", "od pierwszej do trzeciej klasy"),
    ("pl", "między pierwszą a drugą wojną światową"),
    ("pl", "od pierwszej do ostatniej strony"),
    ("sk", "od prvej do piatej kapitoly"),
    ("cs", "od první do třetí třídy"),
    ("cs", "od druhé světové války"),
    ("ru", "до половины третьего тома"),
    ("ru", "до половины шестого года"),
    ("ru", "до половины шестого десятка"),
    ("ru", "до половины второго тура"),
    ("ru", "с половины двенадцатого века"),
    # the zone is not read, so the clock without it is wrong
    ("ru", "до половины седьмого по Москве"),
])
def test_things_in_order_are_no_hours(lang, text):
    assert read(text, lang) is None


@pytest.mark.parametrize("lang,text,start,end", [
    # the first Sunday of June 2018 is the 3rd, the second of May the 13th
    ("pl", "od drugiej niedzieli maja do pierwszej niedzieli czerwca",
     datetime(2018, 5, 13), datetime(2018, 6, 4)),
    ("sk", "od druhej nedele mája do prvej nedele júna",
     datetime(2018, 5, 13), datetime(2018, 6, 4)),
])
def test_a_counted_weekday_stays_a_day(lang, text, start, end):
    assert read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,end", [
    ("pl", "od pierwszej środy do drugiej soboty", datetime(2017, 7, 2)),
    ("sk", "od prvej soboty do druhej soboty", datetime(2017, 7, 2)),
    ("cs", "od první soboty do druhé soboty", datetime(2017, 7, 2)),
])
def test_a_counted_weekday_with_no_month_is_no_hour(lang, text, end):
    start, last, rest = read(text, lang)
    assert (start.hour, last) == (0, end)
    assert len(rest.split()) == 2


@pytest.mark.parametrize("text,seconds,rest", [
    ("в течение половины дня", 43200, ""),
    ("больше половины дня", 43200, "больше"),
    ("около половины часа", 1800, "около"),
])
def test_ru_half_of_a_unit_is_a_length(text, seconds, rest):
    found = extract_duration(text, "ru")
    assert (found.duration.total_seconds(), found.remainder) == (seconds, rest)


@pytest.mark.parametrize("lang,text", [
    ("pl", "strony od drugiej do piątej"), ("sk", "strany od druhej do piatej"),
    ("cs", "strany od druhé do páté"),
])
def test_pages_are_no_hours(lang, text):
    assert read(text, lang) is None


@pytest.mark.parametrize("lang,text,start,end", [
    ("ru", "сегодня вечером встреча с половины восьмого до девяти", (27, 18), (28, 0)),
    ("ru", "сегодня вечером ужин от половины восьмого до девяти", (27, 18), (28, 0)),
    ("ru", "вчера вечером мы работали с половины восьмого до девяти", (26, 18), (27, 0)),
    ("ru", "завтра днём встреча с половины третьего до четырёх", (28, 12), (28, 18)),
    ("ru", "в пятницу вечером работаем с половины восьмого", (30, 18), (31, 0)),
    ("ru", "завтра вечером буду дома до половины восьмого", (28, 18), (29, 0)),
    ("ru", "сегодня вечером, думаю, буду дома с половины восьмого до девяти",
     (27, 18), (28, 0)),
    ("ru", "завтра утром встреча с половины восьмого до девяти", (28, 4), (28, 12)),
    # in Polish the day stays, and its part is left over
    ("pl", "jutro wieczorem spotkanie od wpół do ósmej do 9", (28, 0), (29, 0)),
    ("pl", "jutro po południu warsztaty od wpół do trzeciej do 5", (28, 0), (29, 0)),
    ("pl", "jutro rano spotkanie od wpół do ósmej do 9", (28, 0), (29, 0)),
    # beside the part of the day
    ("ru", "завтра вечером с половины восьмого до девяти", (28, 19, 30), (28, 21, 1)),
    ("pl", "jutro wieczorem od wpół do ósmej do 9", (28, 19, 30), (28, 21, 1)),
    # a comma right before the bound ends no clause
    ("ru", "сегодня вечером встреча, с половины восьмого до девяти", (27, 18), (28, 0)),
    ("ru", "завтра вечером встреча, с половины восьмого до девяти", (28, 18), (29, 0)),
    ("ru", "сегодня вечером, с половины восьмого до девяти, встреча",
     (27, 19, 30), (27, 21, 1)),
    ("pl", "jutro wieczorem spotkanie, od wpół do ósmej do 9", (28, 0), (29, 0)),
    # the noun of the evening: the start is read, and the end is not
    ("pl", "co wieczór trening od wpół do ósmej do 9", (27, 19, 30), (27, 19, 31)),
    ("pl", "każdy wieczór od wpół do ósmej do 9", (27, 19, 30), (27, 19, 31)),
    ("pl", "dobry wieczór potrzebuję sali jutro od wpół do dziewiątej do 11",
     (28, 0), (29, 0)),
    # another clause
    ("ru", "вечером гости, работаем с половины девятого до одиннадцати",
     (27, 18), (28, 0)),
])
def test_a_half_hour_behind_words_is_no_morning(lang, text, start, end):
    """The evening stays, and 19:30 stays unread."""
    begin, last = (june(1) + timedelta(days=d - 1, hours=h, minutes=sum(m))
                   for d, h, *m in (start, end))
    assert read(text, lang)[:2] == (begin, last)


@pytest.mark.parametrize("lang,text,first,days", [
    ("ru", "завтра встреча вечером с половины восьмого до девяти", june(28), 1),
    ("ru", "завтра встреча вечером с 7:30 до 9", june(28), 1),
    ("ru", "в пятницу концерт вечером с половины восьмого до девяти", june(30), 1),
    ("ru", "завтра приём утром с половины девятого до десяти", june(28), 1),
    ("pl", "w piątek wizyta rano od wpół do dziewiątej do 10", june(30), 1),
    ("pl", "w piątek wizyta rano od 8:30 do 10", june(30), 1),
    ("ru", "через два дня встреча с половины девятого до одиннадцати", june(29), 1),
    ("pl", "za dwa dni spotkanie od wpół do dziewiątej do 11", june(29), 1),
    ("ru", "через неделю встреча с половины девятого до одиннадцати",
     datetime(2017, 7, 4), 1),
    ("pl", "za tydzień spotkanie od wpół do dziewiątej do 11", datetime(2017, 7, 4), 1),
    ("ru", "на следующей неделе встреча с половины девятого до одиннадцати",
     datetime(2017, 7, 3), 7),
    ("pl", "w przyszłym tygodniu spotkanie od wpół do dziewiątej do 11",
     datetime(2017, 7, 3), 7),
    ("ru", "на выходных работаем с половины девятого до одиннадцати",
     datetime(2017, 7, 1), 2),
    ("pl", "w weekend od wpół do dziewiątej do 11", datetime(2017, 7, 1), 2),
    pytest.param("pl", "w weekend od 8:30 do 11", datetime(2017, 7, 1), 2,
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason=ISSUE + "2495")),
])
def test_a_range_behind_words_keeps_its_day(lang, text, first, days):
    """The start is in the day, the week or the weekend that the text names."""
    start = read(text, lang)[0]
    assert first <= start < first + timedelta(days=days)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2352")
@pytest.mark.parametrize("lang,text,end", [
    ("ru", "сегодня вечером встреча с половины восьмого до девяти", (27, 21, 1)),
    ("ru", "сегодня вечером встреча с 7:30 до 9", (27, 21, 1)),
    ("pl", "dziś wieczorem spotkanie od wpół do ósmej do 9", (27, 21, 1)),
])
def test_a_word_between_the_evening_and_its_range(lang, text, end):
    assert read(text, lang)[:2] == (june(27, 19, 30), june(*end))
