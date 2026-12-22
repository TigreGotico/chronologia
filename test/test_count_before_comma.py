"""A count before a comma is not a clock.

A day and a later "8h" or "a la 2" read as a clock once a day could time a
clock later in its clause.  "8h" without an "at" word counts hours, and the
singular "a la" times the hour one only.  Gold is calendar arithmetic on the
anchor, Monday 2026-01-05 06:00: "mañana" is Tuesday 2026-01-06.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 1, 5, 6, 0)
TOMORROW = datetime(2026, 1, 6)


@pytest.mark.parametrize("lang, text", [
    ("es", "mañana trabajo 8h, gracias"),
    ("es", "mañana cambia a la 2, gracias"),
    ("es", "mañana pon la tele a la 5, gracias"),
    ("ca", "demà treballo 8h, gràcies"),
    ("gl", "mañá traballo 8h, grazas"),
])
def test_the_count_stays_a_count(lang, text):
    assert extract_timespan(text, lang, ANCHOR).span.start.datetime() == TOMORROW


@pytest.mark.parametrize("lang, text, expected", [
    ("es", "mañana a las 8, gracias", datetime(2026, 1, 6, 8, 0)),
    ("es", "quedamos mañana a las 5, vale", datetime(2026, 1, 6, 5, 0)),
    ("es", "mañana llamo a las 5, vale", datetime(2026, 1, 6, 5, 0)),
    ("es", "mañana trabajo a las 8h, gracias", datetime(2026, 1, 6, 8, 0)),
    ("es", "mañana trabajo 8:00, gracias", datetime(2026, 1, 6, 8, 0)),
    ("es", "mañana a las 8:30, gracias", datetime(2026, 1, 6, 8, 30)),
    ("es", "esta noche cenamos a las 9, vale", datetime(2026, 1, 5, 21, 0)),
    ("ca", "demà a les 8, gràcies", datetime(2026, 1, 6, 8, 0)),
    ("gl", "mañá ás 8, grazas", datetime(2026, 1, 6, 8, 0)),
    ("gl", "mañá quedamos ás 5, vale", datetime(2026, 1, 6, 5, 0)),
    ("pt", "amanhã às 8h, obrigado", datetime(2026, 1, 6, 8, 0)),
    ("pt", "amanhã chego às 8:30, obrigado", datetime(2026, 1, 6, 8, 30)),
    ("fr", "ce soir on se retrouve à 21h, merci", datetime(2026, 1, 5, 21, 0)),
    ("fr", "ce soir on se retrouve à 21 heures, merci",
     datetime(2026, 1, 5, 21, 0)),
    ("es", "mañana a las 5 de la tarde, gracias", datetime(2026, 1, 6, 17, 0)),
])
def test_a_real_clock_stays_a_clock(lang, text, expected):
    assert extract_timespan(text, lang, ANCHOR).span.start.datetime() == expected
