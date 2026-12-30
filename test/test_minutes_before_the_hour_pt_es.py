"""Portuguese and Spanish "ten to seven" with no article: "dez para sete",
"diez para siete".

Anchor Monday 2026-06-01 09:00.  The values are clock arithmetic: ten minutes
before seven is 06:50, or 18:50 in the evening.  A range ends with the minute
that it names.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan

ANCHOR = datetime(2026, 6, 1, 9)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start.datetime(), got.remainder


@pytest.mark.parametrize("lang, text, day, clock, remainder", [
    ("pt", "me acorda amanhã às dez para sete", 2, (6, 50), "me acorda"),
    ("pt", "dez para sete", 1, (18, 50), ""),
    ("pt", "dez para sete da manhã", 2, (6, 50), ""),
    ("pt", "às dez para sete da tarde", 1, (18, 50), ""),
    ("pt", "às dez para sete da noite", 1, (18, 50), ""),
    ("pt", "sexta às dez para sete", 5, (6, 50), ""),
    ("pt", "faltam dez para sete", 1, (18, 50), "faltam"),
    ("pt", "10 para 7", 1, (18, 50), ""),
    ("pt", "amanhã às 10 para 7", 2, (6, 50), ""),
    ("pt", "às quinze para oito", 1, (19, 45), ""),
    ("pt", "cinco para uma", 1, (12, 55), ""),
    ("pt", "às dez para duas", 1, (13, 50), ""),
    ("es", "diez para siete", 1, (18, 50), ""),
    ("es", "diez para siete de la mañana", 2, (6, 50), ""),
    ("es", "diez para las siete de la mañana", 2, (6, 50), ""),
    ("es", "diez para las siete de la noche", 1, (18, 50), ""),
    ("es", "cinco para las doce de la noche", 1, (23, 55), ""),
    ("es", "despiértame mañana a diez para siete", 2, (6, 50), "despiértame"),
    ("es", "10 para 7", 1, (18, 50), ""),
])
def test_the_minutes_come_before_para(lang, text, day, clock, remainder):
    assert _read(text, lang) == (datetime(2026, 6, day, *clock), remainder)


@pytest.mark.parametrize("lang, text, day, clock, remainder", [
    ("pt", "dez para as sete", 1, (18, 50), ""),
    ("pt", "10 para as 7", 1, (18, 50), ""),
    ("pt", "um quarto para sete", 1, (18, 45), ""),
    ("pt", "às vinte e cinco para sete", 1, (18, 35), ""),
    ("pt", "dez para meia-noite", 1, (23, 50), ""),
    ("pt", "dez para o meio-dia", 1, (11, 50), ""),
    ("pt", "sete menos dez", 1, (18, 50), ""),
    ("pt", "às sete menos um quarto", 1, (18, 45), ""),
    ("es", "diez para las siete", 1, (18, 50), ""),
    ("es", "despiértame mañana a diez para las siete", 2, (6, 50), "despiértame"),
    ("es", "cuarto para las siete", 1, (18, 45), ""),
    ("es", "siete menos diez", 1, (18, 50), ""),
    ("es", "a las siete menos cuarto de la noche", 1, (18, 45), ""),
])
def test_the_other_forms_are_kept(lang, text, day, clock, remainder):
    assert _read(text, lang) == (datetime(2026, 6, day, *clock), remainder)


@pytest.mark.parametrize("text", [
    "das dez para sete às oito",
    "das dez para as sete às oito",
])
def test_a_range_starts_at_the_minutes(text):
    span = extract_timespan(text, "pt", ANCHOR).span
    assert (span.start.datetime(), span.end.datetime()) \
        == (datetime(2026, 6, 2, 6, 50), datetime(2026, 6, 2, 8, 1))


@pytest.mark.parametrize("lang, text", [
    ("pt", "todos os dias às dez para sete"),
    ("pt", "me acorde todos os dias às dez para sete"),
    ("es", "todos los días a diez para siete"),
])
def test_a_rule_rings_at_the_minutes(lang, text):
    rule = extract_recurrence(text, lang, ANCHOR).recurrence
    assert (rule.freq, rule.byhour, rule.byminute) == ("DAILY", (6,), (50,))


@pytest.mark.parametrize("lang, text, day, hour", [
    ("pt", "jantar às oito para quatro", 1, 20),
    ("pt", "reserva uma mesa às 8 para dois hoje à noite", 1, 20),
    ("pt", "mesa às 8 para dois na sexta", 5, 8),
    ("pt", "amanhã às nove para seis pessoas", 2, 9),
    ("pt", "mesa às dez para dois na sexta", 5, 10),
    ("pt", "jantar às sete para dez", 1, 19),
    ("es", "una mesa a las ocho para cuatro", 1, 20),
    ("es", "mesa a las 10 para dos el viernes", 5, 10),
    ("es", "reserva una mesa a las 9 para dos esta noche", 1, 21),
])
def test_a_table_for_some_people_keeps_its_day_and_its_hour(lang, text, day, hour):
    """The number of people is still read as minutes to the hour (#2395)."""
    start, _ = _read(text, lang)
    assert timedelta() <= datetime(2026, 6, day, hour) - start < timedelta(minutes=13)


@pytest.mark.parametrize("text", [
    "Preciso de um quarto para dois.",
    "um quarto para dois",
])
def test_a_room_for_two_is_no_clock(text):
    assert extract_timespan(text, "pt", ANCHOR) is None


@pytest.mark.xfail(strict=True, reason="#2395")
@pytest.mark.parametrize("text, day, hour, remainder", [
    ("jantar às oito para quatro", 1, 20, "jantar para quatro"),
    ("amanhã às 8 para 4 pessoas", 2, 8, "para 4 pessoas"),
    ("às dez para duas pessoas", 1, 10, "para duas pessoas"),
    ("jantar às 20 para 2", 1, 20, "jantar para 2"),
    ("reserva uma mesa às 8 para dois hoje à noite", 1, 20,
     "reserva uma mesa para dois"),
])
def test_a_number_of_people_is_no_minute(text, day, hour, remainder):
    assert _read(text, "pt") == (datetime(2026, 6, day, hour), remainder)
