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
    ("pt", "às vinte para seis", 1, (17, 40), ""),
    ("pt", "15 para 6", 1, (17, 45), ""),
    ("pt", "cinco para uma", 1, (12, 55), ""),
    ("pt", "às dez para duas", 1, (13, 50), ""),
    ("es", "diez para siete", 1, (18, 50), ""),
    ("es", "mañana a diez para siete", 2, (6, 50), ""),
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
    ("pt", "às cinco para cinco", 1, (16, 55), ""),
    ("pt", "sete menos dez", 1, (18, 50), ""),
    ("pt", "às sete menos um quarto", 1, (18, 45), ""),
    ("es", "diez para las siete", 1, (18, 50), ""),
    ("es", "despiértame mañana a diez para las siete", 2, (6, 50), "despiértame"),
    ("es", "cuarto para las siete", 1, (18, 45), ""),
    ("es", "cinco para cinco de la tarde", 1, (16, 55), ""),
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
    ("pt", "jantar amanhã às 20 para 4", 2, 20),
    ("pt", "reunião amanhã às 15 para 6", 2, 15),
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


@pytest.mark.xfail(strict=True, reason="#1396")
@pytest.mark.parametrize("text, day, clock", [
    ("diez para siete de la mañana", 2, (6, 50)),
    ("diez para siete de la noche", 1, (18, 50)),
    ("diez para las siete de la mañana", 2, (6, 50)),
    ("diez para las siete de la noche", 1, (18, 50)),
    ("cinco para las doce de la noche", 1, (23, 55)),
])
def test_a_spanish_part_of_the_day_keeps_the_minutes(text, day, clock):
    assert _read(text, "es") == (datetime(2026, 6, day, *clock), "")


@pytest.mark.parametrize("text, day, hour", [
    ("una mesa para dos para las nueve de la noche", 1, 21),
    ("una mesa para cuatro para las dos de la tarde", 1, 14),
    ("reserva para 5 para las 9 de la noche el viernes", 5, 21),
    ("sube la temperatura a 22 para las 8 de la mañana", 2, 8),
    ("pon la calefacción a 20 para las 7 de la mañana", 2, 7),
    ("pon la alarma 2 para las 7 de la mañana", 2, 7),
    ("reserva la sala 5 para las 4 de la tarde", 1, 16),
    ("compra dos para las cinco de la tarde", 1, 17),
])
def test_a_number_before_para_las_is_no_minute(text, day, hour):
    start, _ = _read(text, "es")
    assert start == datetime(2026, 6, day, hour)


def test_a_day_of_the_month_before_para_las_is_no_minute():
    start, _ = _read("reserva el día 10 para las 5 de la tarde", "es")
    assert (start.hour, start.minute) == (17, 0)


@pytest.mark.parametrize("hour, day, clock", [
    ("las 8 de la mañana", 2, 8),
    ("las siete de la mañana", 2, 7),
    ("la una de la tarde", 1, 13),
    ("las 5 de la tarde", 1, 17),
    ("las diez de la noche", 1, 22),
    ("las 9 de la noche el viernes", 5, 21),
])
@pytest.mark.parametrize("number", ["2", "cinco", "10", "veinte", "22"])
@pytest.mark.parametrize("words", [
    "una mesa para", "reserva para", "quiero un taxi para",
    "sube la temperatura a", "pon la calefacción a", "pon el volumen a",
    "pon la alarma", "reserva la sala", "reserva la habitación", "compra",
    "necesito", "despierta a los",
])
def test_a_number_of_something_before_para_las(words, number, hour, day, clock):
    start, _ = _read(f"{words} {number} para {hour}", "es")
    assert start == datetime(2026, 6, day, clock)


@pytest.mark.xfail(strict=True, reason="#2557")
@pytest.mark.parametrize("lang, text, day, hour", [
    ("pt", "uma mesa para dois para as nove da noite", 1, 21),
    ("pt", "sobe a temperatura para 22 para as 8 da manhã", 2, 8),
    ("pt", "põe o alarme 2 para as 7 da manhã", 2, 7),
    ("pt", "reserva a sala 5 para as 4 da tarde", 1, 16),
    ("pt", "compra dois para as cinco da tarde", 1, 17),
    ("es", "pon la alarma 2 para las 7", 1, 19),
    ("es", "una mesa para dos para las nueve", 1, 21),
])
def test_a_number_of_something_is_read_as_minutes(lang, text, day, hour):
    start, _ = _read(text, lang)
    assert start == datetime(2026, 6, day, hour)


