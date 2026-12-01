"""A day that opens a clause joins only a clock marked as a time of day.

"morgen wacht ik 3 uur" counts hours, and "on Monday I said it was 3
o'clock" reports a time in another clause: both keep the day alone.  Gold is
calendar arithmetic on the anchor, Monday 2026-11-30 10:00.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

MONDAY = datetime(2026, 11, 30, 10, 0)


@pytest.mark.parametrize("lang, text, day", [
    ("nl", "morgen wacht ik 3 uur", 1),
    ("en", "on Monday I said it was 3 o'clock", 30),
    ("de", "Am Montag sagte er, es sei 3 Uhr", 30),
    ("en", "on Monday he said that at 3 o'clock he left", 30),
    ("nl", "maandag zei hij dat hij om 3 uur vertrok", 30),
])
def test_the_day_stays_alone(lang, text, day):
    got = extract_timespan(text, lang, MONDAY).span.start
    assert (got.day, got.hour, got.minute) == (day, 0, 0)
