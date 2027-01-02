"""The list of every time in a text agrees with the reader of one time."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)      # a Wednesday
FRIDAY = datetime(2026, 6, 12)


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "block my calendar from noon to 2 pm on friday", FRIDAY.replace(hour=12), FRIDAY.replace(hour=14, minute=1)),
    ("fr", "réunion de midi à 14h vendredi", FRIDAY.replace(hour=12), FRIDAY.replace(hour=14, minute=1)),
    ("pt", "reunião do meio-dia às 14h na sexta", FRIDAY.replace(hour=12), FRIDAY.replace(hour=14, minute=1)),
    ("de", "von Mitternacht bis 6 Uhr am Freitag", FRIDAY, FRIDAY.replace(hour=6, minute=1)),
    ("nl", "van middernacht tot 6 uur op vrijdag", FRIDAY, FRIDAY.replace(hour=6, minute=1)),
    ("sv", "från midnatt till 6 på fredag", FRIDAY, FRIDAY.replace(hour=6, minute=1)),
    ("nl", "vergadering vrijdag om 10 uur voor 2 uur", FRIDAY.replace(hour=10), FRIDAY.replace(hour=12)),
    ("de", "jede nacht um 23 uhr bis dezember", datetime(2026, 6, 10, 23), datetime(2027, 1, 1)),
    ("nl", "elke nacht om 23 uur tot december", datetime(2026, 6, 10, 23), datetime(2027, 1, 1)),
    ("sv", "varje natt klockan 23 till december", datetime(2026, 6, 10, 23), datetime(2027, 1, 1)),
    ("da", "hver nat klokken 23 indtil december", datetime(2026, 6, 10, 23), datetime(2027, 1, 1)),
])
def test_the_list_has_one_time_with_its_end(lang, text, start, end):
    got = [(mention.span.start, mention.span.end) for mention in extract_timespans(text, lang, NOW)]
    assert got == [(start, end)]
    assert extract_timespan(text, lang, NOW).span.start == start


def test_ten_o_clock_for_hours_counts_nothing_back():
    got = extract_timespans("vergadering om 14 uur voor 3 uur", "nl", NOW)
    assert [mention.span.start for mention in got] == [datetime(2026, 6, 10, 14)]


def test_a_count_in_front_of_a_clock_still_counts():
    got = extract_timespans("twee uur voor 14 uur", "nl", NOW)
    assert [mention.span.start.hour for mention in got] == [12]


def test_the_second_clock_of_a_rule_has_no_day_of_a_topic():
    text = "remind me every day at 7:15 and at 20:30 about the tuesday meeting"
    got = [mention.span.start for mention in extract_timespans(text, "en", datetime(2026, 3, 4, 10))]
    assert got[1:] == [datetime(2026, 3, 4, 20, 30), datetime(2026, 3, 10)]
