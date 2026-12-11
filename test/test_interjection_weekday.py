"""es «¡Miércoles!» at the head of an exclamation is the minced oath for
«¡mierda!», not Wednesday (#1848).

Anchor: Tuesday 2017-06-27 13:04.  The next Wednesday is 2017-06-28, the
next Friday is 2017-06-30.  Gold values are computed by hand.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
REFUSE = frozenset(Reason)


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=REFUSE)
    return got and got.span.start.isoformat()[:16]


def xf(text, lang):
    return pytest.param(text, lang, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError,
        reason="#1871: interjection outside the «¡Miércoles, se me …» shape"))


INTERJECTIONS = [
    ("¡Miércoles, se me regó el tinto encima del teclado del computador nuevo!", "es-CO"),
    ("¡Miércoles, se me olvidaron las llaves en casa!", "es"),
    ("Grité: ¡miércoles, se me rompió la pantalla!", "es"),
    xf("¡Miércoles, se te cayó el helado!", "es-MX"),
    xf("¡Miércoles, se nos fue el bus!", "es-AR"),
    xf("¡Miércoles, qué susto me diste!", "es-MX"),
    xf("¡Miércoles, me caí de la bici!", "es-AR"),
    xf("¡Miércoles, qué día!", "es"),
    xf("¡Miércoles! Se me olvidó la cartera.", "es"),
    xf("¡Ay, miércoles! Otra vez se fue la luz.", "es"),
    xf("¡Ay, miércoles, perdí el bus!", "es-CO"),
]

# Accepted limit of the «se me» cue (#1871): these name Wednesday.
LOST_DATES = [
    ("¡Miércoles, se me casa la hija!", "es", "2017-06-28"),
    ("¡Miércoles, se me viene el examen!", "es", "2017-06-28"),
]

# A gold of 10 characters checks the date only.
WEEKDAYS = [
    ("¡El miércoles nos vemos!", "es", "2017-06-28T00:00"),
    ("¡Miércoles por la tarde, no lo olvides!", "es", "2017-06-28T12:00"),
    ("Miércoles, 5 de julio", "es", "2017-07-05T00:00"),
    ("¡Miércoles, 5 de julio!", "es", "2017-07-05T00:00"),
    ("Miércoles: reunión a las 10", "es", "2017-06-28T10:00"),
    ("¡Miércoles, a las diez en la oficina!", "es", "2017-06-28T10:00"),
    ("¿Miércoles o jueves?", "es", "2017-06-28T00:00"),
    ("Lunes: piscina. Miércoles: inglés. Viernes: guitarra.", "es", "2017-07-03T00:00"),
    ("¡Miércoles!", "es", "2017-06-28T00:00"),
    ("¿Cuándo? ¡Miércoles!", "es", "2017-06-28T00:00"),
    ("¡Sí, miércoles!", "es", "2017-06-28T00:00"),
    ("¡Miércoles! Hay reunión a las diez", "es", "2017-06-28"),
    ("¡Miércoles, nos vemos!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, nos vemos!", "es-ES", "2017-06-28T00:00"),
    ("¡Miércoles, reunión!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, temprano!", "es", "2017-06-28"),
    ("¡Miércoles!, nos vemos", "es", "2017-06-28T00:00"),
    ("¡Miércoles... nos vemos!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, por fin!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, se juega el partido!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, se te espera a las diez!", "es", "2017-06-28T10:00"),
    ("¡Miércoles, se les entrega el premio!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, se os espera!", "es-ES", "2017-06-28T00:00"),
    ("¡Miércoles, se abre la tienda!", "es-ES", "2017-06-28T00:00"),
    ("¡Miércoles, se celebra la fiesta!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, me toca a mí!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, me caso!", "es-ES", "2017-06-28T00:00"),
    ("¡Miércoles, qué bien, hay mercado!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, al fin!", "es", "2017-06-28T00:00"),
    ("¡Miércoles y jueves libres!", "es", "2017-06-28T00:00"),
    ("¡Miércoles, jueves y viernes sin clase!", "es", "2017-06-28T00:00"),
    ("Nos vemos el miércoles, ¿vale?", "es", "2017-06-28T00:00"),
    ("¡Feliz miércoles a todos!", "es", "2017-06-28T00:00"),
    ("¡Viernes, por fin!", "es", "2017-06-30T00:00"),
    ("Wednesday, we meet at the cafe.", "en", "2017-06-28T00:00"),
    ("Quarta, às 10", "pt", "2017-06-28T10:00"),
    ("Quarta, encontramo-nos no café.", "pt", "2017-06-28T00:00"),
]


@pytest.mark.parametrize("text, lang", INTERJECTIONS)
def test_interjection_names_no_date(text, lang):
    assert read(text, lang) is None


@pytest.mark.parametrize("text, lang, start", WEEKDAYS)
def test_weekday_keeps_its_date(text, lang, start):
    got = read(text, lang)
    assert got is not None and got[:len(start)] == start


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1871: «se me» cue also takes a date announcement")
@pytest.mark.parametrize("text, lang, start", LOST_DATES)
def test_se_me_announcement_keeps_its_date(text, lang, start):
    got = read(text, lang)
    assert got is not None and got[:len(start)] == start
