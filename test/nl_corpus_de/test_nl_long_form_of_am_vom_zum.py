# -*- coding: utf-8 -*-
"""The long form of a German contraction reads as the short form.

"am" can be replaced by "an dem" (DWDS, "am", 1.) and "vom" is "von dem"
(Duden, "vom").  ovos-utterance-normalizer writes the long form, with the case
of the speaker's text.  Expected values are worked out by hand from the
calendar of 2026: 4 March is a Wednesday, 6 March a Friday, 5 May a Tuesday.
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 14, 22)


def _anchor(hour):
    return datetime(2026, 3, 4, hour)


def _times(span):
    return span.start_datetime, span.end_datetime


def _readings(text, hour):
    """What the readers of one span give for ``text``."""
    anchor = _anchor(hour)
    event = extract_event(text, "de", anchor)
    return [_times(extract_timespan(text, "de", anchor).span),
            _times(event.span),
            _times(extract_candidates(text, "de", anchor)[0].span)]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end,remainder", [
    ("die Woche von dem 5. Mai", (5, 4), (5, 11), ""),
    ("in der Woche von dem 5. Mai", (5, 4), (5, 11), ""),
    ("Urlaub in der Woche von dem 5. Mai", (5, 4), (5, 11), "Urlaub"),
    ("Treffen an dem Freitag mit Anna", (3, 6), (3, 7), "Treffen mit Anna"),
    ("treffen an dem freitag mit anna", (3, 6), (3, 7), "treffen mit anna"),
    ("ruf mich an dem Freitag an", (3, 6), (3, 7), "ruf mich an"),
    ("an dem 5. Mai", (5, 5), (5, 6), ""),
    ("an dem nächsten Tag", (3, 5), (3, 6), ""),
    ("Messe von dem 5. bis zu dem 7. Mai", (5, 5), (5, 8), ""),
])
def test_long_form_of_a_day(text, start, end, remainder, hour):
    expected = datetime(2026, *start), datetime(2026, *end)
    assert _readings(text, hour) == [expected] * 3
    assert extract_timespan(text, "de", _anchor(hour)).remainder == remainder


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("short,long", [
    ("die Woche vom 5. Mai", "die Woche von dem 5. Mai"),
    ("Treffen am Freitag mit Anna", "Treffen an dem Freitag mit Anna"),
    ("am Freitag um 9 Uhr", "an dem Freitag um 9 Uhr"),
    ("am Montag und am Mittwoch um 9", "an dem Montag und an dem Mittwoch um 9"),
    ("Messe vom 5. bis zum 7. Mai", "Messe von dem 5. bis zu dem 7. Mai"),
    ("bis zum Freitag um 9 Uhr", "bis zu dem Freitag um 9 Uhr"),
    ("um 9 Uhr am Bahnhof heute Abend", "um 9 Uhr an dem Bahnhof heute Abend"),
    ("am Abend um 8 Uhr", "an dem Abend um 8 Uhr"),
])
def test_all_mentions_of_the_long_form(short, long, hour):
    a, b = ([m.span for m in extract_timespans(text, "de", _anchor(hour))]
            for text in (short, long))
    assert a and a == b


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,day,end", [
    ("hat die Bank an dem Montag von dem Morgen bis zu dem Mittag offen",
     (3, 9), (3, 9, 12, 1)),
    ("an dem Samstag von dem Morgen bis zu dem Mittag", (3, 7), (3, 7, 12, 1)),
    ("Seminar an dem Freitag von dem Morgen bis zu dem Abend", (3, 6), (3, 7)),
    ("an dem Freitag von dem Vormittag bis zu dem Abend", (3, 6), (3, 7)),
    ("an dem 5. Mai von dem Morgen bis zu dem Abend", (5, 5), (5, 6)),
    ("an dem 5. Mai von dem Vormittag bis zu dem Abend", (5, 5), (5, 6)),
    ("heute von dem Morgen bis zu dem Abend", (3, 4), (3, 5)),
    ("heute von dem Vormittag bis zu dem Abend", (3, 4), (3, 5)),
])
def test_day_before_a_range_of_parts(text, day, end, hour):
    for start, stop in _readings(text, hour):
        assert (start.month, start.day) == day
        assert stop == datetime(2026, *end)


@pytest.mark.parametrize("hour", HOURS)
def test_evening_that_opens_a_range(hour):
    text = "an dem Montag von dem Abend bis zu dem Morgen"
    assert [s for s, _ in _readings(text, hour)] == [datetime(2026, 3, 9, 18)] * 3


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,day,clock", [
    ("Kurs von dem 5. bis zu dem 7. Mai um 9 Uhr", 7, 9),
    ("Tabletten von dem 5. bis zu dem 10. Mai um 8 Uhr", 10, 8),
])
def test_clock_behind_a_range_of_dates(text, day, clock, hour):
    assert _readings(text, hour)[0] == (datetime(2026, 5, day, clock),
                                        datetime(2026, 5, day, clock, 1))


@pytest.mark.parametrize("text,clock", [
    ("treffen um 9 Uhr an dem Bahnhof heute Abend", 21),
    ("treffen um 8 an dem bahnhof heute abend", 20),
])
def test_evening_behind_a_place_with_the_long_form(text, clock):
    assert [s for s, _ in _readings(text, 9)] == [datetime(2026, 3, 4, clock)] * 3


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", [
    "jeden Tag von dem 5. bis zu dem 10. Mai",
    "jeden Tag vom 5. bis zum 10. Mai",
])
def test_last_day_of_a_daily_range_is_in_it(text, hour):
    rule = extract_recurrence(text, "de", _anchor(hour)).recurrence
    assert rule.to_string() == "FREQ=DAILY;UNTIL=20260511T000000"


@pytest.mark.parametrize("text", [
    "an dem Tag", "an dem Tag, an dem wir uns trafen", "in dem Monat",
    "in dem Moment", "bis zu dem Tag", "bis zu dem Tisch", "von dem 5. Stock",
    "an dem 5. Tisch", "die Woche von dem Treffen",
])
def test_long_form_without_a_date(text):
    assert extract_timespan(text, "de", _anchor(9)) is None


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end", [
    ("morgen", 5, 6),
    ("denk an morgen", 5, 6),
    ("ruf mich an, morgen", 5, 6),
    ("von dem Buch morgen erzählen", 5, 6),
    ("der Ort, von dem morgen der Bus fährt", 5, 6),
    ("das Projekt, an dem ich morgen arbeite", 5, 6),
    ("das Haus, an dem Montag gebaut wird", 9, 10),
    ("an dem Freitag, an dem wir um 9 Uhr essen", 6, 7),
    ("das Projekt, an dem wir am Freitag arbeiten", 6, 7),
    ("die Woche von dem Treffen am Freitag", 6, 7),
])
def test_day_beside_the_long_form(text, start, end, hour):
    span = extract_timespan(text, "de", _anchor(hour)).span
    assert _times(span) == (datetime(2026, 3, start), datetime(2026, 3, end))
