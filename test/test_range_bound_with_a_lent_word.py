# SPDX-License-Identifier: Apache-2.0
"""A range bound that takes a word from the other bound still reads.

The end of a range takes in its last minute: "à 2h" ends at 02:01.
"""
from datetime import datetime as dt

import pytest

from chronologia import extract_timespan

#: Tuesday 27 June 2017, 13:04
TUESDAY = dt(2017, 6, 27, 13, 4)


def _read(lang, text):
    got = extract_timespan(text, lang, TUESDAY)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@pytest.mark.parametrize("text, start, end", [
    ("demain de 3 à 5h du matin", dt(2017, 6, 28, 3), dt(2017, 6, 28, 5, 1)),
    # a speaker means 21:00 to 02:00: issue #2104
    ("demain de 9 à 2h du matin", dt(2017, 6, 28, 9), dt(2017, 6, 29, 2, 1)),
    ("demain de 3 à 5h du soir", dt(2017, 6, 28, 15), dt(2017, 6, 28, 17, 1)),
])
def test_a_french_start_takes_the_part_of_the_day_of_the_end(text, start, end):
    assert _read("fr", text) == (start, end, "")


@pytest.mark.parametrize("text, start, end, rest", [
    ("morgen van 9 tot 2 vanmiddag",
     dt(2017, 6, 28, 12), dt(2017, 6, 28, 18), "9 2"),
    ("op vrijdag van 3 tot 5 vanmiddag",
     dt(2017, 6, 30, 12), dt(2017, 6, 30, 18), "3 5"),
    ("herinner me morgen van 3 tot 5 vanmiddag",
     dt(2017, 6, 28, 12), dt(2017, 6, 28, 18), "herinner me 3 5"),
    ("morgen tussen 3 en 5 vanavond",
     dt(2017, 6, 28, 18), dt(2017, 6, 29), "3 5"),
])
def test_a_part_of_today_does_not_cancel_the_day_before_the_range(
        text, start, end, rest):
    assert _read("nl", text) == (start, end, rest)


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/2116")
def test_bare_hours_take_a_part_of_today():
    assert _read("nl", "vandaag van 6 tot 8 vanavond") == (
        dt(2017, 6, 27, 18), dt(2017, 6, 27, 20, 1), "")


def test_a_holiday_range_before_a_long_text_keeps_its_day():
    text = ("el lunes de pascua de 9 a 11, luego vamos a la biblioteca, "
            "hablamos con todos; y buscamos el libro que mi padre dejó en "
            "una mesa cerca de la ventana, si todavía está.")
    assert _read("es", text)[0].date() == dt(2018, 4, 2).date()
