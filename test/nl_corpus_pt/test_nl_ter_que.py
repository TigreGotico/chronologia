"""The "que" of "ter que" (to have to) opens no told clause.  The expected times are
counted by hand from Tuesday 27 June 2017."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


def start(text):
    return extract_timespan(text, "pt", datetime(2017, 6, 27, 13, 4)).span.start.datetime()


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='#2624 the "que" of "ter que" takes the clock off the day')
@pytest.mark.parametrize("text, day, hour", [
    ("amanhã tenho que ir ao médico às 8", 28, 8),
    ("amanhã temos que sair às 8", 28, 8),
    ("sexta tenho que ir ao médico às 10", 30, 10)])
def test_a_duty_keeps_the_clock_of_its_day(text, day, hour):
    assert start(text) == datetime(2017, 6, day, hour)


@pytest.mark.parametrize("text, hour", [
    ("amanhã tenho de ir ao médico às 8", 8),
    ("lembra-me amanhã que a loja abre às 8", 0)])
def test_only_a_told_clause_keeps_its_clock(text, hour):
    assert start(text) == datetime(2017, 6, 28, hour)
