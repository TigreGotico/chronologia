"""The spoken form of an Arabic date, clock time and year.

The gold rows are in test/data/spoken_ar_text2spoken.tsv. The other expected
values are worked out by hand from the Arabic Without Walls charts and the
CLDR names. Sources are in chronologia/locale/ar/spoken.json.
"""
import csv
import json
import os
import re

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

_GOLD = os.path.join(os.path.dirname(__file__), "data",
                     "spoken_ar_text2spoken.tsv")
with open(_GOLD, encoding="utf8") as fh:
    ROWS = [(r["id"], r["kind"], r["tag"], json.loads(r["fields"]),
             r["expected"])
            for r in csv.DictReader(
                (line for line in fh if not line.startswith("#")),
                delimiter="\t")]

_TASHKEEL = re.compile("[ً-ْ]")


def bare(text):
    """The text without the tashkeel, as the text2spoken rows write it."""
    return _TASHKEEL.sub("", text)


# numtag spells the hundreds of a year as two words ("تسع مئة"), and the
# rows write one word ("تسعمئة"); row 066 has the minute as an ordinal.
_NUMTAG_HUNDREDS = {"ar-054", "ar-055", "ar-056", "ar-057", "ar-058",
                    "ar-059", "ar-060"}
_ORDINAL_MINUTE = {"ar-066"}


@pytest.mark.parametrize("row_id,kind,tag,fields,expected", [
    pytest.param(*row, marks=pytest.mark.xfail(
        strict=True, reason="numtag#619: numtag spells the hundreds as two words")
        if row[0] in _NUMTAG_HUNDREDS else
        pytest.mark.xfail(
            strict=True, reason="the row has the minute as an ordinal")
        if row[0] in _ORDINAL_MINUTE else ())
    for row in ROWS])
def test_text2spoken_rows(row_id, kind, tag, fields, expected):
    if kind == "time":
        got = spoken_time(tag, fields.pop("hour"), fields.pop("minute"),
                          **fields)
    else:
        got = spoken_date(tag, **fields)
    assert bare(got) == expected


def test_gold_row_count():
    assert len(ROWS) == 46


@pytest.mark.parametrize("tag", [
    "ar", "ar-001", "ar-SA", "ar-EG", "ar-MA", "ar-DZ", "ar-IQ", "ar-LB",
    "ar-EG-x-cairo"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["ar-AA", "ar-US", "arz", "ar-XX"])
def test_no_data_for_tag(tag):
    assert not writes(tag)


@pytest.mark.parametrize("tag,month,expected", [
    ("ar", 1, "يناير"), ("ar-EG", 5, "مايو"), ("ar-SA", 8, "أغسطس"),
    ("ar-IQ", 1, "كانون الثاني"), ("ar-SY", 7, "تموز"),
    ("ar-LB", 11, "تشرين الثاني"), ("ar-JO", 12, "كانون الأول"),
    ("ar-PS", 5, "أيار"), ("ar-DZ", 1, "جانفي"), ("ar-DZ", 7, "جويلية"),
    ("ar-TN", 8, "أوت"), ("ar-TN", 6, "جوان"), ("ar-MA", 7, "يوليوز"),
    ("ar-MA", 8, "غشت"), ("ar-MA", 12, "دجنبر"), ("ar-MR", 8, "أغشت"),
    ("ar-MR", 9, "شتمبر")])
def test_months_by_tag(tag, month, expected):
    assert spoken_date(tag, month=month) == expected


@pytest.mark.parametrize("weekday,expected", [
    (0, "الاثنين"), (1, "الثلاثاء"), (2, "الأربعاء"), (3, "الخميس"),
    (4, "الجمعة"), (5, "السبت"), (6, "الأحد")])
def test_weekdays(weekday, expected):
    assert spoken_date("ar", weekday=weekday) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "الأول من مايو ألفين وستة وعشرين"),
    (dict(day=2, month=3), "الثاني من مارس"),
    (dict(day=11, month=3), "الحادي عشر من مارس"),
    (dict(day=21, month=6), "الحادي والعشرون من يونيو"),
    (dict(day=31, month=12), "الحادي والثلاثون من ديسمبر"),
    (dict(day=21, month=6, case="genitive"), "الحادي والعشرين من يونيو"),
    (dict(day=12, month=3, year=2024, weekday=1),
     "الثلاثاء الثاني عشر من مارس ألفين وأربعة وعشرين"),
    (dict(day=7), "السابع"),
    (dict(month=3, year=2000), "مارس ألفين"),
    (dict(month=8, year=1914), "أغسطس ألف وتسع مئة وأربعة عشر"),
])
def test_dates(fields, expected):
    assert spoken_date("ar", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "ألفان وستة وعشرون"), (2000, "ألفان"), (1, "واحد"),
    (66, "ستة وستون"), (800, "ثماني مئة"),
    (1914, "ألف وتسع مئة وأربعة عشر")])
