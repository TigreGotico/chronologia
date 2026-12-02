"""es "de mañana": a verb owner keeps the morning band, a possessive owner
reads tomorrow (issue #1520).

Sources: Diccionario Vox «mañana», sense 5 "de mañana loc. adv. Al amanecer,
en las primeras horas del día" and sense 7 "muy de mañana loc. adv."
(Papers/Languages/Iberian/Spanish/vox_diccionarios-com_manana.html), and the
native es-CO answer at
https://github.com/TigreGotico/chronologia/issues/1520#issuecomment-7253392026:
verb + "de mañana" is the morning, "mis citas de mañana" is tomorrow's, like
"las citas de mañana", and "de la mañana" is always the morning band.

Anchor Sunday 2026-11-22 09:00.  The es band is [06:00, 12:00), so the
morning band is 2026-11-22 06:00 to 12:00; tomorrow is 2026-11-23.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)
MORNING = (ANCHOR.replace(hour=6), ANCHOR.replace(hour=12))
TOMORROW = (ANCHOR.replace(hour=0) + timedelta(days=1),
            ANCHOR.replace(hour=0) + timedelta(days=2))


def _span(text, lang="es"):
    s = extract_timespan(text, lang, anchor=ANCHOR).span
    return (datetime(s.start.year, s.start.month, s.start.day, s.start.hour),
            datetime(s.end.year, s.end.month, s.end.day, s.end.hour))


@pytest.mark.parametrize("text, lang", [
    ("Salimos de mañana", "es"),
    ("Llegaron de mañana", "es"),
    ("Trabaja de mañana y estudia de tarde", "es"),
    ("Madrugamos de mañana para ir al monte", "es"),
    ("Despiértame de mañana", "es"),
    ("Llámame de mañana", "es"),
    ("Sal de mañana", "es"),
    ("Salimos de mañana", "es-CO"),
    ("Llegaron de mañana", "es-CO"),
])
def test_verb_de_manana_is_the_morning(text, lang):
    assert _span(text, lang) == MORNING


@pytest.mark.parametrize("text", [
    "mis citas de mañana",
    "tus alarmas de mañana",
    "las citas de mañana",
])
def test_possessive_owner_reads_tomorrow(text):
    assert _span(text) == TOMORROW


@pytest.mark.xfail(strict=True, reason="#1520 item 3: 'los lunes' alone wins "
                   "the span; the habitual day-part is not joined")
def test_habitual_weekday_de_manana_is_a_morning_band():
    start, end = _span("los lunes trabajo de mañana")
    assert (start.hour, end.hour) == (6, 12)
