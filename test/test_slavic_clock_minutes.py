"""Minutes in words behind the hour: ru "в шесть тридцать", uk "о шостій
тридцять", bg "в шест и петнадесет", sr "u sedam i deset".

Anchors are Wednesday 4 March 2026 at 09:00, 14:00 and 22:00.  The sentences
with a number are on tatoeba.org/sentences/show/<number>.  The bg and sr forms
are on omniglot.com/language/time/bulgarian.htm and .../serbian.htm.
Issues #2388 and #1193.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("anchor", [
    datetime(2026, 3, 4, hour) for hour in (9, 14, 22)], ids="{:%H}".format)


def _start(got):
    return got.span.start.datetime()


def _next(anchor, hour, minute):
    """The next clock of that face: 6:30 is 06:30 or 18:30, and 18:30 is 18:30."""
    faces = {hour} if hour > 12 else {hour % 12, hour % 12 + 12}
    return min(day + timedelta(hours=face, minutes=minute)
               for day in (datetime(2026, 3, 4), datetime(2026, 3, 5)) for face in faces
               if day + timedelta(hours=face, minutes=minute) > anchor)


@HOURS
@pytest.mark.parametrize("lang,text,hour,minute,rest", [
    # 2883709, 7076253, 13437612, 3554467, 7453325, 8703288, 3875217
    ("ru", "Увидимся в шесть тридцать.", 6, 30, "Увидимся"),
    ("ru", "Том встал в шесть тридцать.", 6, 30, "Том встал"),
    ("ru", "Я встаю в семь тридцать.", 7, 30, "Я встаю"),
    ("ru", "Что происходит в два тридцать?", 2, 30, "Что происходит"),
    ("ru", "Встречаемся на вокзале в два тридцать.", 2, 30, "Встречаемся на вокзале"),
    ("ru", "Мы пообедали раньше обычного и вышли в двенадцать тридцать.", 12, 30,
     "Мы пообедали раньше обычного и вышли"),
    ("ru", "Мне нужно быть на работе к семи тридцати.", 7, 30, "Мне нужно быть на работе"),
    # 6581387, 5886388, 1815683
    ("uk", "Я повернуся о шостій тридцять.", 6, 30, "Я повернуся"),
    ("uk", "Я завжди встаю о сьомій тридцять.", 7, 30, "Я завжди встаю"),
    ("uk", "Подзвоніть мені о шостій тридцять, будь ласка.", 6, 30,
     "Подзвоніть мені будь ласка"),
    # 3370877
    ("sr", "On ustaje u sedam i deset.", 7, 10, "On ustaje"),
    ("sr", "u sedam i petnaest", 7, 15, ""),
    ("sr", "у седам и петнаест", 7, 15, ""),
    ("bg", "в шест и петнайсет", 6, 15, ""),
    ("bg", "в осемнадесет и тридесет", 18, 30, ""),
    ("ru", "в 6 30", 6, 30, ""),
    ("ru", "поставь будильник на шесть тридцать", 6, 30, "поставь"),
    ("uk", "постав будильник на шосту тридцять", 6, 30, "постав"),
    ("ru", "разбуди меня в шесть тридцать на вокзале", 6, 30, "разбуди меня на вокзале"),
])
def test_a_clock_with_no_day(lang, text, hour, minute, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (_next(anchor, hour, minute), rest)
    assert got.span.end.datetime() - _start(got) == timedelta(minutes=1)


# 10155060, 13735635, 3538100 and 6056724 have the part of the day
@HOURS
@pytest.mark.parametrize("lang,text,day,hour,minute,rest", [
    ("ru", "где вы были во вторник в восемь тридцать утра?", 10, 8, 30, "где вы были"),
    ("ru", "завтра в шесть тридцать", 5, 6, 30, ""),
    ("ru", "завтра в шесть тридцать вечера", 5, 18, 30, ""),
    ("ru", "завтра в шесть ноль пять", 5, 6, 5, ""),
    ("ru", "завтра в девять сорок пять вечера", 5, 21, 45, ""),
    ("ru", "завтра в двенадцать двадцать две дня", 5, 12, 22, ""),
    ("ru", "в три тридцать дня седьмого марта", 7, 15, 30, ""),
    ("ru", "встреча в шесть тридцать в понедельник", 9, 6, 30, "встреча"),
    ("ru", "завтра в шесть тридцать разбуди меня", 5, 6, 30, "разбуди меня"),
    ("ru", "завтра в шесть тридцать встреча с врачом", 5, 6, 30, "встреча с врачом"),
    ("ru", "тренировка завтра к шести тридцати", 5, 6, 30, "тренировка"),
    ("uk", "завтра о восьмій тридцять вечора", 5, 20, 30, ""),
    ("uk", "завтра о шостій нуль п'ять", 5, 6, 5, ""),
    ("uk", "у п'ятницю о двадцятій тридцять", 6, 20, 30, ""),
    ("bg", "утре в осем и тридесет вечерта", 5, 20, 30, ""),
    ("bg", "утре в шест и нула пет", 5, 6, 5, ""),
    ("sr", "sutra u osam i trideset uveče", 5, 20, 30, ""),
    ("sr", "sutra u sedam i petnaest", 5, 7, 15, ""),
])
def test_a_clock_on_its_day(lang, text, day, hour, minute, rest, anchor):
    start = datetime(2026, 3, day, hour, minute)
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (start, rest)
    assert [_start(m) for m in extract_timespans(text, lang, anchor)] == [start]
    assert _start(extract_candidates(text, lang, anchor)[0]) == start
    event = extract_event(text, lang, anchor)
    assert (_start(event), event.summary) == (start, rest)


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("ru", "Каждый день в семь тридцать"), ("uk", "щодня о сьомій тридцять"),
    ("bg", "всеки ден в седем и тридесет"), ("sr", "svaki dan u sedam i trideset")])
def test_a_repeated_clock(lang, text, anchor):
    rule = extract_recurrence(text, lang, anchor)
    assert rule.recurrence.to_string() == "FREQ=DAILY;BYHOUR=7;BYMINUTE=30"


RU_HOURS = ("два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать "
            "тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать "
            "девятнадцать двадцать").split() + ["двадцать один", "двадцать два", "двадцать три"]
UK_HOURS = ("другій третій четвертій п'ятій шостій сьомій восьмій дев'ятій десятій "
            "одинадцятій дванадцятій тринадцятій чотирнадцятій п'ятнадцятій шістнадцятій "
            "сімнадцятій вісімнадцятій дев'ятнадцятій двадцятій").split() + [
                "двадцять першій", "двадцять другій", "двадцять третій"]
MINUTES = {
    "ru": {5: "ноль пять", 10: "десять", 15: "пятнадцать", 20: "двадцать",
           25: "двадцать пять", 30: "тридцать", 45: "сорок пять", 50: "пятьдесят"},
    "uk": {5: "нуль п'ять", 10: "десять", 15: "п'ятнадцять", 20: "двадцять",
           25: "двадцять п'ять", 30: "тридцять", 45: "сорок п'ять", 50: "п'ятдесят"}}


@pytest.mark.parametrize("minute", MINUTES["ru"])
@pytest.mark.parametrize("lang,lead,hours", [
    ("ru", "в", RU_HOURS), ("uk", "о", UK_HOURS)], ids=["ru", "uk"])
def test_every_hour_with_its_minutes(lang, lead, hours, minute):
    anchor = datetime(2026, 3, 4, 9)
    for hour, said in enumerate(hours, 2):
        text = f"{lead} {said} {MINUTES[lang][minute]}"
        got = extract_timespan(text, lang, anchor)
        assert (_start(got), got.remainder) == (_next(anchor, hour, minute), ""), text


@HOURS
@pytest.mark.parametrize("lang,text,hour,rest", [
    ("ru", "завтра в шесть тридцать человек придут на ужин", 6, "тридцать человек придут на ужин"),
    ("ru", "завтра в шесть двадцать минут йоги", 6, "двадцать минут йоги"),
    ("ru", "завтра в восемь две таблетки", 8, "две таблетки"),
    ("ru", "завтра в восемь десять капель", 8, "десять капель"),
    ("ru", "завтра в 7 20%", 7, "20"),
    ("ru", "завтра в шесть двадцать или тридцать человек", 6, "двадцать или тридцать человек"),
    ("ru", "завтра в шесть двадцать и более человек", 6, "двадцать и более человек"),
    ("ru", "завтра в шесть, двадцать человек", 6, "двадцать человек"),
    ("ru", "завтра в пять восемь", 5, "восемь"),
    ("uk", "завтра о шостій тридцять людей прийде", 6, "тридцять людей прийде"),
    ("uk", "завтра о восьмій десять крапель", 8, "десять крапель"),
    ("uk", "завтра о п'ятій вісім", 5, "вісім"),
    ("bg", "утре в шест и тридесет души идват", 6, "и тридесет души идват"),
    ("bg", "утре в два и три", 2, "и три"),
    ("sr", "sutra u šest i trideset ljudi dolazi", 6, "i trideset ljudi dolazi"),
    ("sr", "sutra u sedam i petnaest ljudi", 7, "i petnaest ljudi"),
    ("sr", "sutra u dva i tri", 2, "i tri"),
    ("ru", "завтра в шесть двадцать с лишним человек", 6, "двадцать с лишним человек"),
    ("ru", "завтра в семь двадцать с небольшим человек", 7, "двадцать с небольшим человек"),
    ("uk", "завтра о шостій двадцять з гаком людей", 6, "двадцять з гаком людей"),
    ("uk", "завтра о шостій двадцять із лишком людей", 6, "двадцять із лишком людей"),
    ("uk", "завтра о шостій двадцять з лишнім людей", 6, "двадцять з лишнім людей"),
    ("bg", "утре в шест и двадесет и няколко души", 6, "и двадесет и няколко души"),
    ("bg", "утре в шест и двадесет и кусур души", 6, "и двадесет и кусур души"),
    ("sr", "sutra u šest i dvadeset i nešto ljudi", 6, "i dvadeset i nešto ljudi"),
    ("sr", "sutra u šest i dvadeset i kusur ljudi", 6, "i dvadeset i kusur ljudi"),
    ("sr", "сутра у шест и двадесет и кусур људи", 6, "и двадесет и кусур људи"),
    # an hour, and no multiple of five: two hours
    ("bg", "утре в девет и единадесет", 9, "и единадесет"),
    ("bg", "утре в осем и двадесет и две", 8, "и двадесет и две"),
    ("sr", "sutra u devet i jedanaest", 9, "i jedanaest"),
    ("sr", "sutra u devet i dvadeset dva", 9, "i dvadeset dva"),
    # digits on both sides of "and" are two hours: "в 9 и 11 през нощта"
    ("bg", "утре в 6 и 30", 6, "и 30"), ("sr", "sutra u 6 i 30", 6, "i 30"),
])
def test_a_count_behind_the_hour_is_no_minute(lang, text, hour, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (datetime(2026, 3, 5, hour), rest)


@HOURS
@pytest.mark.parametrize("lang,text,hour,rest", [
    ("ru", "встреча в 7 20го", 7, "встреча 20го"),
    ("uk", "о 7 30-й автобус", 7, "30-й автобус"),
    ("uk", "о 7 30й автобус", 7, "30й автобус"),
])
def test_digits_with_an_ending_are_no_minute(lang, text, hour, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (_next(anchor, hour, 0), rest)


@HOURS
@pytest.mark.parametrize("text,rest", [
    ("приём в 7 20-го", "приём"),
    ("встреча в семь 20-го в офисе", "встреча в офисе"),
])
def test_the_number_with_an_ending_is_the_day_of_the_clock(text, rest, anchor):
    got = extract_timespan(text, "ru", anchor)
    assert (_start(got), got.remainder) == (datetime(2026, 3, 20, 7), rest)


@pytest.mark.parametrize("lang,text,clocks", [
    ("bg", "в десет и единадесет сутринта", [(10, 0), (11, 0)]),
    ("bg", "в девет и десет сутринта", [(9, 10)]),
    ("bg", "в осем и петнадесет сутринта", [(8, 15)]),
    ("bg", "в осем и двадесет и шест сутринта", [(8, 26)]),
    ("sr", "u deset i jedanaest ujutru", [(10, 0), (11, 0)]),
    ("sr", "u devet i deset ujutru", [(9, 10)]),
    ("sr", "u osam i dvadeset šest ujutru", [(8, 26)]),
])
def test_a_second_hour_behind_and(lang, text, clocks):
    got = extract_timespans(text, lang, datetime(2026, 3, 4, 0, 30))
    assert [_start(m) for m in got] == [datetime(2026, 3, 4, h, m) for h, m in clocks]


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("ru", "шесть тридцать за билет"), ("ru", "купил хлеб за шесть тридцать"),
    ("ru", "счёт три двадцать"), ("ru", "код пять двадцать"), ("ru", "в семь пятьдесят рублей"), ("ru", "за пять восемь"),
    ("ru", "автобус шесть двадцать"), ("ru", "автобус 6 10 вечера"),
    ("ru", "через два три дня"), ("ru", "таймер на пять двадцать"),
    ("ru", "в двадцать пять лет"), ("ru", "к шести двадцати людям"),
    ("ru", "поставь будильник на шесть двадцать минут"),
    ("uk", "автобус 6 10 вечора"), ("uk", "квиток коштує шість тридцять"),
    ("bg", "билетът струва шест и тридесет"), ("bg", "между шест и двадесет"),
    ("sr", "karta košta šest i trideset"), ("sr", "između šest i dvadeset"),
    ("bg", "в шест и двадесет на сто отстъпка")])
def test_no_clock(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None


@HOURS
@pytest.mark.parametrize("lang,text,day,hour", [
    ("ru", "в шесть двадцатого марта", 20, 6), ("uk", "о восьмій двадцятого березня", 20, 8),
    ("ru", "в восемь пятнадцатого марта", 15, 8)])
def test_a_day_behind_the_hour_stays_a_day(lang, text, day, hour, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (datetime(2026, 3, day, hour), "")


@pytest.mark.parametrize("lang,text", [
    ("ru", "в шесть тридцать и в семь пятнадцать"), ("ru", "в шесть тридцать или в семь пятнадцать"),
    ("uk", "о шостій тридцять і о сьомій п'ятнадцять"),
    ("bg", "в шест и тридесет и в седем и петнадесет"),
    ("sr", "u šest i trideset i u sedam i petnaest")])
def test_two_clocks(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 3, 4, 9))
    assert [_start(m) for m in got] == [datetime(2026, 3, 4, 18, 30), datetime(2026, 3, 4, 19, 15)]


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("ru", "завтра с шести тридцати утра до семи тридцати вечера"),
    ("bg", "утре от шест и тридесет сутринта до седем и тридесет вечерта"),
    ("sr", "sutra od šest i trideset ujutru do sedam i trideset uveče")])
def test_a_range_with_its_parts_of_the_day(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.span.end.datetime(), got.remainder) == (
        datetime(2026, 3, 5, 6, 30), datetime(2026, 3, 5, 19, 31), "")


@HOURS
def test_two_approximate_numbers_are_no_minutes(anchor):
    # "at two or three in the afternoon"
    for lang, text in [("ru", "завтра в два три дня"), ("ru", "завтра в пять шесть утра"),
                       ("bg", "утре в два и три следобед"), ("sr", "sutra u pet i šest uveče"),
                       ("sr", "sutra u šest i dvadesetog")]:
        assert _start(extract_timespan(text, lang, anchor)).minute == 0, text


@pytest.mark.xfail(strict=True, raises=(AttributeError, AssertionError),
                   reason="https://github.com/TigreGotico/chronologia/issues/2388")
@pytest.mark.parametrize("text", [
    # 11485075
    "Я обедаю в час тридцать.",
    "работаю до шести тридцати", "завтра в час тридцать дня"])
def test_the_hour_one_and_a_bound(text):
    assert _start(extract_timespan(text, "ru", datetime(2026, 3, 4, 9))).minute == 30


@HOURS
@pytest.mark.parametrize("lang,text,hour,rest", [
    ("ru", "завтра в семь тридцать два дня подряд", 7, "тридцать два дня подряд"),
    ("ru", "завтра в пять двадцать четыре вечера подряд", 5, "двадцать четыре вечера подряд"),
    ("ru", "завтра в четыре двадцать два дня отпуска", 4, "двадцать два дня отпуска"),
    ("ru", "завтра в пять тридцать три дня в неделю", 5, "тридцать три дня в неделю"),
    ("ru", "завтра в пять тридцать три дня на этой неделе", 5,
     "тридцать три дня на этой неделе"),
    ("ru", "завтра в два двадцать два дня на вокзале", 2, "двадцать два дня на вокзале"),
    ("uk", "завтра о п'ятій тридцять три дня на тиждень", 5, "тридцять три дня на тиждень"),
])
def test_days_and_nights_in_a_row_are_a_count(lang, text, hour, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (datetime(2026, 3, 5, hour), rest)


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("ru", "завтра в семь тридцать три ночи подряд"),
    ("ru", "завтра в семь тридцать два утра подряд"),
    ("uk", "завтра о сьомій тридцять дві ночі поспіль"),
])
def test_nights_in_a_row_leave_the_hour(lang, text, anchor):
    assert [_start(m) for m in extract_timespans(text, lang, anchor)] == [datetime(2026, 3, 5, 7)]


def test_an_event_keeps_its_days_in_a_row():
    text = "поставь будильник в семь тридцать два дня подряд"
    span = extract_event(text, "ru", datetime(2026, 3, 4, 9)).span
    assert span.start.datetime() == datetime(2026, 3, 4, 19)
    assert span.end.datetime() == datetime(2026, 4, 5, 19)


@HOURS
def test_an_alarm_on_three_days_a_week_keeps_its_hour(anchor):
    got = extract_timespan("поставь будильник в пять тридцать три дня в неделю", "ru", anchor)
    assert _start(got).minute == 0
    got = extract_timespan("тренировка в пять тридцать три дня до конца недели", "ru", anchor)
    assert _start(got).minute == 0


@HOURS
@pytest.mark.parametrize("lang,text,hour,minute", [
    ("ru", "завтра в семь двадцать два утра", 7, 22),
    ("ru", "завтра в пять тридцать три дня.", 17, 33),
    ("uk", "завтра о дев'ятій двадцять два вечора", 21, 22),
    ("uk", "завтра о сьомій двадцять два ранку", 7, 22),
    ("ru", "завтра в два двадцать два дня", 14, 22),
    ("ru", "завтра в девять двадцать три вечера", 21, 23),
    ("ru", "завтра в три двадцать четыре ночи", 3, 24),
    ("ru", "завтра в двенадцать тридцать два дня", 12, 32),
    ("uk", "завтра о третій двадцять два дня", 15, 22),
    ("uk", "завтра о другій двадцять дві ночі", 2, 22),
])
def test_a_part_of_the_day_with_its_hour_is_a_clock(lang, text, hour, minute, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (_start(got), got.remainder) == (datetime(2026, 3, 5, hour, minute), "")


_COUNTS = pytest.mark.xfail(strict=True, raises=AssertionError,
                            reason="https://github.com/TigreGotico/chronologia/issues/2647")


@_COUNTS
@pytest.mark.parametrize("lang,text", [
    ("bg", "сложи две аларми в девет и десет сутринта"),
    ("sr", "postavi dva alarma u devet i deset ujutru"),
    ("sr", "podseti me dvaput u devet i deset ujutru"),
    ("bg", "сложи аларми в девет и десет сутринта"),
    ("sr", "postavi alarme u devet i deset ujutru"),
])
def test_two_alarms_are_two_hours(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 3, 4, 0, 30))
    assert [_start(m) for m in got] == [datetime(2026, 3, 4, 9), datetime(2026, 3, 4, 10)]


@_COUNTS
@pytest.mark.parametrize("lang,text", [
    ("ru", "завтра в шесть двадцать из тридцати учеников"),
    ("uk", "завтра о шостій двадцять із тридцяти учнів"),
    ("bg", "утре в шест и двадесет от тридесет ученици"),
    ("sr", "sutra u šest i dvadeset od trideset učenika"),
])
def test_a_part_of_a_group_is_no_minute(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 3, 4, 9))
    assert _start(got) == datetime(2026, 3, 5, 6)


@_COUNTS
@pytest.mark.parametrize("text", [
    "tajmer na pet i dvadeset", "podeli na pet i dvadeset",
    "temperatura na dvadeset i dvadeset pet"])
def test_a_setting_is_no_clock(text):
    assert extract_timespan(text, "sr", datetime(2026, 3, 4, 9)) is None
