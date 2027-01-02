"""A weekend or weekday class word before "until <Christmas word>" must not
let the date finder read the da/sv/nb word «jul» as the month July.
Anchor 2026-12-16: Christmas Day is 2026-12-25."""
from datetime import datetime

import pytest
from dateutil.rrule import rrulestr

from chronologia import extract_recurrence, occurrences

ANCHOR = datetime(2026, 12, 16, 10)
XMAS = "UNTIL=20261225T000000"


@pytest.mark.parametrize("lang, text, rule", [
    ("da", "hver weekend til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU"),
    ("da", "hver weekend indtil jul", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU"),
    ("da", "hver hverdag til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=MO,TU,WE,TH,FR"),
    ("sv", "varje helg till jul", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU"),
    ("nb", "hver helg til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU"),
])
def test_class_word_until_christmas(lang, text, rule):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is not None, text
    assert found[0].to_string() == rule
    assert found[1] == ""


@pytest.mark.parametrize("year, last", [
    (2026, datetime(2026, 12, 20, 9)),  # Christmas is a Friday.
    (2027, datetime(2027, 12, 25, 9)),  # Christmas is a Saturday.
])
def test_weekend_clock_on_the_last_day(year, last):
    start = datetime(year, 12, 16, 10)
    rule, rest = extract_recurrence("hver weekend kl 9 til jul", "da", start)
    assert rest == ""
    assert rule.to_string() == f"FREQ=WEEKLY;UNTIL={year}1225T090000;BYDAY=SA,SU;BYHOUR=9"
    exported = list(rrulestr(rule.to_string(), dtstart=start))
    assert exported[-1] == last
    assert [span.start for span in occurrences(rule, start)] == exported


@pytest.mark.parametrize("lang, text, rule, rest", [
    ("da", "hver weekend", "FREQ=WEEKLY;BYDAY=SA,SU", ""),
    ("da", "hver weekend kl 9", "FREQ=WEEKLY;BYDAY=SA,SU;BYHOUR=9", ""),
    ("da", "hver weekend kl 9 til jul", "FREQ=WEEKLY;UNTIL=20261225T090000;BYDAY=SA,SU;BYHOUR=9", ""),
    ("da", "hver weekend til nytår", "FREQ=WEEKLY;UNTIL=20270101T000000;BYDAY=SA,SU", ""),
    ("da", "hver mandag til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=MO", ""),
    ("da", "hver lørdag til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=SA", ""),
    ("da", "hver mandag og tirsdag til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=MO,TU", ""),
    ("da", "hver dag til jul", f"FREQ=DAILY;{XMAS}", ""),
    ("da", "hver uge til jul", f"FREQ=WEEKLY;{XMAS}", ""),
    ("da", "hver måned til jul", f"FREQ=MONTHLY;{XMAS}", ""),
    ("da", "hver dag i juli", "FREQ=DAILY;BYMONTH=7", ""),
    ("da", "hver mandag i juli", "FREQ=WEEKLY;BYMONTH=7;BYDAY=MO", ""),
    ("sv", "varje helg", "FREQ=WEEKLY;BYDAY=SA,SU", ""),
    ("sv", "varje måndag till jul", f"FREQ=WEEKLY;{XMAS};BYDAY=MO", ""),
    ("nb", "hver helg", "FREQ=WEEKLY;BYDAY=SA,SU", ""),
    ("nb", "hver mandag til jul", f"FREQ=WEEKLY;{XMAS};BYDAY=MO", ""),
    ("en", "every weekend until christmas", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU", ""),
    ("en", "every Monday until Christmas", f"FREQ=WEEKLY;{XMAS};BYDAY=MO", ""),
    ("de", "jedes Wochenende bis Weihnachten", f"FREQ=WEEKLY;{XMAS};BYDAY=SA,SU", ""),
])
def test_other_readings_unchanged(lang, text, rule, rest):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is not None, text
    assert found[0].to_string() == rule
    assert found[1] == rest