@pytest.mark.parametrize("lang, text, day, hour, remainder", [
    ("pt", "às dez para duas pessoas", 1, 10, "para duas pessoas"),
    ("pt", "amanhã às 8 para 4 pessoas", 2, 8, "para 4 pessoas"),
    ("pt", "mesa na sexta às dez para 4 convidados", 5, 10,
     "mesa para 4 convidados"),
    ("pt", "jantar amanhã às dez para duas convidadas", 2, 10,
     "jantar para duas convidadas"),
    ("pt", "mesa às 20 para 4 amigos", 1, 20, "mesa para 4 amigos"),
    ("pt", "às cinco para dois adultos", 1, 17, "para dois adultos"),
    ("pt", "às cinco para três crianças", 1, 17, "para três crianças"),
    ("pt", "mesa na sexta às dez para 4 lugares", 5, 10,
     "mesa para 4 lugares"),
    ("pt", "reunião às dez para três clientes", 1, 10,
     "reunião para três clientes"),
    ("pt", "reunião amanhã às dez para três clientes", 2, 10,
     "reunião para três clientes"),
    ("pt", "reunião amanhã às 15 para 3 clientes", 2, 15,
     "reunião para 3 clientes"),
    ("pt", "consulta às dez para duas pacientes", 1, 10,
     "consulta para duas pacientes"),
    ("pt", "mesa às 20 para 5 colegas", 1, 20, "mesa para 5 colegas"),
    ("pt", "táxi amanhã às cinco para três passageiros", 2, 5,
     "táxi para três passageiros"),
    ("pt", "mesa amanhã às dez para quatro casais", 2, 10,
     "mesa para quatro casais"),
    ("pt", "visita amanhã às dez para 6 visitantes", 2, 10,
     "visita para 6 visitantes"),
    ("pt", "amanhã às 10 para 5 euros", 2, 10, "para 5 euros"),
    ("pt", "amanhã às 10 para 20 minutos", 2, 10, "para 20 minutos"),
    ("es", "mesa el viernes a las diez para dos personas", 5, 10,
     "mesa para dos personas"),
    ("es", "mesa el viernes a las 8 para 4 comensales", 5, 8,
     "mesa para 4 comensales"),
    ("es", "cena mañana a las 10 para 4 invitados", 2, 10,
     "cena para 4 invitados"),
    ("es", "reunión mañana a las diez para tres clientes", 2, 10,
     "reunión para tres clientes"),
    ("es", "cena mañana a las 10 para 4 colegas", 2, 10,
     "cena para 4 colegas"),
    ("es", "taxi mañana a las 5 para 3 pasajeros", 2, 5,
     "taxi para 3 pasajeros"),
    ("es", "mesa mañana a las 9 para 3 parejas", 2, 9,
     "mesa para 3 parejas"),
    ("es", "mañana a las 10 para 5 euros", 2, 10, "para 5 euros"),
    ("es", "mañana a las 10 para 20 minutos", 2, 10, "para 20 minutos"),
])
def test_a_counted_noun_behind_the_number_is_no_hour(
        lang, text, day, hour, remainder):
    assert _read(text, lang) == (datetime(2026, 6, day, hour), remainder)


@pytest.mark.parametrize("lang, text, day, hour, remainder", [
    ("pt", "amanhã às 10 convidados chegam", 2, 10, "convidados chegam"),
    ("pt", "sábado às 9 convidados na festa", 6, 9, "convidados na festa"),
    ("pt", "amanhã às 10 clientes", 2, 10, "clientes"),
    ("pt", "amanhã às 8 visitantes entram", 2, 8, "visitantes entram"),
    ("es", "mañana a las 10 comensales llegan", 2, 10, "comensales llegan"),
    ("es", "mañana a las 10 clientes", 2, 10, "clientes"),
])
def test_an_hour_before_the_people_who_come_stays(
        lang, text, day, hour, remainder):
    assert _read(text, lang) == (datetime(2026, 6, day, hour), remainder)


@pytest.mark.parametrize("lang, text", [
    ("pt", "1000 clientes"),
    ("pt", "um casamento com 1500 convidados"),
    ("es", "2000 pasajeros"),
    ("es", "una cena con 1000 comensales"),
])
def test_a_round_number_of_people_is_no_year(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang, text", [
    ("pt", "em 2000 clientes"),
    ("es", "en 2000 clientes"),
])
def test_a_year_behind_em_stays(lang, text):
    assert _read(text, lang)[0] == datetime(2000, 1, 1)


@pytest.mark.parametrize("lang, text, day, hour, remainder", [
    ("pt", "reserva uma mesa às dez para duas pessoas hoje à noite", 1, 22,
     "reserva uma mesa para duas pessoas"),
    ("pt", "mesa às dez para 4 pessoas na sexta", 5, 10,
     "mesa para 4 pessoas"),
    ("es", "mesa a las 8 para 4 personas el viernes", 5, 8,
     "mesa para 4 personas"),
    *(pytest.param(*row, marks=pytest.mark.xfail(strict=True, reason="#2395")) for row in [
    ("pt", "jantar às oito para quatro", 1, 20, "jantar para quatro"),
    ("pt", "jantar às 20 para 2", 1, 20, "jantar para 2"),
    ("pt", "reserva uma mesa às 8 para dois hoje à noite", 1, 20,
     "reserva uma mesa para dois"),
    ("pt", "jantar hoje à noite às dez para quatro", 1, 22,
     "jantar para quatro"),
])])
def test_a_number_of_people_is_no_minute(lang, text, day, hour, remainder):
    assert _read(text, lang) == (datetime(2026, 6, day, hour), remainder)