def test_years(year, expected):
    assert spoken_year("ar", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((6, 0), "الساعة السادسة"),
    ((6, 5), "الساعة السادسة وخمس دقائق"),
    ((6, 10), "الساعة السادسة وعشر دقائق"),
    ((6, 15), "الساعة السادسة والربع"),
    ((6, 20), "الساعة السادسة والثلث"),
    ((6, 25), "الساعة السادسة وخمس وعشرين دقيقة"),
    ((6, 30), "الساعة السادسة والنصف"),
    ((6, 35), "الساعة السابعة إلا خمس وعشرين دقيقة"),
    ((6, 40), "الساعة السابعة إلا ثلثًا"),
    ((6, 45), "الساعة السابعة إلا ربعًا"),
    ((6, 50), "الساعة السابعة إلا عشر دقائق"),
    ((6, 55), "الساعة السابعة إلا خمس دقائق"),
    ((1, 0), "الساعة الواحدة"),
    ((1, 1), "الساعة الواحدة ودقيقة"),
    ((1, 2), "الساعة الواحدة ودقيقتان"),
    ((10, 57), "الساعة الحادية عشرة إلا ثلاث دقائق"),
    ((11, 56), "الساعة الثانية عشرة إلا أربع دقائق"),
    ((12, 0), "الساعة الثانية عشرة"),
    ((12, 30), "الساعة الثانية عشرة والنصف"),
    ((0, 45), "الساعة الواحدة إلا ربعًا"),
    ((9, 33), "الساعة التاسعة وثلاث وثلاثين دقيقة"),
    ((9, 12), "الساعة التاسعة واثنتي عشرة دقيقة"),
    ((9, 58), "الساعة التاسعة وثمان وخمسين دقيقة"),
    ((1, 36), "الساعة الواحدة وست وثلاثين دقيقة"),
])
def test_phrase(clock, expected):
    assert spoken_time("ar", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((9, 30), "الساعة التاسعة والنصف صباحًا"),
    ((19, 15), "الساعة السابعة والربع مساءً"),
    ((14, 30), "الساعة الثانية والنصف بعد الظهر"),
    ((12, 0), "الساعة الثانية عشرة ظهرًا"),
    ((12, 40), "الساعة الواحدة إلا ثلثًا ظهرًا"),
    ((13, 0), "الساعة الواحدة بعد الظهر"),
    ((17, 59), "الساعة الخامسة وتسع وخمسين دقيقة بعد الظهر"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("ar", *clock, clock="12h", style="phrase",
                       period=True) == expected


def test_midnight_alone_is_a_name():
    assert spoken_time("ar", 0, 0, clock="12h", period=True) \
        == "منتصف الليل"
    assert spoken_time("ar", 0, 30, clock="12h", style="phrase",
                       period=True) == "الساعة الثانية عشرة والنصف ليلاً"


@pytest.mark.parametrize("hour,expected", [
    (1, "ليلاً"), (2, "ليلاً"), (3, "فجرًا"), (5, "فجرًا"), (6, "صباحًا"),
    (11, "صباحًا"), (12, "ظهرًا"), (13, "بعد الظهر"), (17, "بعد الظهر"),
    (18, "مساءً"), (23, "مساءً")])
def test_day_period_words_and_bounds(hour, expected):
    assert spoken_time("ar", hour, 10, clock="12h", style="phrase",
                       period=True).endswith(" " + expected)


@pytest.mark.parametrize("clock,options,expected", [
    ((15, 30), {}, "الساعة الخامسة عشرة وثلاثين دقيقة"),
    ((15, 0), {}, "الساعة الخامسة عشرة"),
    ((23, 5), {}, "الساعة الثالثة والعشرون وخمس دقائق"),
    ((13, 1), {}, "الساعة الثالثة عشرة ودقيقة"),
    ((1, 2), {}, "الساعة الواحدة ودقيقتان"),
    ((0, 0), {}, "الساعة صفر"),
    ((14, 30), dict(clock="12h"), "الساعة الثانية وثلاثين دقيقة"),
    ((14, 30), dict(clock="12h", period=True),
     "الساعة الثانية وثلاثين دقيقة بعد الظهر"),
])
def test_digits(clock, options, expected):
    assert spoken_time("ar", *clock, **options) == expected


def test_regions_read_the_same_times():
    for tag in ("ar-SA", "ar-EG", "ar-MA", "ar-IQ"):
        assert spoken_time(tag, 8, 45, clock="12h", style="phrase") \
            == "الساعة التاسعة إلا ربعًا"
        assert spoken_year(tag, 2026) == "ألفان وستة وعشرون"


@pytest.mark.parametrize("call", [
    lambda: spoken_time("ar", 14, 30, style="units"),
    lambda: spoken_time("ar", 14, 30, 5),
    lambda: spoken_time("ar", 14, 30, style="phrase"),
    lambda: spoken_time("ar", 14, 30, case="genitive"),
    lambda: spoken_year("ar", 2024, ordinal=True),
    lambda: spoken_year("ar", 2024, case="genitive"),
    lambda: spoken_date("ar", day=1, month=5, case="dative"),
    lambda: spoken_date("ar", day=1, month=5, declension="strong"),
    lambda: spoken_date("ar-AA", day=1, month=5),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("ar", **fields)
