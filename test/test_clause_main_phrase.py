"""A "que" that opens no told clause: pt "tenho que", es "hay que", fr "il faut que",
it "bisogna che".  The expected times are counted by hand from Tuesday 27 June 2017."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


def start(lang, text, hour):
    span = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 0)).span
    return span.start.datetime().strftime("%m-%d %H:%M")


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "amanhã tenho que ir ao médico às 8", "06-28 08:00"),
    ("pt", "amanhã temos que sair às 8", "06-28 08:00"),
    ("pt", "sexta tenho que ir ao médico às 10", "06-30 10:00"),
    ("pt", "amanhã temos mesmo que sair às 8", "06-28 08:00"),
    ("pt", "amanhã à tarde tenho que apanhar o comboio às 4", "06-28 16:00"),
    ("pt", "amanhã vou ter que acordar às 5", "06-28 05:00"),
    ("pt", "ontem tive que sair às 8", "06-26 08:00"),
    ("pt", "amanhã há que ligar ao médico às 8", "06-28 08:00"),
    ("es", "mañana tengo que ir al médico a las 8", "06-28 08:00"),
    ("es", "mañana hay que llamar al médico a las 8", "06-28 08:00"),
    ("es", "el viernes tenemos que salir a las 10", "06-30 10:00"),
    ("es", "mañana tendré que hablar con el jefe a las 15:30", "06-28 15:30"),
    ("fr", "demain il faut que je parte à 8 heures", "06-28 08:00"),
    ("fr", "demain il faut qu'il parte à 8 heures", "06-28 08:00"),
    ("fr", "demain il ne faut pas que je parte à 8 heures", "06-28 08:00"),
    ("fr", "demain est-ce que tu viens à 8 heures", "06-28 08:00"),
    ("it", "domani bisogna che io parta alle 8", "06-28 08:00"),
    ("it", "venerdì occorre che tu chiami alle 10", "06-30 10:00")])
def test_the_clock_belongs_to_the_day(lang, text, expected, hour):
    assert start(lang, text, hour) == expected


@pytest.mark.parametrize("lang, text", [
    # a told clause keeps its clock, also with such a phrase in it
    ("pt", "lembra-me amanhã que a loja abre às 8"),
    ("pt", "lembra-me amanhã que tenho que sair às 8"),
    ("pt", "amanhã ele disse que tenho que sair às 8"),
    ("pt", "amanhã vou ver o que tenho que fazer às 8"),
    ("pt", "amanhã tenho a certeza que ele chega às 8"),
    ("pt", "amanhã tenho medo que ele chegue às 8"),
    ("pt", "amanhã tenho que ver se ele vem às 8"),
    # two events
    ("pt", "amanhã tenho que ir ao médico e às 8 ao dentista"),
    ("pt", "amanhã tenho que ir ao médico. a reunião é às 8"),
    ("es", "mañana él dijo que tengo que salir a las 8"),
    ("es", "mañana tengo miedo que él llegue a las 8"),
    ("es", "mañana tengo que ver si viene a las 8"),
    ("fr", "demain il dit qu'il faut que je parte à 8 heures"),
    ("fr", "demain qu'est-ce que tu fais à 8 heures"),
    ("it", "domani dice che bisogna che parta alle 8"),
    ("it", "domani ho paura che arrivi alle 8")])
def test_a_told_clause_keeps_its_clock(lang, text):
    assert start(lang, text, 14) == "06-28 00:00"


def test_a_relative_clause_with_the_day_in_it():
    assert start("pt", "o relatório que tenho que entregar amanhã às 8", 14) == "06-28 08:00"
