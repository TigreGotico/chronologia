# -*- coding: utf-8 -*-
"""ru/uk "from" words that also say "with" (#2218).

"с" (ru) and "з" (uk) lead a range only when its start reads from the next word.
In front of a person they mean "with" and leave the clock range alone.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)  # a Tuesday


def _span(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None, text
    return found


@pytest.mark.parametrize("lang,text,expected", [
    ("ru", "созвон с Петей завтра в 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
    ("ru", "созвон со Светой завтра в 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
    ("ru", "встреча со Светой в пятницу в 10 до 12",
     (AstroDate(2017, 6, 30, 10, 0), AstroDate(2017, 6, 30, 12, 1))),
    ("uk", "дзвінок із Олегом завтра о 10 до 11",
     (AstroDate(2017, 6, 28, 10, 0), AstroDate(2017, 6, 28, 11, 1))),
])
def test_with_a_person_opens_no_range(lang, text, expected):
    found = _span(text, lang)
    assert (found.span.start, found.span.end) == expected


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/2218")
def test_long_from_form_is_consumed_before_a_date():
    found = _span("отпуск со среды по пятницу", "ru")
    assert found.span.start == AstroDate(2017, 6, 28)
    assert found.span.end == AstroDate(2017, 7, 1)  # end of Friday 30 June
    assert found.remainder == "отпуск"


@pytest.mark.parametrize("lang,text,expected", [
    ("ru", "каждый день с четверга", AstroDate(2017, 6, 29)),
    ("uk", "кожного дня з середи", AstroDate(2017, 6, 28)),
])
def test_every_day_from_a_weekday_starts_on_that_weekday(lang, text, expected):
    found = _span(text, lang)
    assert found.span.start == expected


@pytest.mark.parametrize("lang,text", [
    ("ru", "каждый день со среды в 9 утра"),
    ("uk", "кожного дня із середи о 9 ранку"),
])
def test_every_day_with_long_from_and_clock_keeps_clock(lang, text):
    found = _span(text, lang)
    assert found.span.start == AstroDate(2017, 6, 28, 9, 0)
    assert found.span.end == AstroDate(2017, 6, 28, 9, 1)


def test_with_person_and_later_from_range_uses_the_time_preposition():
    found = _span("отпуск со Светой с 5 по 10 июля", "ru")
    assert found.span.start == AstroDate(2017, 7, 5)
    assert found.span.end == AstroDate(2017, 7, 11)


@pytest.mark.parametrize("lang,text,start,end,left", [
    ("ru", "созвон с Петей завтра в 10 до 11", (28, 10), (28, 11, 1),
     "созвон с Петей"),
    ("ru", "встреча с Олей в пятницу в 10 до 12", (30, 10), (30, 12, 1),
     "встреча с Олей"),
    ("ru", "встреча с пятью друзьями завтра в 10 до 11", (28, 10), (28, 11, 1),
     "встреча с пятью друзьями"),
    ("ru", "с Петей завтра в 10 до 11", (28, 10), (28, 11, 1), "с Петей"),
    ("uk", "дзвінок з Петром завтра о 10 до 11", (28, 10), (28, 11, 1),
     "дзвінок з Петром"),
    ("uk", "зустріч з першим класом у п'ятницю о 10 до 12", (30, 10),
     (30, 12, 1), "зустріч з першим класом"),
    # the period word belongs to the start
    ("ru", "отпуск с начала июня до конца июля", (1, 0), None, "отпуск"),
    ("ru", "отпуск с весны до осени", None, None, "отпуск"),
])
def test_the_companion_stays_with_its_word(lang, text, start, end, left):
    found = _span(text, lang)
    if start is not None:
        assert found.span.start == AstroDate(2017, 6, *start)
    if end is not None:
        assert found.span.end == AstroDate(2017, 6, *end)
    assert found.remainder == left


@pytest.mark.parametrize("lang,text,start", [
    ("ru", "с начала года", (2017, 1, 1)),
    ("ru", "с начала месяца", (2017, 6, 1)),
    ("ru", "с начала недели", (2017, 6, 26)),
    ("ru", "с начала июня", (2017, 6, 1)),
    # the last third of 31 days: 1 May + 20 days 16 hours
    ("ru", "с конца мая", (2017, 5, 21, 16)),
    ("ru", "с весны", (2017, 3, 1)),
    ("ru", "с осени", (2016, 9, 1)),
    ("ru", "с выходных", (2017, 6, 24)),
    ("ru", "с последнего понедельника мая", (2017, 5, 29)),
    ("uk", "з початку року", (2017, 1, 1)),
    ("uk", "з початку місяця", (2017, 6, 1)),
    ("uk", "з весни", (2017, 3, 1)),
    ("uk", "з вихідних", (2017, 6, 24)),
])
def test_since_a_period_ends_at_the_anchor(lang, text, start):
    found = _span(text, lang)
    assert found.span.start == AstroDate(*start)
    assert found.span.end == AstroDate(2017, 6, 27, 13, 4)
    assert found.remainder == ""


@pytest.mark.parametrize("lang,text,start,left", [
    ("ru", "каждые 2 дня с четверга", (6, 29), "каждые 2 дня с"),
    ("ru", "каждые два дня с четверга", (6, 29), "каждые два дня с"),
    ("ru", "каждые 2 дня со среды", (6, 28), "каждые 2 дня со"),
    ("uk", "кожен день з четверга", (6, 29), "кожен день з"),
    ("bg", "всеки ден от понеделник", (7, 3), "всеки ден от"),
    ("ca", "cada dia des de dilluns", (7, 3), "cada dia des de"),
    ("cs", "každý den od pondělí", (7, 3), "každý den od"),
    ("da", "hver dag fra mandag", (7, 3), "hver dag fra"),
    ("de", "jeden Tag ab Montag", (7, 3), "jeden Tag ab"),
    ("de", "alle 2 Tage ab Montag", (7, 3), "alle 2 Tage ab"),
    ("fr", "chaque jour à partir de lundi", (7, 3), "chaque jour à partir de"),
    ("it", "ogni giorno da lunedì", (7, 3), "ogni giorno da"),
    ("nl", "elke dag vanaf maandag", (7, 3), "elke dag vanaf"),
    ("pl", "co 2 dni od poniedziałku", (7, 3), "co 2 dni od"),
    ("pt", "todo dia desde segunda", (7, 3), "todo dia desde"),
    pytest.param("en", "every day from monday", (7, 3), "every day from",
                 marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason="https://github.com/TigreGotico/chronologia/issues/2218")),
])
def test_a_recurrence_of_days_starts_on_its_weekday(lang, text, start, left):
    found = _span(text, lang)
    assert found.span.start == AstroDate(2017, *start)
    assert found.remainder == left


@pytest.mark.parametrize("lang,text,start", [
    ("en", "2 days from monday", (7, 5)),
    ("ru", "2 дня с четверга", (7, 1)),
    ("pl", "2 dni od poniedziałku", (7, 5)),
])
def test_a_count_of_days_from_a_weekday_still_adds(lang, text, start):
    assert _span(text, lang).span.start == AstroDate(2017, *start)


@pytest.mark.parametrize("text,start,end", [
    ("vacances des de juny", (2017, 6, 1), (2017, 7, 1)),
    ("treballo des de dilluns", (2017, 7, 3), (2017, 7, 4)),
    # "des" is December with a day or a year
    ("el 5 des 2017", (2017, 12, 5), (2017, 12, 6)),
    ("al des de 2017", (2017, 12, 1), (2018, 1, 1)),
    ("la factura de gener del gas", (2018, 1, 1), (2018, 2, 1)),
    ("vacances de juliol del meu fill", (2017, 7, 1), (2017, 8, 1)),
    ("reunió de juny de la junta", (2017, 6, 1), (2017, 7, 1)),
    ("des de gener de 2018", (2018, 1, 1), (2018, 2, 1)),
    ("des del 3 fins al 5 de març", (2018, 3, 3), (2018, 3, 6)),
])
def test_catalan_since_is_no_december(text, start, end):
    span = _span(text, "ca").span
    assert (span.start, span.end) == (AstroDate(*start), AstroDate(*end))
