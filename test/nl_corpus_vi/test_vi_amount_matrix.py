"""An amount beside a date, in each shape of the amount, at each place and
beside each shape of the date.

The amount is no part of the date, so each cell has the date of its phrase
and the amount in the remainder.  The dates are worked out by hand from the
anchor, Tuesday 27 June 2017, 13:04.
"""
from datetime import date

import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, AstroDate, parse, remainder, start

AMOUNTS = ("hai triệu", "hai triệu rưỡi", "hai triệu tư", "hai triệu mốt", "1,5 triệu", "2 triệu", "800 nghìn",
           "tám trăm nghìn", "hai triệu ba trăm nghìn", "hai triệu ba", "ba trăm")
DATES = {
    "hôm qua": (2017, 6, 26, 0),
    "ngày mai": (2017, 6, 28, 0),
    "thứ hai": (2017, 7, 3, 0),
    "tuần trước": (2017, 6, 19, 0),
    "tháng trước": (2017, 5, 1, 0),
    "năm sau": (2018, 1, 1, 0),
    "ba ngày trước": (2017, 6, 24, 13),
    "hai giờ trước": (2017, 6, 27, 11),
    "hai giờ chiều": (2017, 6, 27, 14),
    "tháng chín": (2017, 9, 1, 0),
}
#: "ba tuần trước" is three weeks ago and "ba trăm tuần trước" 300 weeks ago:
#: these amounts end in a count of the unit.
COUNTS = {(a, d) for a in ("hai triệu ba", "ba trăm")
          for d in ("tuần trước", "tháng trước", "năm sau")}


def when(text):
    s = start(text)
    return s.year, s.month, s.day, s.hour


ORDERS = ("trả {a} {d}", "{d} trả {a}", "trả {d} {a}", "{d} {a}")
CELLS = [(o, a, d) for o in ORDERS for a in AMOUNTS for d in DATES
         if o != ORDERS[0] or (a, d) not in COUNTS]


@pytest.mark.parametrize("order,amount,phrase", CELLS)
def test_an_amount_leaves_the_date_beside_it(order, amount, phrase):
    text = order.format(a=amount, d=phrase)
    assert when(text) == DATES[phrase]
    assert remainder(text) == order.replace("{d}", "").strip().replace("  ", " ").format(a=amount)


@pytest.mark.parametrize("text,date", [
    ("chín trăm chín mươi chín tuần trước", (1998, 5, 5, 13)),
    ("một nghìn tuần trước", (2017, 6, 19, 0)),
    ("chín trăm chín mươi chín tháng trước", (1934, 3, 27, 13)),
    ("một nghìn tháng trước", (2017, 5, 1, 0)),
    ("chín nghìn ngày trước", (1992, 11, 5, 13)),
])
def test_the_largest_count_of_a_relative_period(text, date):
    """999 weeks are 6993 days, and 999 months are 83 years and 3 months.
    1000 weeks or months are an amount beside last week or last month."""
    assert when(text) == date


def test_ten_thousand_days_are_an_amount():
    """"ngày trước" is the day before.  No period "giờ trước" exists."""
    assert when("mười nghìn ngày trước") == (2017, 6, 26, 0)
    assert remainder("mười nghìn ngày trước") == "mười nghìn"
    assert parse("mười nghìn giờ trước") is None


@pytest.mark.parametrize("text,year", [
    ("sinh năm hai nghìn ba", 2003), ("năm hai nghìn tám", 2008), ("năm hai nghìn một", 2001),
    ("năm hai nghìn năm", 2005), ("năm hai ngàn hai", 2002), ("năm hai nghìn mốt", 2001),
    ("năm một nghìn chín", 1009), ("năm hai nghìn hai lăm", 2025), ("năm hai nghìn mười", 2010),
    ("năm hai nghìn không trăm linh ba", 2003), ("năm một nghìn chín trăm", 1900),
])
def test_a_year_has_no_short_form(text, year):
    """"hai nghìn ba" is 2,300 as a price and 2003 as a year."""
    s = start(text)
    assert (s.year, s.month, s.day) == (year, 1, 1)


def test_a_short_year_closes_a_date():
    assert when("ngày hai tháng ba năm hai nghìn ba") == (2003, 3, 2, 0)
    assert when("tháng ba năm hai nghìn tám") == (2008, 3, 1, 0)


@pytest.mark.parametrize("text,date,rest", [
    ("phòng ba trăm hai hai giờ chiều", (2017, 6, 27, 14), "phòng ba trăm hai"),
    ("trả năm trăm ngày ba tháng năm", (2018, 5, 3, 0), "trả năm trăm"),
    ("trả hai triệu năm 2015", (2015, 1, 1, 0), "trả hai triệu"),
    ("trả hai triệu tháng 9", (2017, 9, 1, 0), "trả hai triệu"),
])
def test_a_number_before_a_date_of_its_own(text, date, rest):
    assert when(text) == date
    assert remainder(text) == rest


@pytest.mark.parametrize("text,date", [
    ("việc này tuần trước", (2017, 6, 19, 0)), ("họ tới tuần trước", (2017, 6, 19, 0)),
    ("ngày này tuần trước", (2017, 6, 19, 0)), ("tháng này năm trước", (2016, 1, 1, 0)),
    ("ngủ tới tám giờ", (2017, 6, 27, 20)), ("làm tới năm giờ chiều", (2017, 6, 27, 17)),
])
def test_nay_and_toi_leave_the_unit_after_them(text, date):
    """"này" is "this" of the noun before it, and "tới" is "arrive, until"."""
    assert when(text) == date


