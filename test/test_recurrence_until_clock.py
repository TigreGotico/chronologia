"""RFC 5545 section 3.3.10 bounds the last occurrence inclusively (#2029)."""
from datetime import datetime

import pytest
from dateutil.rrule import rrulestr

from chronologia import extract_recurrence, occurrences
from chronologia.astrodate import AstroDate
from chronologia.recurrence import parse_rrule


@pytest.mark.parametrize("text, last", [
    # 26 June 2026 is a Friday. The previous Friday is the 19th.
    ("every friday at 9 until june 26", datetime(2026, 6, 26, 9)),
    ("daily at 9:30 until january 5", datetime(2026, 1, 5, 9, 30)),
    ("daily at 9am and 5pm until january 5", datetime(2026, 1, 5, 17)),
    ("daily at 9 until january 5 at midnight", datetime(2026, 1, 4, 9)),
    ("daily at 9 until january 5 at 8 am", datetime(2026, 1, 4, 9)),
    ("every friday until june 26", datetime(2026, 6, 26)),
    ("daily at 9 until before january 5", datetime(2026, 1, 4, 9)),
    ("every friday at 9 until before june 26", datetime(2026, 6, 19, 9)),
])
def test_last_occurrence_survives_export(text, last):
    start = datetime(2026, 1, 1)
    rule, remainder = extract_recurrence(text, "en", start)
    assert remainder == ""
    exported = list(rrulestr(rule.to_string(), dtstart=start))
    assert exported[-1] == last
    assert [span.start for span in occurrences(rule, start)] == exported


def test_midnight_cutoff_excludes_a_later_clock():
    rule = parse_rrule("FREQ=WEEKLY;UNTIL=20260626T000000;BYDAY=FR;BYHOUR=9")
    dates = list(occurrences(rule, AstroDate(2026, 6, 15)))
    assert [span.start for span in dates] == [AstroDate(2026, 6, 19, 9)]


def test_call_cutoff_compares_each_clock_including_the_exact_minute():
    rule = parse_rrule("FREQ=DAILY;BYHOUR=9,17;BYMINUTE=15,45")
    dates = list(occurrences(rule, AstroDate(2026, 1, 1, 17),
                             until=AstroDate(2026, 1, 2, 9, 15)))
    assert [s.start for s in dates if s.start.day == 2] == [
        AstroDate(2026, 1, 2, 9, 15)]
