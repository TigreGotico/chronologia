"""Russian, Ukrainian and Belarusian weekly rules with no "every" word.

"по вторникам", "щовівторка" and "па аўторках" repeat each week; "по будням"
names the five working days.  "по вторник" (until Tuesday) and "по три таблетки"
(three tablets each) share the preposition and name no rule.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan

# a Tuesday
ANCHOR = datetime(2017, 6, 27, 13, 4)
DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
WORK = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
WEEKEND = "FREQ=WEEKLY;BYDAY=SA,SU"

WEEK = {
    "ru": ("по понедельникам", "по вторникам", "по средам", "по четвергам",
           "по пятницам", "по субботам", "по воскресеньям"),
    "uk": ("по понеділках", "по вівторках", "по середах", "по четвергах",
           "по п'ятницях", "по суботах", "по неділях"),
    "be": ("па панядзелках", "па аўторках", "па серадах", "па чацвяргах",
           "па пятніцах", "па суботах", "па нядзелях"),
}
ONE_WORD = {
    "uk": ("щопонеділка", "щовівторка", "щосереди", "щочетверга",
           "щоп'ятниці", "щосуботи", "щонеділі"),
    "be": ("штопанядзелак", "штоаўторак", "штосераду", "шточацвер",
           "штопятніцу", "штосуботу", "штонядзелю"),
}
NINE = {"ru": "в 9 утра", "uk": "о 9 ранку", "be": "а 9 раніцы"}


def rule(text, lang):
    found = extract_recurrence(text, lang, ANCHOR)
    return found and (found[0].to_string(), found[1])


@pytest.mark.parametrize("lang, phrase, day", [
    (lang, phrase, day)
    for table in (WEEK, ONE_WORD) for lang, phrases in table.items()
    for phrase, day in zip(phrases, DAYS)])
def test_each_day_with_a_clock_on_either_side(lang, phrase, day):
    weekly = f"FREQ=WEEKLY;BYDAY={day}"
    assert rule(phrase, lang) == (weekly, "")
    assert rule(f"{phrase} {NINE[lang]}", lang) == (weekly + ";BYHOUR=9", "")
    assert rule(f"{NINE[lang]} {phrase}", lang) == (weekly + ";BYHOUR=9", "")


@pytest.mark.parametrize("lang, text, expected", [
    ("ru", "по будням в 7 утра", WORK + ";BYHOUR=7"),
    ("ru", "в будни в 7 утра", WORK + ";BYHOUR=7"),
    ("ru", "по будним дням в 7:30", WORK + ";BYHOUR=7;BYMINUTE=30"),
    ("ru", "в будние дни в 7 утра", WORK + ";BYHOUR=7"),
    ("ru", "по рабочим дням в 18:00", WORK + ";BYHOUR=18"),
    ("ru", "в рабочие дни в 18:00", WORK + ";BYHOUR=18"),
    ("ru", "каждый будний день в 8 утра", WORK + ";BYHOUR=8"),
    ("ru", "каждый рабочий день в 8 утра", WORK + ";BYHOUR=8"),
    ("ru", "по выходным в 10 утра", WEEKEND + ";BYHOUR=10"),
    ("ru", "по выходным дням в 10 утра", WEEKEND + ";BYHOUR=10"),
    ("ru", "каждые выходные в 10 утра", WEEKEND + ";BYHOUR=10"),
    ("uk", "по буднях о 7 ранку", WORK + ";BYHOUR=7"),
    ("uk", "у будні о 7 ранку", WORK + ";BYHOUR=7"),
    ("uk", "в будні о 7 ранку", WORK + ";BYHOUR=7"),
    ("uk", "щобудня о 7 ранку", WORK + ";BYHOUR=7"),
    ("uk", "кожного будня о 7 ранку", WORK + ";BYHOUR=7"),
    ("uk", "у робочі дні о 9 ранку", WORK + ";BYHOUR=9"),
    ("uk", "кожного робочого дня о 9 ранку", WORK + ";BYHOUR=9"),
    ("uk", "кожен будній день о 9 ранку", WORK + ";BYHOUR=9"),
    ("uk", "щовихідних о 10 ранку", WEEKEND + ";BYHOUR=10"),
    ("uk", "по вихідних о 10 ранку", WEEKEND + ";BYHOUR=10"),
    ("uk", "кожні вихідні о 10 ранку", WEEKEND + ";BYHOUR=10"),
    ("uk", "кожних вихідних о 10 ранку", WEEKEND + ";BYHOUR=10"),
    ("be", "па буднях а 7 раніцы", WORK + ";BYHOUR=7"),
    ("be", "у будні а 7 раніцы", WORK + ";BYHOUR=7"),
    ("be", "па рабочых днях а 7 раніцы", WORK + ";BYHOUR=7"),
    ("be", "кожны будны дзень а 7 раніцы", WORK + ";BYHOUR=7"),
    ("be", "па выхадных а 10 раніцы", WEEKEND + ";BYHOUR=10"),
    ("be", "кожныя выхадныя а 10 раніцы", WEEKEND + ";BYHOUR=10"),
])
def test_working_days_and_weekends(lang, text, expected):
    assert rule(text, lang) == (expected, "")


@pytest.mark.parametrize("lang, text, expected", [
    ("ru", "ежедневно в 9 утра", "FREQ=DAILY;BYHOUR=9"),
    ("ru", "еженедельно", "FREQ=WEEKLY"),
    ("ru", "ежемесячно", "FREQ=MONTHLY"),
    ("ru", "ежегодно", "FREQ=YEARLY"),
    ("uk", "щодня о сьомій ранку", "FREQ=DAILY;BYHOUR=7"),
    ("uk", "щотижня", "FREQ=WEEKLY"),
    ("uk", "щомісяця", "FREQ=MONTHLY"),
    ("uk", "щороку", "FREQ=YEARLY"),
    ("be", "штодня а 7 раніцы", "FREQ=DAILY;BYHOUR=7"),
    ("be", "штодзень", "FREQ=DAILY"),
    ("be", "штодзённа", "FREQ=DAILY"),
    ("be", "штотыдзень", "FREQ=WEEKLY"),
    ("be", "штотыднёва", "FREQ=WEEKLY"),
    ("be", "штомесяц", "FREQ=MONTHLY"),
    ("be", "штомесячна", "FREQ=MONTHLY"),
    ("be", "штогод", "FREQ=YEARLY"),
    ("be", "штогадова", "FREQ=YEARLY"),
])
def test_frequency_adverbs(lang, text, expected):
    assert rule(text, lang) == (expected, "")


@pytest.mark.parametrize("lang, text, expected, rest", [
    ("ru", "напоминай мне по вторникам вынести мусор",
     "FREQ=WEEKLY;BYDAY=TU", "напоминай мне вынести мусор"),
    ("ru", "по понедельникам, средам и пятницам в 18:30 тренировка",
     "FREQ=WEEKLY;BYDAY=MO,WE,FR;BYHOUR=18;BYMINUTE=30", "тренировка"),
    ("ru", "поставь будильник на 6 утра по будням",
     WORK + ";BYHOUR=6", "поставь"),
    ("ru", "еженедельно по пятницам в 17:00 отчёт",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=17", "отчёт"),
    ("ru", "каждые две недели по средам в 9 утра",
     "FREQ=WEEKLY;INTERVAL=2;BYDAY=WE;BYHOUR=9", ""),
    ("ru", "ежедневно по будням в 9 утра", WORK + ";BYHOUR=9", "ежедневно"),
    ("ru", "по три таблетки по вторникам",
     "FREQ=WEEKLY;BYDAY=TU", "по три таблетки"),
    ("uk", "нагадуй мені щовівторка винести сміття",
     "FREQ=WEEKLY;BYDAY=TU", "нагадуй мені винести сміття"),
    ("uk", "тренування щопонеділка, щосереди та щоп'ятниці о 18:30",
     "FREQ=WEEKLY;BYDAY=MO,WE,FR;BYHOUR=18;BYMINUTE=30", "тренування"),
    ("uk", "лекції передаються щовівторка і щочетверга",
     "FREQ=WEEKLY;BYDAY=TU,TH", "лекції передаються"),
    ("uk", "щотижня по п'ятницях о 17:00",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=17", ""),
    ("be", "па панядзелках і чацвяргах а 18:30 трэніроўка",
     "FREQ=WEEKLY;BYDAY=MO,TH;BYHOUR=18;BYMINUTE=30", "трэніроўка"),
    ("be", "нагадвай мне штосераду купіць хлеб",
     "FREQ=WEEKLY;BYDAY=WE", "нагадвай мне купіць хлеб"),
])
def test_a_rule_in_a_sentence(lang, text, expected, rest):
    assert rule(text, lang) == (expected, rest)


@pytest.mark.parametrize("lang, text", [
    ("ru", "по вторник"),
    ("ru", "отпуск по воскресенье"),
    ("ru", "с понедельника по пятницу"),
    ("ru", "с понедельника по пятницу в 9 утра"),
    ("ru", "по 5 рублей"),
    ("ru", "по три таблетки в 9 утра"),
    ("ru", "позвони по дороге домой"),
    ("ru", "во вторник в 9 утра"),
    ("ru", "в среду вечером"),
    ("ru", "что делать в выходные"),
    ("ru", "трудовые будни"),
    ("ru", "рабочий день"),
    ("uk", "по вівторок"),
    ("uk", "з понеділка по п'ятницю"),
    ("uk", "у вівторок о 9 ранку"),
    ("uk", "у вихідні"),
    ("uk", "що у вівторок"),
    ("be", "па пятніцу"),
    ("be", "з панядзелка па пятніцу"),
    ("be", "у аўторак а 9 раніцы"),
    ("be", "у выхадныя"),
])
def test_near_texts_name_no_rule(lang, text):
    assert rule(text, lang) is None


@pytest.mark.parametrize("lang, text, first, last", [
    ("ru", "с понедельника по пятницу", (2017, 7, 3), (2017, 7, 8)),
    ("uk", "з понеділка по п'ятницю", (2017, 7, 3), (2017, 7, 8)),
    ("ru", "в выходные", (2017, 7, 1), (2017, 7, 3)),
    ("uk", "у вихідні", (2017, 7, 1), (2017, 7, 3)),
])
def test_a_range_and_one_weekend_stay_spans(lang, text, first, last):
    span, rest = extract_timespan(text, lang, ANCHOR)
    assert (span.start_datetime, span.end_datetime, rest) == (
        datetime(*first), datetime(*last), "")


@pytest.mark.parametrize("text, expected", [
    ("fortæl om mandagen i byen", None),
    ("om mandagen", ("FREQ=WEEKLY;BYDAY=MO", "")),
    ("om mandagen kl. 9", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "")),
])
def test_danish_needs_a_clock_or_the_whole_text(text, expected):
    assert rule(text, "da") == expected


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2193")
@pytest.mark.parametrize("text, rest", [
    ("каждый месяц по 5 рублей", "по 5 рублей"),
    ("каждый месяц по 3 таблетки", "по 3 таблетки"),
])
def test_an_amount_each_month_is_no_day_of_the_month(text, rest):
    assert rule(text, "ru") == ("FREQ=MONTHLY", rest)


@pytest.mark.parametrize("text, expected", [
    # the count of an interval is no hour, and the spoken clock stays
    ("раз в две недели по вторникам в 9 утра", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=9", "раз в две недели")),
    ("раз в три недели по пятницам", ("FREQ=WEEKLY;BYDAY=FR", "раз в три недели")),
    ("каждый понедельник раз в две недели в 9 утра", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "раз в две недели")),
    ("каждые две недели по вторникам в 9 утра", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;BYHOUR=9", "")),
    ("каждые два часа по будням", (WORK, "каждые два часа")),
    ("по будням каждые два часа", (WORK, "каждые два часа")),
    ("по вторникам во второй половине дня", ("FREQ=WEEKLY;BYDAY=TU", "во второй половине дня")),
    ("каждый вторник в первой половине дня", ("FREQ=WEEKLY;BYDAY=TU", "в первой половине дня")),
    # an hour with its own word stays the clock
    ("каждый вторник в два часа", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
    ("каждый вторник в два часа дня", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=14", "")),
    ("по вторникам в 8 часов вечера", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=20", "")),
    ("по вторникам в половине восьмого", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=7;BYMINUTE=30", "")),
    ("по вторникам в два", ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=2", "")),
])
def test_an_amount_is_no_hour(text, expected):
    assert rule(text, "ru") == expected


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2205")
@pytest.mark.parametrize("text, expected", [
    ("по субботам я работаю три часа", ("FREQ=WEEKLY;BYDAY=SA", "я работаю три часа")),
    ("каждый вторник на два часа", ("FREQ=WEEKLY;BYDAY=TU", "на два часа")),
    ("раз в два часа по будням", (WORK, "раз в два часа")),
])
def test_a_length_in_hours_is_no_hour(text, expected):
    assert rule(text, "ru") == expected


@pytest.mark.parametrize("text, lang", [
    ("каждые первые выходные месяца", "ru"),
    ("по выходным данным", "ru"), ("проверь мощность по выходным параметрам", "ru"),
    ("по вихідних даних", "uk"), ("па выхадных даных", "be"), ("па выхадных дадзеных", "be"),
])
def test_no_rule_for_one_weekend_a_month_or_for_output_data(text, lang):
    assert rule(text, lang) is None


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2208")
@pytest.mark.parametrize("text, lang, day, rest", [
    ("every monday at 9 second floor meeting", "en", "MO", "second floor meeting"),
    ("ogni lunedì alle 9 secondo piano", "it", "MO", "secondo piano"),
    ("todos los lunes a las 9 segundo piso", "es", "MO", "segundo piso"),
    ("cada dilluns a les 9 segon pis", "ca", "MO", "segon pis"),
    ("каждый вторник в 9 день рождения", "ru", "TU", "день рождения"),
])
def test_a_unit_word_after_the_hour_opens_the_next_phrase(text, lang, day, rest):
    assert rule(text, lang) == (f"FREQ=WEEKLY;BYDAY={day};BYHOUR=9", rest)
