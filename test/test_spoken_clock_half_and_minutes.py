# -*- coding: utf-8 -*-
"""Clock readings that took the wrong half of the day, day or minute.

Every expected instant is worked out by hand from the anchor of its row.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

# Tuesday 2017-06-27
A13 = datetime(2017, 6, 27, 13, 4)
A09 = datetime(2017, 6, 27, 9, 4)


def dt(*parts):
    return datetime(*parts)


CLOCKS = [
    # #1771: a day-part word places the time counted back from twelve
    ("de", "um Viertel vor zwölf vormittags", A09, dt(2017, 6, 27, 11, 45)),
    ("de", "um halb zwölf vormittags", A09, dt(2017, 6, 27, 11, 30)),
    ("de", "um halb zwölf abends", A09, dt(2017, 6, 27, 23, 30)),
    # a word whose band holds noon keeps the hour before noon
    ("de", "um Viertel vor zwölf nachmittags", A09, dt(2017, 6, 27, 11, 45)),
    ("en", "quarter to twelve in the afternoon", A09,
     dt(2017, 6, 27, 11, 45)),
    # an am/pm mark stays with the named hour
    ("en", "quarter to twelve pm", A09, dt(2017, 6, 27, 11, 45)),
    # #1428: twelve in an evening band that ends at midnight is midnight
    ("nl", "vanavond om 12", A13, dt(2017, 6, 28, 0, 0)),
    ("nl", "vanavond om half een", A13, dt(2017, 6, 28, 0, 30)),
    # #1765: the midnight that ends the named night
    ("en", "tonight at twelve thirty", dt(2026, 10, 23, 0, 0, 30),
     dt(2026, 10, 24, 0, 30)),
    ("en", "tonight at 12:30", dt(2026, 10, 23, 0, 0, 30),
     dt(2026, 10, 24, 0, 30)),
    # #1134: the evening word before the clock
    ("nl", "vandaag 's avonds om 8:00", dt(2017, 6, 27, 21, 0),
     dt(2017, 6, 27, 20, 0)),
    ("nl", "vandaag 's avonds om 8 uur", dt(2017, 6, 27, 21, 0),
     dt(2017, 6, 27, 20, 0)),
    ("nl", "'s ochtends om 8 uur", A13, dt(2017, 6, 28, 8, 0)),
]


@pytest.mark.parametrize("lang, text, anchor, start", CLOCKS)
def test_clock_start_and_remainder(lang, text, anchor, start):
    got = extract_timespan(text, lang, anchor)
    assert got is not None
    assert got.span.start.datetime() == start
    assert got.remainder == ""


@pytest.mark.parametrize("hour", [5, 21])
def test_evening_word_before_the_clock_is_one_mention(hour):
    got = extract_timespans("vandaag 's avonds om 8:00", "nl",
                            dt(2017, 6, 27, hour, 0))
    assert [m.span.start.datetime() for m in got] == [dt(2017, 6, 27, 20, 0)]


def test_a_number_with_its_own_unit_is_no_minute():
    # #1813
    got = extract_timespan("Heute um 8 Uhr 3 Stunden gearbeitet.", "de", A13)
    assert got.span.start.datetime() == dt(2017, 6, 27, 8, 0)
    assert got.remainder == "3 Stunden gearbeitet"


@pytest.mark.parametrize("text", [
    "von 12 bis 14 Uhr", "von 12 bis 14:00",
])
def test_twelve_before_a_24_hour_end_is_noon(text):
    # #1695
    got = extract_timespan(text, "de", A13)
    assert got.span.start.datetime() == dt(2017, 6, 27, 12, 0)
    assert got.span.end.datetime() == dt(2017, 6, 27, 14, 1)
