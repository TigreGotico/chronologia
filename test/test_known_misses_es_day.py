"""Known misses: Spanish weekday with a day number, and a date after «noches del».

Each case is a native Spanish sentence with a calendar date. extract_timespan
must return that date. The tests are strict xfails: when a case starts to pass,
the run reports XPASS and the case must be removed or moved.
"""
from datetime import date, datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1824 weekday «el lunes 7» reads the day number as 3 July")
def test_el_lunes_7_is_the_seventh_of_august():
    r = extract_timespan("Voy al médico el lunes 7.", lang="es", anchor=ANCHOR)
    assert r is not None and r.span.start.date() == date(2017, 8, 7)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1825 «una de esas noches del 31 de diciembre» gives no date")
def test_noches_del_31_de_diciembre_is_the_31st_of_december():
    r = extract_timespan("Una de esas noches del 31 de diciembre", lang="es", anchor=ANCHOR)
    assert r is not None and r.span.start.date() == date(2017, 12, 31)
