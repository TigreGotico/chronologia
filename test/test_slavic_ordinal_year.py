"""An ordinal in words before the word for "year" is a year."""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang,text,year", [
    ("ru", "в две тысячи двадцатом году", 2020),
    ("ru", "в тысяча девятьсот девяносто пятом году", 1995),
    ("uk", "у дві тисячі двадцятому році", 2020),
    ("be", "у дзве тысячы дваццатым годзе", 2020),
    ("pl", "w dwa tysiące dwudziestym roku", 2020),
    ("bg", "в две хиляди и двайсета година", 2020),
])
def test_the_year(lang, text, year):
    span = extract_timespan(text, lang, ANCHOR).span
    assert (span.start, span.end) == (datetime(year, 1, 1), datetime(year + 1, 1, 1))


def test_a_count_of_years_is_no_year():
    span = extract_timespan("две тысячи лет назад", "ru", ANCHOR).span
    assert span.start.year == 17


@pytest.mark.parametrize("text,lo,hi", [
    ("роден во мај илјада деветстотини деведесет и петта", (1995, 5, 1), (1995, 6, 1)),
    ("на 5 мај илјада деветстотини деведесет и петта", (1995, 5, 5), (1995, 5, 6)),
])
def test_a_macedonian_ordinal_above_a_thousand_is_a_year(text, lo, hi):
    for read in (extract_timespan, extract_event):
        span = read(text, "mk", ANCHOR).span
        assert (span.start, span.end) == (datetime(*lo), datetime(*hi))


def test_the_thousand_and_first_visitor_is_no_year():
    assert extract_timespan("илјада и првиот посетител", "mk", ANCHOR) is None
