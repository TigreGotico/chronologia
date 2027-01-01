# -*- coding: utf-8 -*-
"""The half hour after "на" and "а" in ru, uk and be.

"половину" is the accusative of "половина".  Between "на" and an ordinal hour
it is a clock, "на половину седьмого" (6:30, the half of the seventh hour);
anywhere else it is the half of a thing ("половину третьего тома") or a length
("половину дня").

Anchor: Tuesday 2017-06-27 13:04.  Each expected value is worked out by hand.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang,text,start,rest", [
    ("ru", "на половину седьмого утра", (28, 6, 30), "на"),
    ("ru", "встреча на половину девятого", (27, 20, 30), "встреча на"),
    ("ru", "столик на половину девятого вечера", (27, 20, 30), "столик на"),
    ("ru", "поставь будильник на завтра на половину седьмого", (28, 6, 30), "поставь будильник"),
    ("ru", "запиши на сегодня, на половину третьего дня", (27, 14, 30), "запиши"),
    ("ru", "давай на половину двенадцатого ночи", (27, 23, 30), "давай на"),
    ("ru", "в половине седьмого утра", (28, 6, 30), ""),
    ("uk", "на пів на сьому ранку", (28, 6, 30), "на"),
    ("uk", "постав будильник на пів на сьому ранку", (28, 6, 30), "постав будильник на"),
    ("be", "на палову восьмай раніцы", (28, 7, 30), "на"),
    ("be", "палова на сёмую", (27, 18, 30), ""),
    ("be", "а палове восьмай раніцы", (28, 7, 30), ""),
    ("be", "аб палове восьмай", (27, 19, 30), ""),
    ("be", "аб палове восьмай раніцы", (28, 7, 30), ""),
    ("be", "заўтра а палове сёмай раніцы", (28, 6, 30), ""),
    # Tatoeba, CC BY 2.0 FR
    ("be", "а палове восьмай раніцы ў нашым аддзеле міліцыі мы бачым дакументы",
     (28, 7, 30), "ў нашым аддзеле міліцыі мы бачым дакументы"),
])
def test_half_hour(lang, text, start, rest):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None, text
    s = r.span.start
    assert ((s.month, s.day, s.hour, s.minute), r.remainder) == ((6, *start), rest)


@pytest.mark.parametrize("lang,text", [
    ("ru", "половину шестого класса"), ("ru", "половину третьего тома"),
    ("ru", "прочитал половину третьего тома"),
    ("ru", "рассчитано на половину шестого класса"),
    ("ru", "переводчику дали аванс на половину третьего тома"),
    ("ru", "половину седьмого"), ("ru", "половину третьего дня"),
    ("ru", "на половину пятого месяца"), ("ru", "на половину второго года"),
    ("ru", "созвон на половину девятого утра по московскому времени"),
    ("ru", "созвон на половину девятого утра по Киеву"),
    ("ru", "созвон на половину девятого по Киеву"),
    ("ru", "по московскому времени на половину девятого утра"),
    ("ru", "созвон на половину седьмого вечера мск"),
    ("be", "а палове восьмай раніцы па мінскім часе"),
    # the day is not read, so the clock is not today
    ("ru", "встреча с пятого на половину седьмого вечера"),
    ("ru", "встреча к среде на половину седьмого вечера"),
    ("be", "сустрэча пятага а палове сёмай вечара"),
    ("uk", "пів сьомого класу"),
    ("ru", "на половину шестого десятка"),
    ("be", "у палове трэцяй кнігі"),
    ("be", "у палове пятай главы герой памірае"),
    ("be", "у палове першай серыі"),
    ("be", "я спыніўся на палове трэцяй кнігі"),
    ("be", "палове першай групы спадабалася кніга"),
    ("be", "у палове трэцяга тома"),
    ("be", "гаворка аб палове трэцяй кнігі"),
])
def test_half_of_a_thing_is_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


def test_the_half_hour_is_on_the_numbered_day():
    found = extract_timespan("встреча 5-го на половину седьмого вечера", "ru", ANCHOR)
    assert found.span.start.datetime() == datetime(2017, 7, 5, 18, 30)


@pytest.mark.parametrize("text", ["у палове мая", "у першай палове мая"])
def test_the_half_of_a_month_is_no_clock(text):
    r = extract_timespan(text, "be", ANCHOR)
    assert (r.span.start.month, r.span.start.day, r.span.start.hour) == (5, 1, 0)


def test_a_day_of_the_month_after_na():
    r = extract_timespan("на половину девятого мая", "ru", ANCHOR)
    assert (r.span.start.month, r.span.start.day, r.span.start.hour) == (5, 9, 0)


@pytest.mark.parametrize("text,hours", [
    ("половину дня", 12), ("на половину дня", 12), ("спал половину дня", 12),
    ("заняло половину часа", 0.5), ("на половину часа", 0.5),
])
def test_half_of_a_unit_is_a_length(text, hours):
    assert extract_timespan(text, "ru", ANCHOR) is None
    assert extract_duration(text, "ru").duration == timedelta(hours=hours)


def test_until_a_day_ends_with_the_day():
    r = extract_timespan("до завтра на половину седьмого утра", "ru", ANCHOR)
    assert r.span.end == datetime(2017, 6, 29)


def test_the_second_half_of_a_month():
    r = extract_timespan("у другой палове мая", "be", ANCHOR)
    # half of 31 days is 15 days and 12 hours
    assert (r.span.start, r.span.end) == (datetime(2018, 5, 16, 12), datetime(2018, 6, 1))


@pytest.mark.parametrize("text", ["палова трэцяй кнігі", "палову трэцяй кнігі"])
def test_be_half_of_a_book_is_no_clock(text):
    assert extract_timespan(text, "be", ANCHOR) is None
