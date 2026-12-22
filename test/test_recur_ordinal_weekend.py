"""An ordinal before a weekend word names one weekend a month. No RRULE says
that exactly (a month that starts on a Sunday has a one-day first weekend,
and its first Saturday falls on the 7th), so the extractor returns None."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2026, 12, 16, 10)
WEEKEND = "FREQ=WEEKLY;BYDAY=SA,SU"


@pytest.mark.parametrize("lang, text", [
    ("en", "every first weekend of the month"),
    ("en", "every second weekend of the month"),
    ("en", "every last weekend of the month"),
    ("pt", "todo primeiro fim de semana do mês"),
    ("de", "jedes erste Wochenende im Monat"),
    ("es", "cada primer fin de semana del mes"),
    ("fr", "chaque premier week-end du mois"),
    ("da", "hver første weekend i måneden"),
    ("sv", "varje första helg i månaden"),
    ("nb", "hver første helg i måneden"),
    ("nl", "elk eerste weekend van de maand"),
])
def test_ordinal_weekend_of_month_is_declined(lang, text):
    assert extract_recurrence(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang, text, rule", [
    ("en", "every weekend", WEEKEND),
    ("en", "every weekend at 9", WEEKEND + ";BYHOUR=9"),
    ("en", "on weekends", WEEKEND),
    ("en", "every other weekend", "FREQ=WEEKLY;INTERVAL=2;BYDAY=SA,SU"),
    ("pt", "todos os fins de semana", WEEKEND),
    ("de", "jedes Wochenende", WEEKEND),
    ("es", "todos los fines de semana", WEEKEND),
    ("fr", "tous les week-ends", WEEKEND),
    ("da", "hver weekend", WEEKEND),
    ("sv", "varje helg", WEEKEND),
    ("nb", "hver helg", WEEKEND),
    ("nl", "elk weekend", WEEKEND),
    ("en", "every first Monday of the month", "FREQ=MONTHLY;BYDAY=1MO"),
    ("en", "every last Friday of the month", "FREQ=MONTHLY;BYDAY=-1FR"),
    ("de", "jeden ersten Montag im Monat", "FREQ=MONTHLY;BYDAY=1MO"),
])
def test_other_readings_unchanged(lang, text, rule):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is not None, text
    assert found[0].to_string() == rule
    assert found[1] == ""
