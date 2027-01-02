"""Days, lengths and amounts in words, from the table of issue #2134."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)


@pytest.mark.parametrize("text,day,rest", [
    ("ceturtajā maijā", (2027, 5, 4), ""),
    ("decembrī divdesmit ceturtajā", (2026, 12, 24), ""),
    ("piektajā maijā vakarā", (2027, 5, 5), ""),
    ("divdesmit pirmajā gadsimtā", (2000, 1, 1), ""),
    ("pirms simtu gadiem", (1926, 11, 22), ""),
    ("samaksāju divus tūkstošus eiro 5. martā", (2027, 3, 5),
     "samaksāju divus tūkstošus eiro"),
    ("es samaksāju divus tūkstošus vakar", (2026, 11, 21),
     "es samaksāju divus tūkstošus"),
    ("divi tūkstoši pieci simti vakar", (2026, 11, 21),
     "divi tūkstoši pieci simti"),
])
def test_days_and_amounts(text, day, rest):
    got, left = extract_timespan(text, "lv", ANCHOR)
    assert (got.start.year, got.start.month, got.start.day) == day
    assert left == rest


def test_one_and_a_half():
    assert extract_duration("pusotra stunda", "lv")[0] == timedelta(minutes=90)
    got = extract_timespan("pirms pusotras stundas", "lv", ANCHOR).span
    assert got.start.hour == 7 and got.start.minute == 30
