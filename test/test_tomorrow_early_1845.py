"""A day word with an early word or a day part right after it reads that
day's morning band, also when a later clause names another day part (#1845).

Anchor Tuesday 2017-06-27 13:04.  Morning bands: CLDR 47 day periods, da
[05:00, 10:00), es [06:00, 12:00).
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def span(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=frozenset(Reason))
    return got and (got.span.start.isoformat(), got.span.end.isoformat())


def day(d):
    return f"2017-{d}T00:00:00"


def band(d, lo, hi):
    return f"2017-{d}T{lo:02d}:00:00", f"2017-{d}T{hi:02d}:00:00"


DA_TOMORROW_MORNING = band("06-28", 5, 10)
ES_TOMORROW_MORNING = band("06-28", 6, 12)
TOMORROW = (day("06-28"), day("06-29"))

CHANGED = [
    ("da", "i morgen tidlig, så jeg går i seng i aften.", DA_TOMORROW_MORNING),
    ("da", "Vi tager af sted i morgen tidlig, og i aften pakker vi.", DA_TOMORROW_MORNING),
    ("da", "I morgen tidlig. Jeg går i seng i aften.", DA_TOMORROW_MORNING),
    # "i aften" is the evening of today: two times, and the first one is read
    ("da", "i morgen tidlig og i aften", DA_TOMORROW_MORNING),
    ("da", "i morgen tidlig eller i aften", DA_TOMORROW_MORNING),
    ("da", "i morgen om morgenen, så jeg går i seng i aften.", DA_TOMORROW_MORNING),
    ("da", "på fredag om morgenen, men i aften spiser vi ude.", band("06-30", 5, 10)),
    ("es", "Mañana temprano salimos para Bogotá.", ES_TOMORROW_MORNING),
    ("es", "Nos vemos mañana temprano en la oficina.", ES_TOMORROW_MORNING),
    ("es", "El lunes temprano tengo cita con el médico.", band("07-03", 6, 12)),
    ("es", "Mañana temprano, antes de que abran la tienda.", ES_TOMORROW_MORNING),
    ("es-CO", "Mañana temprano paso por usted, mijo.", ES_TOMORROW_MORNING),
    ("es", "pasado mañana temprano viajo", band("06-29", 6, 12)),
    ("es", "Mañana por la mañana, y esta tarde descanso.", ES_TOMORROW_MORNING),
    ("es", "MAÑANA TEMPRANO", ES_TOMORROW_MORNING),
    # the early word wins over a day part in a later clause
    ("es", "Mañana temprano. Por la tarde descanso.", ES_TOMORROW_MORNING),
    ("es", "mañana temprano, por la tarde descanso", ES_TOMORROW_MORNING),
    ("es", "mañana, temprano.", ES_TOMORROW_MORNING),
    # a break after the day: "cedo ou tarde" is "sooner or later"
    ("gl", "mañá, cedo ou tarde", TOMORROW),
]

UNCHANGED = [
    ("da", "i morgen", TOMORROW),
    ("da", "i morgen tidlig", DA_TOMORROW_MORNING),
    ("da", "Jeg kom for tidligt hjem.", None),
    ("da", "Han står tidligt op hver dag.", None),
    ("da", "Det er for tidligt at sige.", None),
    ("da", "i morgen tidlig klokken syv", ("2017-06-28T07:00:00", "2017-06-28T07:01:00")),
    ("da", "i aften", ("2017-06-27T18:00:00", day("06-28"))),
    ("da", "i morgen aften, så jeg går tidligt i seng.", ("2017-06-28T18:00:00", day("06-29"))),
    ("da", "i morgen om morgenen og om aftenen", TOMORROW),
    ("da", "i går aftes var jeg træt, så i morgen tidlig sover jeg længe.", ("2017-06-26T18:00:00", day("06-27"))),
    ("es", "temprano", None),
    ("es", "Llegué temprano al trabajo.", None),
    ("es", "Es muy temprano para decidir.", None),
    ("es", "Se levanta temprano todos los días.", None),
    ("es", "mañana", TOMORROW),
    ("es", "mañana temprano a las 7", ("2017-06-28T07:00:00", "2017-06-28T07:01:00")),
    ("es", "mañana por la mañana", ES_TOMORROW_MORNING),
    ("es", "esta mañana temprano fui al mercado", band("06-27", 6, 12)),
    ("es", "mañana por la mañana y por la tarde", TOMORROW),
    ("es", "la fiesta de mañana empieza temprano", TOMORROW),
    ("es", "mañana, temprano o tarde, lo sabremos", TOMORROW),
    # a day part in the same clause is an alternative or an addition
    ("es", "mañana temprano o esta noche", TOMORROW),
    ("es", "mañana temprano y por la tarde", TOMORROW),
    ("da", "i morgen tidlig, om eftermiddagen hviler jeg", DA_TOMORROW_MORNING),
    ("gl", "mañá, cedo", band("06-28", 6, 12)),
]


@pytest.mark.parametrize("lang, text, expected", CHANGED)
def test_day_part_kept(lang, text, expected):
    assert span(text, lang) == expected


@pytest.mark.parametrize("lang, text, expected", UNCHANGED)
def test_reading_unchanged(lang, text, expected):
    assert span(text, lang) == expected
