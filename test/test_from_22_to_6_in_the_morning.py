# -*- coding: utf-8 -*-
"""A range from an hour past 12 to an hour of the morning ends on the next day.

"From 22 to 6 in the morning" says its start on the 24-hour clock, and the
morning word is a sign that the numbers are hours.  Said on Tuesday 27 June
2017 at 14:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 14, 4)


def known(issue, *row):
    return pytest.param(*row, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason=f"https://github.com/TigreGotico/chronologia/issues/{issue}"))


def _read(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None, text
    return found


@pytest.mark.parametrize("lang,text", [
    ("pl", "od 22 do 6 rano"),
    ("sl", "od 22 do 6 zjutraj"),
    ("hr", "od 22 do 6 ujutro"),
    ("cs", "od 22 do 6 ráno"),
    ("sk", "od 22 do 6 ráno"),
    ("fa", "از 22 تا 6 صبح"),
    ("pt", "das 22 às 6 da manhã"),
    ("gl", "das 22 ás 6 da mañá"),
    ("ro", "de la 22 la 6 dimineața"),
    ("it", "dalle 22 alle 6 di mattina"),
    ("sv", "från 22 till 6 på morgonen"),
    ("da", "fra 22 til 6 om morgenen"),
    ("nb", "fra 22 til 6 på morgenen"),
    ("de", "von 22 bis 6 Uhr morgens"),
    ("de", "von 22 bis 6 am Morgen"),
    # a start with its own hour word
    ("de", "von 22 Uhr bis 6 Uhr morgens"),
    ("de", "zwischen 22 Uhr und 6 Uhr morgens"),
    ("cs", "od 22 hodin do 6 ráno"),
    ("sv", "från klockan 22 till 6 på morgonen"),
    ("bg", "от 22 до 6 сутринта"),
    ("en", "from 22 to 6 in the morning"),
    ("en", "between 22 and 6 am"),
    ("ca", "de les 22 a les 6 del matí"),
    ("es", "de las 22 a las 6 de la mañana"),
    ("ar", "من الساعة 22 إلى 6 صباحا"),
    ("sq", "nga ora 22 deri në 6 paradite"),
    known(2223, "fr", "de 22 à 6 heures du matin"),
    known(2223, "nl", "van 22 tot 6 uur 's ochtends"),
    known(2233, "ru", "с 22 до 6 утра"),
    known(2233, "uk", "з 22 до 6 ранку"),
    known(2223, "pl", "od 22 do 6 w nocy"),
])
def test_the_morning_is_of_the_next_day(lang, text):
    found = _read(text, lang)
    assert (found.span.start, found.span.end) == (
        AstroDate(2017, 6, 27, 22), AstroDate(2017, 6, 28, 6, 1))
    assert found.remainder == ""


@pytest.mark.parametrize("lang,text,start,end,left", [
    ("pl", "jutro od 22 do 6 rano", (6, 28, 22), (6, 29, 6, 1), ""),
    ("pt", "amanhã das 22 às 6 da manhã", (6, 28, 22), (6, 29, 6, 1), ""),
    ("pl", "w piątek od 22 do 6 rano", (6, 30, 22), (7, 1, 6, 1), ""),
    ("en", "from 22 to 6 in the morning on friday", (6, 30, 22), (7, 1, 6, 1),
     ""),
    ("en", "yesterday from 22 to 6 in the morning", (6, 26, 22), (6, 27, 6, 1),
     ""),
    ("en", "the shop is open from 18 to 2 am", (6, 27, 18), (6, 28, 2, 1),
     "the shop is open"),
    ("de", "am Freitag von 22 Uhr bis 6 Uhr morgens", (6, 30, 22),
     (7, 1, 6, 1), ""),
    ("de", "von 20 Uhr bis 2 Uhr nachts", (6, 27, 20), (6, 28, 2, 1), ""),
    ("de", "Nachtschicht von 21 bis 5 Uhr früh", (6, 27, 21), (6, 28, 5, 1),
     "Nachtschicht"),
    # 14:00 has passed at 14:04
    ("pl", "od 14 do 9 rano", (6, 28, 14), (6, 29, 9, 1), ""),
    ("en", "from 22 to 12 am", (6, 27, 22), (6, 28, 0, 1), ""),
])
def test_the_day_of_the_start(lang, text, start, end, left):
    found = _read(text, lang)
    assert (found.span.start, found.span.end) == (
        AstroDate(2017, *start), AstroDate(2017, *end))
    assert found.remainder == left


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "between 15 and 20 people came at 6 in the morning",
     (6, 28, 6), (6, 28, 6, 1)),
    ("en", "I counted from 15 to 20 sheep in the morning",
     (6, 27, 6), (6, 27, 12)),
    ("pl", "od 15 do 20 owiec rano", (6, 27, 6), (6, 27, 12)),
    ("pt", "de 15 a 20 pessoas de manhã", (6, 27, 6), (6, 27, 12)),
    ("en", "from page 22 to page 6 in the morning", (6, 28, 6), (6, 28, 6, 1)),
])
def test_a_count_before_the_morning_opens_no_range(lang, text, start, end):
    span = _read(text, lang).span
    assert (span.start, span.end) == (
        AstroDate(2017, *start), AstroDate(2017, *end))
