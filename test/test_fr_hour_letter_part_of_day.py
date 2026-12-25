# SPDX-License-Identifier: Apache-2.0
"""A French clock with the hour letter takes the part of the day after "de".

The end of a range takes in its last minute: "à 2h de l'après-midi" ends at
14:01.
"""
from datetime import datetime as dt

import pytest

from chronologia import extract_timespan

#: Tuesday 27 June 2017, 13:04
TUESDAY = dt(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "demain de 9h du matin à 2h de l'après-midi",
    "demain entre 9h du matin et 2h de l'après-midi",
    "demain de 9:00 à 2:00 de l'après-midi",
    "demain de 9 heures du matin à 2h de l'après-midi",
])
def test_a_french_clock_with_the_hour_letter_takes_its_part_of_the_day(text):
    got = extract_timespan(text, "fr", TUESDAY)
    assert got.span.start.datetime() == dt(2017, 6, 28, 9)
    assert got.span.end.datetime() == dt(2017, 6, 28, 14, 1)
    assert got.remainder == ""


def test_a_french_clock_alone_takes_its_part_of_the_day():
    got = extract_timespan("2h de l'après-midi", "fr", TUESDAY)
    assert got.span.start.datetime() == dt(2017, 6, 27, 14)
    assert got.remainder == ""
