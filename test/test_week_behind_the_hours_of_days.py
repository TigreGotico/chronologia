"""A range of days with its hours and a week word behind them: "from monday to
friday from 9 to 5 next week".

The week after Monday 1 June 2026 is 8 to 14 June, so its Monday to Friday is
8 June to the end of 12 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NEXT_MONDAY_TO_FRIDAY = datetime(2026, 6, 8), datetime(2026, 6, 13)

TEXTS = [
    ("en", "from monday to friday from 9 to 5 next week"),
    ("en", "from monday to friday from nine to five next week"),
    ("de", "von montag bis freitag von 9 bis 17 uhr nächste woche"),
    ("es", "de lunes a viernes de 9 a 5 la próxima semana"),
    ("fr", "du lundi au vendredi de 9h à 17h la semaine prochaine"),
    ("pt", "de segunda a sexta das 9 às 17 na próxima semana"),
    ("it", "da lunedì a venerdì dalle 9 alle 17 la prossima settimana"),
    ("nl", "van maandag tot vrijdag van 9 tot 17 uur volgende week"),
]


def _days(got):
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("lang,text", TEXTS)
def test_the_days_are_in_the_next_week(lang, text):
    # on the Tuesday, the next Monday to Friday is in that week also
    got = extract_timespan(text, lang, datetime(2026, 6, 2, 14, 30))
    assert _days(got) == NEXT_MONDAY_TO_FRIDAY


@pytest.mark.xfail(strict=True, reason="#2253")
@pytest.mark.parametrize("lang,text", TEXTS)
def test_the_week_word_moves_the_days(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _days(got) == NEXT_MONDAY_TO_FRIDAY


@pytest.mark.parametrize("lang,ranges,tails", [
    ("en", ["from {} to {}", "between {} and {}", "{} to {}"],
     ["next week", "tomorrow", "2027", "in the evening"]),
    ("de", ["von {} bis {}", "zwischen {} und {}"],
     ["nächste woche", "morgen", "2027", "abends"]),
    ("es", ["de {} a {}", "entre {} y {}"],
     ["la próxima semana", "mañana", "2027", "de la tarde"]),
    ("fr", ["de {} à {}", "entre {} et {}"],
     ["la semaine prochaine", "demain", "2027", "du soir"]),
    ("pt", ["de {} a {}", "entre {} e {}"],
     ["na próxima semana", "amanhã", "2027", "da tarde"]),
    ("it", ["da {} a {}", "tra {} e {}"],
     ["la prossima settimana", "domani", "2027", "di sera"]),
    ("nl", ["van {} tot {}", "tussen {} en {}"],
     ["volgende week", "morgen", "2027", "'s avonds"]),
])
def test_a_word_behind_two_ranges_raises_nothing(lang, ranges, tails):
    """The word behind the second range is lent to an end of the first."""
    days = {"en": "monday friday", "de": "montag freitag",
            "es": "lunes viernes", "fr": "lundi vendredi",
            "pt": "segunda sexta", "it": "lunedì venerdì",
            "nl": "maandag vrijdag"}[lang].split()
    numbers = [("9", "5"), ("20", "9"), ("5", "9")]
    for days_in in ranges:
        for hours_in in ranges:
            for pair in numbers:
                for tail in tails:
                    text = " ".join([days_in.format(*days),
                                     hours_in.format(*pair), tail])
                    extract_timespan(text, lang, datetime(2026, 6, 1, 9))
                    extract_timespans(text, lang, datetime(2026, 6, 1, 9))
