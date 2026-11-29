""""jornada de 8h" is a length: an eight-hour working day, not 08:00.

"jornada de N h" names how long the working day lasts (RAE, DLE,
"jornada", "jornada laboral").  The day word beside it keeps its whole
day.  Gold is calendar arithmetic on the anchor, Monday 2026-01-05 12:00:
"mañana" is 2026-01-06 and "el lunes" the anchor day.  Trap rows keep a
real clock ("a las 8h", "8h" right after the day) at that hour.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 1, 5, 12)
TOMORROW = datetime(2026, 1, 6)


@pytest.mark.parametrize("lang", ["es", "es-ES", "es-CO"])
@pytest.mark.parametrize("text,day", [
    ("mañana jornada de 8h, gracias", TOMORROW),
    ("mañana jornada de 6h", TOMORROW),
    ("el lunes jornada de 8h", datetime(2026, 1, 5)),
])
def test_jornada_length_keeps_whole_day(text, day, lang):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None
    assert (r.span.start, r.span.end) == (
        AstroDate.from_datetime(day), AstroDate.from_datetime(day + timedelta(days=1)))


@pytest.mark.parametrize("lang", ["es", "es-ES", "es-CO"])
@pytest.mark.parametrize("text,hour", [
    ("mañana a las 8h", 8),
    ("mañana 8h", 8),
    ("mañana a las 9", 9),
])
def test_trap_clock_after_day_stays_clock(text, hour, lang):
    r = extract_timespan(text, lang, ANCHOR)
    assert r.span.start == AstroDate.from_datetime(TOMORROW.replace(hour=hour))


@pytest.mark.parametrize("lang,text,hour", [
    ("es", "mañana reunión a las 8h", 8),
    ("es", "mañana reunión de las 8", 8),
    ("es", "mañana sesión de 10h", 10),
    ("es", "mañana reunión de 8h", 8),
    ("es", "mañana jornada a las 8h", 8),
    ("pt", "amanhã reunião das 8h", 8),
])
def test_cue_noun_then_clock_joins_the_day(lang, text, hour):
    r = extract_timespan(text, lang, ANCHOR)
    assert r.span.start == AstroDate.from_datetime(TOMORROW.replace(hour=hour))


@pytest.mark.parametrize("lang,text", [
    ("es", "mañana jornada de 8 horas"),
    ("pt", "amanhã turno de 8h"),
    ("pt", "amanhã jornada de 8h"),
    ("gl", "mañá xornada de 8 horas"),
])
def test_length_noun_keeps_whole_day(lang, text):
    r = extract_timespan(text, lang, ANCHOR)
    assert (r.span.start, r.span.end) == (
        AstroDate.from_datetime(TOMORROW),
        AstroDate.from_datetime(TOMORROW + timedelta(days=1)))
