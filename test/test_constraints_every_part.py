"""A rule whose "every" part of the day and whose clock both name the half: "every evening at 8 pm"."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

NOW = datetime(2026, 6, 10, 14)


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "every evening at 8 pm take the pill", 20),
    ("en", "every night at 2 am", 2),
    ("de", "jeden Abend um 8 Uhr abends", 20),
    ("nl", "elke avond om 8 uur 's avonds", 20),
    ("nl", "elke ochtend om vijf uur 'smorgens", 5),
    ("es", "cada noche a las 9 de la noche", 21),
    ("pt", "todas as noites às 9 da noite", 21),
    ("fr", "chaque matin à 7 heures du matin", 7),
    ("it", "ogni sera alle 8 di sera", 20),
])
def test_the_rule_has_the_hour(lang, text, hour):
    rule = extract_recurrence(text, lang, NOW).recurrence
    assert rule.to_string() == f"FREQ=DAILY;BYHOUR={hour}"


@pytest.mark.parametrize("lang, text", [
    ("en", "every morning at 5 pm"),
    ("es", "cada noche a las 5 de la tarde"),
])
def test_a_clock_outside_the_part_gives_no_rule(lang, text):
    assert extract_recurrence(text, lang, NOW) is None
