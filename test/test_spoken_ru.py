"""The spoken form of a Russian date, clock time and year.

The gold rows are in test/data/spoken_ru_text2spoken.tsv. The other expected
values are worked out by hand. Sources are in chronologia/locale/ru/spoken.json.
"""
import csv
import json
import os

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_ru_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", ROWS)
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    write = {"date": spoken_date, "year": spoken_year}.get(kind, spoken_time)
    if kind == "time":
        args = (fields.pop("hour"), fields.pop("minute"))
    elif kind == "year":
        args = (fields.pop("year"),)
    else:
        args = ()
    assert write(tag, *args, **fields) == expected


def test_gold_row_count():
    assert len(ROWS) == 61


@pytest.mark.parametrize("tag", ["ru", "ru-RU", "ru-RU-x-moscow"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("ru-UA")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5), "первое мая"),
    (dict(day=1, month=5, case="genitive"), "первого мая"),
    (dict(day=25, month=12, case="genitive"), "двадцать пятого декабря"),
    (dict(day=25, month=12, case="dative"), "двадцать пятому декабря"),
    (dict(day=3, month=10, case="locative"), "третьем октября"),
    (dict(day=1, month=5, year=2026, case="genitive"),
     "первого мая две тысячи двадцать шестого года"),
    (dict(day=12, month=3, year=2024, weekday=1),
     "вторник двенадцатое марта две тысячи двадцать четвёртого года"),
    (dict(day=7), "седьмое"),
    (dict(month=5), "май"),
    (dict(month=5, year=2026), "май две тысячи двадцать шестого года"),
    (dict(weekday=6), "воскресенье"),
    (dict(year=2026), "две тысячи двадцать шестого года"),
])
def test_date(fields, expected):
    assert spoken_date("ru", **fields) == expected


@pytest.mark.parametrize("year,case,expected", [
    (2026, None, "две тысячи двадцать шестой год"),
    (2026, "genitive", "две тысячи двадцать шестого года"),
    (2026, "locative", "две тысячи двадцать шестом году"),
    (2026, "dative", "две тысячи двадцать шестому году"),
    (2026, "instrumental", "две тысячи двадцать шестым годом"),
    (1914, "genitive", "тысяча девятьсот четырнадцатого года"),
    (2000, "locative", "двухтысячном году"),
    (1900, "locative", "тысяча девятисотом году"),
    (7, "locative", "седьмом году"),
])
def test_year(year, case, expected):
    assert spoken_year("ru", year, case=case) == expected


@pytest.mark.parametrize("hour,minute,case,expected", [
    (14, 30, None, "четырнадцать тридцать"),
    (21, 45, None, "двадцать один сорок пять"),
    (9, 7, None, "девять ноль семь"),
    (23, 59, "genitive", "двадцати трёх пятидесяти девяти"),
    (8, 0, None, "восемь ноль-ноль"),
    (8, 0, "genitive", "восьми ноль-ноль"),
    (22, 2, None, "двадцать два ноль две"),
    (22, 21, None, "двадцать два двадцать одна"),
])
def test_digits(hour, minute, case, expected):
    assert spoken_time("ru", hour, minute, case=case) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (8, 0, "восемь утра"),
    (15, 0, "три дня"),
    (21, 0, "девять вечера"),
    (3, 0, "три ночи"),
    (8, 15, "четверть девятого утра"),
    (8, 30, "половина девятого утра"),
    (20, 30, "половина девятого вечера"),
    (12, 30, "половина первого дня"),
    (11, 30, "половина двенадцатого утра"),
    (8, 45, "без четверти девять утра"),
    (8, 5, "пять минут девятого утра"),
    (14, 10, "десять минут третьего дня"),
    (10, 20, "двадцать минут одиннадцатого утра"),
    (5, 25, "двадцать пять минут шестого утра"),
    (8, 1, "одна минута девятого утра"),
    (8, 3, "три минуты девятого утра"),
    (8, 21, "двадцать одна минута девятого утра"),
    (8, 24, "двадцать четыре минуты девятого утра"),
    (8, 26, "двадцать шесть минут девятого утра"),
    (8, 35, "без двадцати пяти минут девять утра"),
    (8, 40, "без двадцати минут девять утра"),
    (8, 50, "без десяти минут девять утра"),
    (8, 55, "без пяти минут девять утра"),
    (8, 59, "без одной минуты девять утра"),
    (8, 39, "без двадцати одной минуты девять утра"),
    (8, 58, "без двух минут девять утра"),
    (8, 36, "без двадцати четырёх минут девять утра"),
    (1, 55, "без пяти минут два ночи"),
    # OpenSubtitles 2018: 'в час ночи', 'в час дня'
    (1, 0, "час ночи"),
    (13, 0, "час дня"),
    (0, 45, "без четверти час ночи"),
    (12, 55, "без пяти минут час дня"),
])
def test_phrase(hour, minute, expected):
    assert spoken_time("ru", hour, minute, clock="12h", style="phrase",
                       period=True) == expected


def test_phrase_without_period():
    assert spoken_time("ru", 8, 30, clock="12h", style="phrase") \
        == "половина девятого"
    assert spoken_time("ru", 8, 55, clock="12h", style="phrase") \
        == "без пяти минут девять"


@pytest.mark.parametrize("hour,minute,expected", [
    # ruslanguage.ru: 'Сейчас без четверти час'
    (12, 45, "без четверти час"),
    (0, 45, "без четверти час"),
    # masterrussian.com: 'say the word час for 1 hour'
    (12, 55, "без пяти минут час"),
    (12, 40, "без двадцати минут час"),
    (0, 31, "без двадцати девяти минут час"),
    (12, 59, "без одной минуты час"),
    (12, 39, "без двадцати одной минуты час"),
    (12, 30, "половина первого"),
])
def test_next_hour_one(hour, minute, expected):
    assert spoken_time("ru", hour, minute, clock="12h", style="phrase") \
        == expected


@pytest.mark.parametrize("hour,expected", [
    # OpenSubtitles 2018: 'иногда в четыре', 'В час, в два ночи',
    # 'Я проснулся в двенадцать'
    (4, "четыре"), (16, "четыре"), (1, "час"), (13, "час"), (2, "два"),
    (9, "девять"), (0, "двенадцать"), (12, "двенадцать"),
])
def test_whole_hour_without_period(hour, expected):
    assert spoken_time("ru", hour, 0, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("hour,minute", [(0, 0), (12, 0)])
def test_midnight_and_noon(hour, minute):
    word = spoken_time("ru", hour, minute, clock="12h", period=True)
    assert word == ("полночь" if hour == 0 else "полдень")


def test_case_refused():
    for call in (lambda: spoken_date("ru", day=1, month=5, case="vocative"),
                 lambda: spoken_year("ru", 2026, case="vocative"),
                 lambda: spoken_time("ru", 9, 5, case="vocative"),
                 lambda: spoken_time("ru", 9, 5, clock="12h",
                                     style="phrase", case="genitive"),
                 lambda: spoken_time("ru", 9, 5, style="units")):
        with pytest.raises(UnsupportedForm):
            call()


def test_date_that_does_not_exist():
    with pytest.raises(ValueError):
        spoken_date("ru", day=31, month=4)
