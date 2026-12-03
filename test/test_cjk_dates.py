"""zh and ja: numeric calendar dates (y年M月d日).

Expected values are worked out by hand from the anchor, Tuesday 2017-06-27.
A year-less date is the next occurrence, as en reads "3 July" (2017-07-03).
Sources: CLDR 47 long date pattern «y年M月d日» for zh and ja; CC-CEDICT 號 号
«day of a month»; CLDR zh month names 一月 to 十二月.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def d(*parts):
    return datetime(*parts)


DATES = [
    ("zh", "2017年7月3日", d(2017, 7, 3), d(2017, 7, 4)),
    ("zh", "7月3日", d(2017, 7, 3), d(2017, 7, 4)),
    ("zh", "7月3号", d(2017, 7, 3), d(2017, 7, 4)),
    ("zh", "2017年7月", d(2017, 7, 1), d(2017, 8, 1)),
    ("zh", "七月三日", d(2017, 7, 3), d(2017, 7, 4)),
    ("zh", "十二月二十五日", d(2017, 12, 25), d(2017, 12, 26)),
    ("zh", "2016年2月29日", d(2016, 2, 29), d(2016, 3, 1)),
    ("zh", "12月25日", d(2017, 12, 25), d(2017, 12, 26)),
    ("zh", "2018年1月1日", d(2018, 1, 1), d(2018, 1, 2)),
    ("zh", "7月3日下午三点", d(2017, 7, 3, 15), d(2017, 7, 3, 15, 1)),
    ("ja", "2017年7月3日", d(2017, 7, 3), d(2017, 7, 4)),
    ("ja", "7月3日", d(2017, 7, 3), d(2017, 7, 4)),
    ("ja", "2017年7月", d(2017, 7, 1), d(2017, 8, 1)),
    ("ja", "12月25日", d(2017, 12, 25), d(2017, 12, 26)),
    ("ja", "2017年12月31日", d(2017, 12, 31), d(2018, 1, 1)),
    ("ja", "7月3日午後3時", d(2017, 7, 3, 15), d(2017, 7, 3, 15, 1)),
]


@pytest.mark.parametrize("lang,text,start,end", DATES)
def test_date(lang, text, start, end):
    got = extract_timespan(text, lang, anchor=ANCHOR)
    assert got is not None, text
    assert got.span.start == start and got.span.end == end, text
    assert got.remainder == "", text


# A count, a duration or an era year is no date of the calendar year:
# 令和5年 is 2023, so 令和5年7月3日 must not read as 3 July 2017.
NOT_A_DATE = [
    ("zh", "三年"), ("zh", "3个月"), ("zh", "三个月后"), ("zh", "一日"),
    ("zh", "每月"), ("zh", "几月几日"), ("zh", "3年7个月"),
    ("ja", "三年"), ("ja", "3ヶ月"), ("ja", "2日間"), ("ja", "一日中"),
    ("ja", "何月何日"), ("ja", "毎月"), ("ja", "3年7ヶ月"),
    ("ja", "令和5年7月3日"), ("ja", "令和五年七月三日"),
    ("ja", "昭和63年12月25日"), ("ja", "平成29年7月"),
]


@pytest.mark.parametrize("lang,text", NOT_A_DATE)
def test_not_a_date(lang, text):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None
