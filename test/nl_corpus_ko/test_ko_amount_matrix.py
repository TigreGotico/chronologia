"""An amount beside a date, in each shape of the amount, at each place and
beside each shape of the date.

A Korean numeral is a number only before a counter of time, so the amount
stays in the remainder.  The dates are worked out by hand from the anchor,
Wednesday 12 May 2027, 13:04.
"""
import pytest

from ._corpus import parse

AMOUNTS = ("이만 원", "삼만 오천 원", "만오천 원", "2만 원", "이 만 원", "세 개", "두 명")
DATES = {
    "어제": (2027, 5, 11, 0),
    "토요일": (2027, 5, 15, 0),
    "지난주": (2027, 5, 3, 0),
    "3일 전": (2027, 5, 9, 13),
    "삼 일 전": (2027, 5, 9, 13),
    "두 시간 전": (2027, 5, 12, 11),
    "두 시간 반 전": (2027, 5, 12, 10),
    "오후 세 시": (2027, 5, 12, 15),
    "구월": (2027, 9, 1, 0),
}


@pytest.mark.parametrize("phrase,date", DATES.items())
@pytest.mark.parametrize("amount", AMOUNTS)
@pytest.mark.parametrize("order", ["{a} {d} 냈어", "{d} {a} 냈어", "{d} {a}"])
def test_an_amount_leaves_the_date_beside_it(order, amount, phrase, date):
    span, rest = parse(order.format(a=amount, d=phrase))
    s = span.start
    assert (s.year, s.month, s.day, s.hour) == date
    assert rest == order.replace("{d}", "").strip().replace("  ", " ").format(a=amount)
