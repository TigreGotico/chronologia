# -*- coding: utf-8 -*-
"""The long form "an dem Morgen" reads as "am Morgen", the part of the day.

DWDS, "am", 1.: "durch »an dem« ... ersetzbar".  "morgen" alone is the day
after.  Expected values are worked out by hand: 4 March 2026 is a Wednesday,
and the morning band of German is 05:00 to 10:00 (CLDR).
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 14, 22)


def _readings(text, hour):
    """What the four span readers give for ``text``."""
    anchor = datetime(2026, 3, 4, hour)
    spans = (extract_timespan(text, "de", anchor).span,
             extract_timespans(text, "de", anchor)[0].span,
             extract_event(text, "de", anchor).span,
             extract_candidates(text, "de", anchor)[0].span)
    return [(s.start_datetime, s.end_datetime) for s in spans]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end,remainder", [
    ("heute an dem Morgen", (4, 5), (4, 10), ""),
    ("morgen an dem Morgen", (5, 5), (5, 10), ""),
    ("an dem Freitag an dem Morgen", (6, 5), (6, 10), ""),
    ("den Wecker an dem Freitag an dem Morgen", (6, 5), (6, 10), "den Wecker"),
    ("den wecker an dem freitag an dem morgen", (6, 5), (6, 10), "den wecker"),
])
def test_morning_of_a_day(text, start, end, remainder, hour):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    assert _readings(text, hour) == [expected] * 4
    result = extract_timespan(text, "de", datetime(2026, 3, 4, hour))
    assert result.remainder == remainder


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("short,long", [
    ("den am Morgen", "den an dem Morgen"),
    ("den Wecker am Morgen", "den Wecker an dem Morgen"),
    ("lösche den 6:30 Wecker am Morgen", "lösche den 6:30 Wecker an dem Morgen"),
    ("am Morgen um 7", "an dem Morgen um 7"),
    ("um halb sieben am Morgen", "um halb sieben an dem Morgen"),
    ("am Morgen des 5. Mai", "an dem Morgen des 5. Mai"),
    ("ruf mich am Morgen an", "ruf mich an dem Morgen an"),
])
def test_long_form_reads_as_the_short_form(short, long, hour):
    assert _readings(long, hour) == _readings(short, hour)


def test_alarm_in_the_morning():
    assert _readings("den an dem morgen", 9) == [
        (datetime(2026, 3, 4, 5), datetime(2026, 3, 4, 10))] * 4
    assert _readings("lösche den 6:30 wecker an dem morgen", 9)[0][0] == \
        datetime(2026, 3, 5, 6, 30)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,rule", [
    ("jeden Tag an dem Morgen um 7", "FREQ=DAILY;BYHOUR=7"),
    ("jeden Montag an dem Morgen um 7 Uhr", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7"),
    ("montags an dem morgen um 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7"),
    ("um 7 Uhr an dem Morgen jeden Tag", "FREQ=DAILY;BYHOUR=7"),
    ("jeden Montag im März an dem Morgen um 7 Uhr",
     "FREQ=WEEKLY;BYMONTH=3;BYDAY=MO;BYHOUR=7"),
    ("jeden Tag an dem Morgen um 7 bis zu dem 10. Mai",
     "FREQ=DAILY;UNTIL=20260510T070000;BYHOUR=7"),
    ("jeden Morgen um 7 Uhr", "FREQ=DAILY;BYHOUR=7"),
    ("jeden Morgen im März um 7 Uhr", "FREQ=DAILY;BYMONTH=3;BYHOUR=7"),
])
def test_rule_in_the_morning(text, rule, hour):
    result = extract_recurrence(text, "de", datetime(2026, 3, 4, hour))
    assert (result.recurrence.to_string(), result.remainder) == (rule, "")


# "an dem" opens a relative clause, and "morgen" in it is the day after.  A
# comma or a part of the day behind "morgen" settles it.
_TOMORROW = [
    ("der Tisch, an dem morgen gegessen wird", (5, 0), (6, 0)),
    ("das Haus, an dem morgen um 9 Uhr gebaut wird", (5, 9), (5, 9, 1)),
    ("der Tisch, an dem morgen früh gegessen wird", (5, 5), (5, 10)),
    ("der Tisch, an dem morgen Abend gegessen wird", (5, 18), (6, 0)),
    ("das Haus an dem morgen Abend gefeiert wird", (5, 18), (6, 0)),
    ("das haus an dem morgen abend um 8 gefeiert wird", (5, 20), (5, 20, 1)),
    ("der tisch an dem morgen mittag gegessen wird", (5, 12), (5, 12, 1)),
    ("der tisch an dem morgen nachmittag gegessen wird", (5, 13), (5, 18)),
    ("der tisch an dem morgen vormittag gegessen wird", (5, 10), (5, 12)),
    ("das projekt an dem morgen früh gearbeitet wird", (5, 5), (5, 10)),
    ("das projekt an dem wir morgen arbeiten", (5, 0), (6, 0)),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end", _TOMORROW)
def test_tomorrow_in_a_relative_clause(text, start, end, hour):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    assert _readings(text, hour) == [expected] * 4


def test_day_that_a_relative_clause_describes():
    text = "der Tag, an dem morgen die Prüfung beginnt"
    span = extract_timespan(text, "de", datetime(2026, 3, 4, 9)).span
    assert span.start_datetime == datetime(2026, 3, 5)


@pytest.mark.parametrize("text", [
    "Ich bin müde. An dem Morgen des 5. Mai fahren wir",
    "An dem Morgen des 5. Mai fahren wir",
])
def test_a_sentence_opens_with_no_relative_clause(text):
    assert _readings(text, 9) == [
        (datetime(2026, 5, 5, 5), datetime(2026, 5, 5, 10))] * 4


@pytest.mark.xfail(strict=True, reason="#2487: without a comma, the words are "
                                       "those of the part of the day")
@pytest.mark.parametrize("text,start,end", [
    ("der Tisch an dem morgen gegessen wird", (5, 0), (6, 0)),
    ("der Tag an dem morgen die Prüfung beginnt", (5, 0), (6, 0)),
    ("das haus an dem morgen um 9 uhr gebaut wird", (5, 9), (5, 9, 1)),
])
def test_tomorrow_in_a_relative_clause_without_a_comma(text, start, end):
    assert _readings(text, 9)[0] == (datetime(2026, 3, *start),
                                     datetime(2026, 3, *end))


@pytest.mark.xfail(strict=True, reason="#2487: extract_event takes \"der Tag\" "
                                       "as a length and loses the comma")
def test_event_of_a_day_that_a_relative_clause_describes():
    event = extract_event("der Tag, an dem morgen die Prüfung beginnt", "de",
                          datetime(2026, 3, 4, 9))
    assert event.span.start_datetime == datetime(2026, 3, 5)