@pytest.mark.parametrize("text", [
    "mấy năm nay", "nhiều năm nay", "vài ngày tới", "những năm tới"])
def test_a_plural_period_is_no_single_one(text):
    """"these few years", "in the next few days"."""
    assert parse(text) is None


@pytest.mark.parametrize("text,date", [
    ("một nghìn rưỡi năm trước", (517, 6, 27, 13)),
    ("một trăm rưỡi ngày trước", (2017, 1, 28, 13)),
])
def test_a_half_after_a_scale_word_counts_years_and_days(text, date):
    """1500 years and 150 days before the anchor."""
    assert when(text) == date


@pytest.mark.parametrize("text,year", [
    ("hai nghìn trước công nguyên", 2000), ("năm trăm trước công nguyên", 500), ("ba trăm tcn", 300),
])
def test_a_spelled_year_before_christ(text, year):
    """Astronomical year numbers: 1 BC is the year 0."""
    span, rest = parse(text)
    assert (span.start.year, rest) == (1 - year, "")


def test_nay_beside_a_part_of_the_day_keeps_the_clock():
    assert when("chiều nay ba giờ") == (2017, 6, 27, 15)


def test_a_clock_minute_with_no_minute_word_is_left_over():
    """The hour stays when "phút" is missing (#2086)."""
    span, rest = parse("hai giờ bốn lăm")
    assert (span.start.hour, rest) == (14, "bốn lăm")


@pytest.mark.parametrize("text", [
    "trả hai triệu tuần này", "trả năm triệu tuần này", "trả ba triệu tuần tới",
    "giá vàng tám mươi triệu tuần này", "trả hai triệu tháng này", "một triệu tháng",
    "trả hai triệu ngày hôm qua", "nộp mười triệu ngày hôm nay", "trả năm triệu giờ này",
    "hai triệu ngày", "trả hai trăm nghìn ngày hôm qua", "trả 200 nghìn ngày hôm qua", "một trăm nghìn tuần"])
def test_a_hundred_thousand_counts_only_years(text):
    """"paid two million this week" has no length."""
    assert extract_duration(text, "vi", anchor=ANCHOR) is None


@pytest.mark.parametrize("text,days", [
    ("mười nghìn ngày", 10000), ("một nghìn tuần", 7000), ("mười nghìn tuần", 70000),
    ("chín mươi chín nghìn tuần", 693000),
    # 1000 months are 83 years and 4 months
    ("một nghìn tháng", (date(2100, 10, 27) - date(2017, 6, 27)).days)])
def test_thousands_of_a_unit_are_a_length(text, days):
    assert extract_duration(text, "vi", anchor=ANCHOR).duration.days == days


def test_two_million_yesterday_is_yesterday():
    assert start("trả hai triệu ngày hôm qua") == AstroDate(2017, 6, 26)


@pytest.mark.parametrize("text,date,rest", [
    ("trả hai triệu năm giờ chiều", (2017, 6, 27, 17), "trả hai triệu"),
    ("chuyển ba triệu năm giờ trước", (2017, 6, 27, 8), "chuyển ba triệu"),
    ("trả 2 triệu năm phút trước", (2017, 6, 27, 12), "trả 2 triệu"),
    ("trả hai triệu năm tuần trước", (2017, 5, 23, 13), "trả hai triệu"),
    ("trả hai trăm nghìn năm giờ chiều", (2017, 6, 27, 17), "trả hai trăm nghìn"),
    ("trả hai triệu mười hai giờ trưa", (2017, 6, 28, 12), "trả hai triệu"),
    ("chuyển ba triệu mười giờ trước", (2017, 6, 27, 3), "chuyển ba triệu"),
])
def test_five_and_ten_count_the_unit_after_an_amount(text, date, rest):
    """"năm" is five and the year, and "mười" closes a number after "triệu"."""
    assert when(text) == date
    assert remainder(text) == rest


def test_ten_and_a_half_is_a_clock_time_after_an_amount():
    assert when("trả hai triệu mười rưỡi chiều") == when("mười rưỡi chiều")
    assert remainder("trả hai triệu mười rưỡi chiều") == "trả hai triệu"


def test_a_thousand_and_ten_has_its_zero_hundred():
    assert when("một nghìn không trăm mười ngày trước") == (2014, 9, 21, 13)


def test_a_spelled_year_keeps_its_tens():
    assert start("hai nghìn mười").year == 2010


def test_tens_after_a_thousand_are_a_year_before_christ():
    span, rest = parse("ba nghìn mười trước công nguyên")
    assert (span.start.year, rest) == (1 - 3010, "")


@pytest.mark.parametrize("text", [
    "trả năm nghìn ngày hôm qua", "vé năm nghìn tuần này", "trả hai nghìn tháng này"])
def test_thousands_count_no_named_period(text):
    assert extract_duration(text, "vi", anchor=ANCHOR) is None


@pytest.mark.parametrize("text,seconds", [
    ("tuổi thọ một trăm nghìn giờ", 100000 * 3600), ("chín trăm nghìn phút", 900000 * 60),
    ("chín trăm nghìn giây", 900000)])
def test_hundreds_of_thousands_of_hours_are_a_length(text, seconds):
    assert extract_duration(text, "vi", anchor=ANCHOR).duration.total_seconds() == seconds


def test_ten_after_three_thousand_is_a_number_of_its_own():
    """3010 days are "ba nghìn không trăm mười ngày"."""
    assert extract_duration("ba nghìn mười ngày", "vi", anchor=ANCHOR).duration.days == 10
    assert extract_duration("ba nghìn không trăm mười ngày", "vi", anchor=ANCHOR).duration.days == 3010
