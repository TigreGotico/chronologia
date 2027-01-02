# -*- coding: utf-8 -*-
"""de "halb <hour>" with a day period reads as a clock time in that half of the day.

DWDS, "halb", c) Grammatik: zeitlich: "es ist halb zwölf Uhr (= elf Uhr
dreißig)", so "halb sieben" is 06:30.  An adverb between "heute" and the clock
("heute schon um halb sieben morgens angekommen") left the day and the clock
apart, and the day alone won.  "in der Früh(e)" is a synonym of "morgens"
(DWDS, "morgens", synonym list), so "halb acht in der Früh" is 07:30.

Anchor: Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

# sentences of the chronologia-benchmark de date_clock_forms rows
BENCHMARK_ROWS = [
    ("Trag bitte im Protokoll ein, dass die Lieferung heute schon um halb "
     "sieben morgens angekommen ist.", datetime(2017, 6, 27, 6, 30)),
    ("Trag im Protokoll bitte nachträglich ein, dass der Techniker heute "
     "schon um halb acht morgens die Heizung im Keller gewartet hat.",
     datetime(2017, 6, 27, 7, 30)),
    ("Trag bitte noch im Vereinskalender ein, dass die Chorprobe heute "
     "schon um halb zehn morgens stattgefunden hat.",
     datetime(2017, 6, 27, 9, 30)),
    ("Meinen Wecker hatte ich heute tatsächlich auf halb drei in der Nacht "
     "gestellt, damit ich die Sternschnuppen über dem See nicht verpasse.",
     datetime(2017, 6, 27, 2, 30)),
    ("Trag den Schichtbeginn in der Bäckerei bitte nachträglich für heute "
     "auf halb acht in der Früh ein, damit die Abrechnung stimmt.",
     datetime(2017, 6, 27, 7, 30)),
]


@pytest.mark.parametrize("text, start", BENCHMARK_ROWS)
def test_halb_with_day_period_is_a_clock_on_the_day(text, start):
    got = extract_timespan(text, "de", ANCHOR).span
    assert got.start_datetime == start
    assert got.end_datetime == start + timedelta(minutes=1)


CLOCKS = [
    ("um halb sieben", datetime(2017, 6, 27, 18, 30)),
    ("halb sieben abends", datetime(2017, 6, 27, 18, 30)),
    ("um sieben Uhr morgens", datetime(2017, 6, 28, 7)),
    ("halb zwölf mittags", datetime(2017, 6, 28, 11, 30)),
    ("heute Abend um halb acht", datetime(2017, 6, 27, 19, 30)),
    ("morgen um halb neun", datetime(2017, 6, 28, 8, 30)),
    ("morgen früh um halb acht", datetime(2017, 6, 28, 7, 30)),
    ("heute früh um halb sieben", datetime(2017, 6, 27, 6, 30)),
    ("heute um halb drei in der Nacht", datetime(2017, 6, 27, 2, 30)),
    ("gestern schon um halb zehn abends", datetime(2017, 6, 26, 21, 30)),
    ("heute bereits um sieben Uhr abends", datetime(2017, 6, 27, 19)),
    ("um halb acht in der Früh", datetime(2017, 6, 28, 7, 30)),
]


@pytest.mark.parametrize("text, start", CLOCKS)
def test_clock_forms_keep_their_reading(text, start):
    assert extract_timespan(text, "de", ANCHOR).span.start_datetime == start


@pytest.mark.parametrize("text", [
    "halb so viel",
    "Ich habe eine halbe Stunde gewartet.",
    "Er kennt halb Deutschland.",
])
def test_halb_that_is_not_a_clock_reads_no_time(text):
    assert extract_timespan(text, "de", ANCHOR) is None


def test_die_halbe_nacht_stays_the_night_band():
    got = extract_timespan("Wir haben die halbe Nacht geredet.", "de", ANCHOR)
    # the night of the anchor day, 00:00 to 05:00, has ended
    assert got.span.start_datetime == datetime(2017, 6, 28, 0)
    assert got.span.end_datetime == datetime(2017, 6, 28, 5)
