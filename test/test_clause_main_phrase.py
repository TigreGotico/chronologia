"""A "que" that opens no told clause: pt "tenho que", es "hay que", fr "il faut que",
it "bisogna che".  The expected times are counted by hand from Tuesday 27 June 2017."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def both(lang, text, hour):
    span = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 0)).span
    return tuple(d.datetime().strftime("%m-%d %H:%M") for d in (span.start, span.end))


def start(lang, text, hour):
    return both(lang, text, hour)[0]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "amanhã tenho que ir ao médico às 8", "06-28 08:00"),
    ("pt", "amanhã temos que sair às 8", "06-28 08:00"),
    ("pt", "sexta tenho que ir ao médico às 10", "06-30 10:00"),
    ("pt", "amanhã temos mesmo que sair às 8", "06-28 08:00"),
    ("pt", "amanhã tenho que comprar um bolo às 10", "06-28 10:00"),
    ("pt", "amanhã tenho que sair às 8 da noite", "06-28 20:00"),
    ("pt", "amanhã vou ter que acordar às 5", "06-28 05:00"),
    ("pt", "amanhã vais ter que sair às 8", "06-28 08:00"),
    ("es", "mañana voy a tener que salir a las 8", "06-28 08:00"),
    ("pt", "amanhã há que ligar ao médico às 8", "06-28 08:00"),
    ("es", "mañana tengo que ir al médico a las 8", "06-28 08:00"),
    ("fr", "demain il faut que je voie un médecin à 8 heures", "06-28 08:00"),
    ("it", "domani bisogna che compri una torta alle 10", "06-28 10:00"),
    ("es", "mañana hay que llamar al médico a las 8", "06-28 08:00"),
    ("es", "el viernes tenemos que salir a las 10", "06-30 10:00"),
    ("es", "mañana tendré que hablar con el jefe a las 15:30", "06-28 15:30"),
    ("fr", "demain il faut que je parte à 8 heures", "06-28 08:00"),
    ("fr", "demain il faut qu'il parte à 8 heures", "06-28 08:00"),
    ("fr", "demain il ne faut pas que je parte à 8 heures", "06-28 08:00"),
    ("it", "domani bisogna che io parta alle 8", "06-28 08:00"),
    ("it", "venerdì occorre che tu chiami alle 10", "06-30 10:00"),
    # ordinary requests with a word that looks like a question or a past event
    ("pt", "amanhã tenho reunião e depois tenho que ligar ao João às 8", "06-28 08:00"),
    ("es", "mañana tengo que esperar la llegada del tren a las 8", "06-28 08:00"),
    ("fr", "demain il faut que je prenne le car à 8 heures", "06-28 08:00"),
    ("fr", "demain il faut que je sois arrivé à 8 heures", "06-28 08:00"),
    ("it", "domani bisogna che sia lì alle 8", "06-28 08:00"),
    # today, with a clock that names its half of the day
    ("pt", "hoje tenho que sair às 20h", "06-27 20:00"),
    ("pt", "hoje tenho que sair às 8 da noite", "06-27 20:00"),
    ("es", "hoy tengo que salir a las 20:30", "06-27 20:30"),
    ("fr", "aujourd'hui il faut que je parte à 20 heures", "06-27 20:00"),
    ("it", "oggi bisogna che esca alle 20", "06-27 20:00")])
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


TUESDAY = ("06-27 00:00", "06-28 00:00")
WEDNESDAY = ("06-28 00:00", "06-29 00:00")
HOURS = pytest.mark.parametrize("hour", [9, 14, 22])


@HOURS
def test_the_mention_is_the_day_with_its_clock(hour):
    found, = extract_timespans("amanhã tenho que ir ao médico às 8", "pt",
                               datetime(2017, 6, 27, hour))
    assert found.span.start.datetime() == datetime(2017, 6, 28, 8)


@HOURS
@pytest.mark.parametrize("lang, text, expected", [
    # a number in front of the clock
    ("pt", "amanhã tenho que trabalhar das 9 às 17", WEDNESDAY),
    ("pt", "amanhã tenho que ir à reunião das 9 às 8", WEDNESDAY),
    ("pt", "amanhã tenho que trabalhar da uma às três", WEDNESDAY),
    ("it", "domani bisogna che lavori dall'una alle tre", WEDNESDAY),
    # a range word in front of it
    ("pt", "amanhã tenho que sair antes das 8", WEDNESDAY),
    ("es", "mañana tengo que terminar antes de las 8", WEDNESDAY),
    ("es", "mañana hay que llamar a partir de las 8", WEDNESDAY),
    ("fr", "demain il faut que je parte avant 8 heures", WEDNESDAY),
    ("it", "domani bisogna che io parta entro le 8", WEDNESDAY),
    # a range word in front of the day
    ("pt", "a partir de amanhã tenho que sair às 8", WEDNESDAY),
    ("pt", "antes de amanhã tenho que sair às 8", WEDNESDAY),
    # a past form
    ("pt", "hoje tive que acordar às 6", TUESDAY),
    ("pt", "hoje tinha que tomar o remédio às 7", TUESDAY),
    ("es", "hoy tuve que levantarme a las 6", TUESDAY),
    ("es", "hoy había que salir a las 8", TUESDAY),
    ("fr", "aujourd'hui il fallait que je parte à 6 heures", TUESDAY),
    ("it", "oggi bisognava che mi alzassi alle 6", TUESDAY),
    # a conditional or an infinitive, which also speak of an hour that is over
    ("pt", "hoje teria que ter saído às 8", TUESDAY),
    ("pt", "hoje foi duro ter que acordar às 6", TUESDAY),
    ("es", "hoy tendría que haber salido a las 8", TUESDAY),
    ("es", "hoy habría que haber salido a las 8", TUESDAY),
    ("es", "hoy fue duro tener que madrugar a las 6", TUESDAY),
    ("fr", "aujourd'hui il faudrait que je sois parti à 8 heures", TUESDAY),
    ("it", "oggi bisognerebbe che fossimo già partiti alle 8", TUESDAY),
    ("fr", "aujourd'hui est-ce que le train est arrivé à 6 heures et demie", TUESDAY),
    # today, with an hour of both halves of the day
    ("pt", "hoje tenho que pagar a multa apanhada às 8", TUESDAY),
    ("pt", "terça tenho que pagar a multa apanhada às 8", TUESDAY),
    ("pt", "hoje ele tem que ter saído às 8", TUESDAY),
    ("es", "hoy tengo que contar mi caída a las 8", TUESDAY),
    ("fr", "aujourd'hui il faut que je parle du vol commis à 6 heures et demie", TUESDAY),
    ("it", "oggi bisogna che sia uscito alle 8", TUESDAY),
    # "after" moves the hour to the afternoon, which is not read
    ("pt", "amanhã tenho que ir depois do almoço às 3", WEDNESDAY),
    ("es", "mañana tengo que ir después de comer a las 3", WEDNESDAY),
    ("it", "domani bisogna che venga dopo pranzo alle 3", WEDNESDAY),
    # a question, a reason, or a thing that happened
    ("pt", "amanhã tens que me contar como foi a reunião às 8", WEDNESDAY),
    ("pt", "amanhã tenho que pedir desculpa por ter chegado tarde às 8", WEDNESDAY),
    ("es", "mañana tengo que disculparme por haber llegado tarde a las 8", WEDNESDAY),
    ("es", "mañana tengo que hablar del accidente ocurrido a las 8", WEDNESDAY),
    ("fr", "demain il faut que je m'excuse d'être arrivé en retard à 8 heures", WEDNESDAY),
    ("it", "domani bisogna che tu mi dica cosa è successo alle 8", WEDNESDAY),
    ("it", "domani bisogna che mi scusi per essere arrivato tardi alle 8", WEDNESDAY),
    ("pt", "hoje tenho que dormir pois acordei às 6", TUESDAY),
    ("pt", "hoje tenho que pedir desculpa por ter chegado tarde às 8", TUESDAY),
    ("es", "hoy tengo que disculparme por haber llegado tarde a las 8", TUESDAY),
    ("es", "hoy tengo que descansar después de levantarme a las 6", TUESDAY),
    ("pt", "hoje tens que me contar como foi a reunião às 8", TUESDAY),
    ("pt", "hoje tenho que saber quanto custava às 8", TUESDAY),
    ("pt", "hoje tenho que falar do acidente ocorrido às 8", TUESDAY),
    ("es", "hoy tienes que decirme dónde estabas a las 8", TUESDAY),
    ("es", "hoy tienes que decirme como fue la reunión a las 8", TUESDAY),
    ("es", "hoy tengo que explicar por qué llegué tarde a las 8", TUESDAY),
    ("es", "hoy hay que averiguar quién llamó a las 6", TUESDAY),
    ("es", "mañana tengo que preguntarle dónde estaba a las 8", WEDNESDAY),
    ("es", "hoy tengo que hablar del accidente ocurrido a las 8", TUESDAY),
    ("fr", "demain il faut que j'explique pourquoi je suis arrivé à 8 heures", WEDNESDAY),
    ("fr", "aujourd'hui il faut que je parle de l'accident survenu à 8 heures", TUESDAY),
    ("it", "oggi bisogna che sappia chi è entrato alle 6", TUESDAY),
    ("it", "oggi bisogna che tu mi dica cosa è successo alle 8", TUESDAY),
    # other words behind it
    ("pt", "amanhã tenho que sair às 15 e janto às 20", WEDNESDAY),
    ("es", "mañana tengo que salir a las 15 y ceno a las 20", WEDNESDAY),
    # a part of the day in front of it
    ("pt", "esta noite tenho que sair às 2", ("06-27 19:00", "06-28 00:00")),
    ("fr", "ce soir il faut que je sorte à 3 heures", ("06-27 18:00", "06-28 00:00"))])
def test_the_clause_stays_closed(lang, text, expected, hour):
    assert both(lang, text, hour) == expected


@pytest.mark.xfail(strict=True, reason="#2632: a range of two bare hours is not read")
def test_a_range_of_two_bare_hours():
    assert both("pt", "amanhã tenho que trabalhar das 9 às 17", 9) == ("06-28 09:00", "06-28 17:01")


@pytest.mark.xfail(strict=True, reason="#2644: a clock stays off the part of the day in front")
@pytest.mark.parametrize("text, expected", [
    ("esta noite tenho que sair às 2", "06-28 02:00"),
    ("amanhã à tarde tenho que apanhar o comboio às 4", "06-28 16:00"),
    ("amanhã de manhã tenho que sair às 8", "06-28 08:00")])
def test_a_clock_of_a_part_of_the_day(text, expected):
    assert start("pt", text, 9) == expected


@pytest.mark.xfail(strict=True, reason="#2645: an hour that is over, and a conditional")
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "ontem tive que sair às 8", "06-26 08:00"),
    ("es", "ayer tuve que salir a las 8", "06-26 08:00"),
    ("fr", "hier il fallait que je parte à 8 heures", "06-26 08:00"),
    ("it", "ieri bisognava che partissi alle 8", "06-26 08:00"),
    ("pt", "hoje tive que acordar às 6", "06-27 06:00"),
    ("pt", "amanhã teria que sair às 8", "06-28 08:00"),
    ("es", "mañana tendría que salir a las 8", "06-28 08:00"),
    ("fr", "demain est-ce que tu viens à 8 heures", "06-28 08:00"),
    # a present form with a perfect infinitive or subjunctive
    ("pt", "hoje ele tem que ter chegado às 8", "06-27 08:00"),
    ("es", "hoy tiene que haber llegado a las 8", "06-27 08:00"),
    ("it", "oggi bisogna che sia arrivato alle 8", "06-27 08:00"),
    ("pt", "hoje ele tem que ter saído às 8", "06-27 08:00"),
    ("it", "oggi bisogna che sia uscito alle 8", "06-27 08:00")])
def test_a_clock_of_a_past_form(lang, text, expected):
    assert start(lang, text, 14) == expected


@pytest.mark.xfail(strict=True, reason="#2649: today keeps off an hour of both halves of the day")
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "hoje tenho que sair às 8", "06-27 20:00"),
    ("es", "hoy tengo que salir a las 8", "06-27 20:00"),
    ("fr", "aujourd'hui il faut que je parte à 6 heures et demie", "06-27 18:30"),
    ("it", "oggi bisogna che esca alle 8", "06-27 20:00")])
def test_an_open_hour_of_today(lang, text, expected):
    assert start(lang, text, 14) == expected


@pytest.mark.xfail(strict=True, reason="#2645: the clock of a thing that happened goes to the later day")
@pytest.mark.parametrize("lang, text", [
    ("pt", "amanhã tenho que pagar a multa apanhada às 8"),
    ("es", "mañana tengo que contar mi caída a las 8"),
    ("fr", "demain il faut que je m'excuse car je suis arrivé à 8 heures")])
def test_a_thing_that_happened_before_a_later_day(lang, text):
    assert both(lang, text, 14) == WEDNESDAY
