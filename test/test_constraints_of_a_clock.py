"""Es "de" in "las doce de la noche" is the "of" of a clock, and opens a range only where the
clock is the start of its part of the day."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)


def _hours(span):
    return span.start_datetime, span.end_datetime


@pytest.mark.parametrize("text, start, end", [
    ("recuerda recogerme a las doce del mediodía del aeropuerto tengo una reunión a las tres"
     " de la tarde", datetime(2026, 6, 10, 12), datetime(2026, 6, 10, 12, 1)),
    ("cuales son mis citas para las doce de la tarde a cuatro de la tarde",
     datetime(2026, 6, 10, 12), datetime(2026, 6, 10, 16, 1)),
    ("cual es mi horario para las doce de la noche a cuatro de la tarde",
     datetime(2026, 6, 11), datetime(2026, 6, 11, 0, 1)),
    ("de las doce de la noche a las cuatro de la tarde",
     datetime(2026, 6, 11), datetime(2026, 6, 11, 16, 1)),
    ("esta noche de 9:30 a 1", datetime(2026, 6, 10, 21, 30), datetime(2026, 6, 11, 1, 1)),
    ("esta tarde de tres a cinco", datetime(2026, 6, 10, 15), datetime(2026, 6, 10, 17, 1)),
])
def test_the_of_of_a_clock(text, start, end):
    assert _hours(extract_timespan(text, "es", NOW).span) == (start, end)


@pytest.mark.parametrize("lang, text, first, last", [
    ("fr", "la réunion se tiendra cet après-midi de une heure à cinq heures", 13, 17),
    ("ro", "atelierul este în această după-amiază, de la ora patru până la ora șase", 16, 18),
])
def test_an_of_before_an_hour_opens_a_range(lang, text, first, last):
    assert _hours(extract_timespan(text, lang, NOW).span) == (
        datetime(2026, 6, 10, first), datetime(2026, 6, 10, last, 1))


@pytest.mark.parametrize("text", ["wo war ich die ersten fünfzehn tage diesen monat",
                                  "die ersten 15 tage dieses monats"])
def test_a_count_of_days_leaves_the_month(text):
    """Fifteen days are no 15th day, and the month of the sentence stays."""
    june = datetime(2026, 6, 1), datetime(2026, 7, 1)
    assert _hours(extract_timespan(text, "de", NOW).span) == june
    assert [_hours(mention.span) for mention in extract_timespans(text, "de", NOW)] == [june]
