"""An ordinal in words before the word for "year" is a year."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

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
