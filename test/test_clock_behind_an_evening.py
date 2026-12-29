"""A day with its part of the day, and a clock behind them that no rule joins:
"tomorrow evening dinner, 7:30 is too early" is tomorrow evening.

"now" is Wednesday 4 March 2026, 9:00.  Each value is worked out by hand from
the hours of the part of the day in the language: the English evening is 18:00
to 21:00, the German one 18:00 to 24:00."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

NOW = datetime(2026, 3, 4, 9)


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "tomorrow evening dinner, 7:30 is too early", (5, 18, 0), (5, 21, 0)),
    ("en", "tomorrow afternoon we meet, not at 9", (5, 12, 0), (5, 18, 0)),
    ("en", "every monday evening at 8 and at 10", (9, 18, 0), (9, 21, 0)),
    ("en", "call me at 9 not tomorrow evening", (4, 9, 0), (4, 9, 1)),
    ("de", "morgen Abend Essen, 7:30 ist zu früh", (5, 18, 0), (6, 0, 0)),
    ("nl", "morgen avond eten, 7:30 is te vroeg", (5, 18, 0), (6, 0, 0)),
    ("fr", "demain soir dîner, 7h30 est trop tôt", (5, 18, 0), (6, 0, 0)),
    ("pl", "w piątek wieczorem pracuję od wpół do ósmej", (6, 18, 0), (6, 21, 0)),
])
def test_the_part_of_the_day_stays(lang, text, start, end):
    span = extract_timespan(text, lang, NOW).span
    assert tuple((at.day, at.hour, at.minute)
                 for at in (span.start_datetime, span.end_datetime)) == (start, end)
