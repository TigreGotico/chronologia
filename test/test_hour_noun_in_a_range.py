"""An hour noun beside the start of a range: pl "od godziny 22 do 6 rano", pt
"das 22 horas às 6 da manhã".

Said on Tuesday 27 June 2017 at 14:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

NOW = datetime(2017, 6, 27, 14, 4)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def read(text, lang):
    got = extract_timespan(text, lang, NOW)
    return got and (got.span.start_datetime, got.span.end_datetime,
                    got.remainder)


@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("pl", "od godziny 22 do 6 rano", (27, 22), (28, 6, 1), ""),
    ("pl", "od godziny 22 do godziny 6 rano", (27, 22), (28, 6, 1), ""),
    ("pl", "od godziny 9 do 17", (28, 9), (28, 17, 1), ""),
    ("pl", "jutro od godziny 9 do 17", (28, 9), (28, 17, 1), ""),
    ("pl", "od godziny 9 do 17 w piątek", (30, 9), (30, 17, 1), ""),
    ("pl", "od godziny 9 rano do 5 po południu", (28, 9), (28, 17, 1), ""),
    ("pl", "między godziną 9 a godziną 17", (28, 9), (28, 17, 1), ""),
    ("pl", "sklep jest otwarty od godziny 8 do 20", (28, 8), (28, 20, 1),
     "sklep jest otwarty"),
    ("pt", "das 22 horas às 6 da manhã", (27, 22), (28, 6, 1), ""),
    ("pt", "das 9 horas às 17 horas", (28, 9), (28, 17, 1), ""),
    ("pt", "amanhã das 9 horas às 5 da tarde", (28, 9), (28, 17, 1), ""),
    ("pt", "das nove horas às cinco da tarde", (28, 9), (28, 17, 1), ""),
    ("gl", "das 22 horas ás 6 da mañá", (27, 22), (28, 6, 1), ""),
    ("gl", "mañá das 9 horas ás 5 da tarde", (28, 9), (28, 17, 1), ""),
])
def test_range(lang, text, start, end, rest):
    assert read(text, lang) \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end), rest)


@pytest.mark.parametrize("lang,text", [
    # an hour is a length here, and "godzina policyjna" is a curfew
    ("pl", "od pół godziny do godziny"), ("pl", "od godziny pada deszcz"),
    ("pl", "do godziny policyjnej"), ("pl", "skróć czas do godziny"),
    ("pt", "de 2 horas a 3 horas"),
])
def test_length_is_no_clock(lang, text):
    assert read(text, lang) is None


@pytest.mark.parametrize("text,day,rest", [
    ("10 lipca do godziny 17", 10, "do godziny 17"),
    ("w środę 5 lipca do godziny 17", 5, "do godziny 17"),
    ("czynne 5 lipca do godziny 20", 5, "czynne do godziny 20"),
    ("zgłoszenia 10 lipca do godziny 17", 10, "zgłoszenia do godziny 17"),
])
def test_the_end_is_no_day_of_the_month(text, day, rest):
    assert read(text, "pl") == (datetime(2017, 7, day),
                                datetime(2017, 7, day + 1), rest)


def test_the_hour_behind_a_deadline():
    assert read("do 10 lipca do godziny 12", "pl") \
        == (NOW, datetime(2017, 7, 11), "do godziny 12")


def test_the_start_is_no_day_of_the_month():
    assert "godziny 9" in read("od godziny 9 do 17 lipca", "pl")[2]


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("text,start,end", [
    ("od piątku do godziny 17 w niedzielę", (6, 5), (6, 8)),
    ("od poniedziałku do godziny 17 w piątek", (6, 1), (6, 6)),
    ("od dziś do godziny 9 jutro", (6, 1), (6, 3)),
    ("od godziny 9 w piątek do niedzieli", (6, 5), (6, 8)),
    ("od godziny 22 w piątek do 6 rano w sobotę", (6, 5), (6, 6, 6, 1)),
    ("od 5 czerwca do godziny 17 10 czerwca", (6, 5), (6, 11)),
    ("od 1 czerwca do godziny 12 w piątek", (6, 1), (6, 6)),
    ("od maja do godziny 17 jutro", (5, 1), (6, 3)),
])
def test_a_named_day_beside_the_hour(text, start, end, hour):
    # Monday 1 June 2026
    got = extract_timespan(text, "pl", datetime(2026, 6, 1, hour))
    assert (got.span.start_datetime, got.span.end_datetime) \
        == (datetime(2026, *start), datetime(2026, *end))


@pytest.mark.xfail(strict=True, reason=ISSUE + "2340")
@pytest.mark.parametrize("text,end", [
    # 9 o'clock today until 17 July
    ("od godziny 9 do 17 lipca", (7, 18)),
    # the 17 is no day of July
    ("między 5 lipca a godziną 17", (7, 6)),
    ("między godziną 9 a godziną 17 lipca", (7, 18)),
])
def test_an_hour_beside_a_date(text, end):
    start, last, _rest = read(text, "pl")
    assert last == datetime(2017, *end) and start < datetime(2017, 7, 6)
    assert start >= datetime(2017, 6, 27)


def test_hours_of_work_start_no_range():
    assert read("das 3 horas de trabalho às 5 da tarde", "pt") \
        == (datetime(2017, 6, 27, 17), datetime(2017, 6, 27, 17, 1),
            "das 3 horas de trabalho")


@pytest.mark.parametrize("lang,text,start,end", [
    ("pt", "das 9 horas às 17", (28, 9), (28, 17, 1)),
    ("pt", "reunião das 9 horas às 11 horas na sexta", (30, 9), (30, 11, 1)),
    ("hr", "od 22 sata do 6 ujutro", (27, 22), (28, 6, 1)),
    ("sl", "od 22. ure do 6 zjutraj", (27, 22), (28, 6, 1)),
    ("uk", "з 22 години до 6 ранку", (27, 22), (28, 6, 1)),
])
@pytest.mark.xfail(strict=True, raises=(AssertionError, TypeError),
                   reason=ISSUE + "2223")
def test_known_failures(lang, text, start, end):
    assert read(text, lang)[:2] \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end))
