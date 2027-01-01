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


SATURDAY, WEDNESDAY = ("07-01 00:00", "07-02 00:00"), ("06-28 00:00", "06-29 00:00")
HOURS = pytest.mark.parametrize("hour", [9, 14, 22])


@HOURS
@pytest.mark.parametrize("lang, text, day", [
    ("pt", "no sábado tenho que trabalhar das 9 às 17", SATURDAY),
    ("pt", "segunda tenho que trabalhar das duas às seis", ("07-03 00:00", "07-04 00:00")),
    ("pt", "amanhã tenho que trabalhar da uma às três", WEDNESDAY),
    ("pt", "amanhã tenho que trabalhar das 9 às 12 da manhã", WEDNESDAY),
    ("pt", "amanhã trabalho das duas às seis", WEDNESDAY),
    ("pt", "no sábado tenho de trabalhar das 9 às 17", SATURDAY),
    ("pt", "amanhã tenho que trabalhar das nove horas às cinco", WEDNESDAY),
    ("pt", "amanhã trabalho das 9 horas às 17", WEDNESDAY),
    ("pt", "amanhã tenho que trabalhar a partir das 9 até às 17", WEDNESDAY),
    ("pt", "amanhã tenho que trabalhar das 9 ou 10 às 17", WEDNESDAY),
    ("it", "domani bisogna che lavori dall'una alle tre", WEDNESDAY),
    ("it", "domani lavoro dall'una alle tre", WEDNESDAY),
    ("it", "domani occorre che tu sia a casa dall'1 alle 3", WEDNESDAY),
    ("pt", "amanhã à tarde trabalho das duas às seis", ("06-28 12:00", "06-28 19:00")),
    ("pt", "hoje à noite trabalho das oito às onze", ("06-27 19:00", "06-28 00:00"))])
def test_the_end_of_a_range_is_no_time_of_the_day(lang, text, day, hour):
    assert both(lang, text, hour) == day


@pytest.mark.xfail(strict=True, reason="#2632: a range of two bare hours is not read")
@pytest.mark.parametrize("text", ["no sábado tenho que trabalhar das 9 às 17",
                                  "no sábado trabalho das 9 às 17",
                                  "no sábado trabalho das 9 horas às 17"])
def test_a_range_of_two_bare_hours(text):
    assert both("pt", text, 9) == ("07-01 09:00", "07-01 17:01")


@pytest.mark.xfail(strict=True, reason="#2632: the end hour of the range joins the day")
@pytest.mark.parametrize("text", ["amanhã tenho que trabalhar das quase 9 às 17",
                                  "amanhã tenho que trabalhar de uma às três"])
def test_a_range_start_behind_other_words(text):
    assert both("pt", text, 9) == WEDNESDAY


@HOURS
@pytest.mark.parametrize("text", ["consulta das 8 às 10 amanhã",
                                  "consulta das 8 às 10 de amanhã",
                                  "amanhã das 9 horas às 17",
                                  "amanhã trabalho das 9 às 17",
                                  "amanhã tenho que trabalhar das 9 às 17"])
def test_the_mentions_hold_no_end_of_a_range(text, hour):
    found, = extract_timespans(text, "pt", datetime(2017, 6, 27, hour))
    assert (found.span.start.datetime(), found.span.end.datetime()) == (
        datetime(2017, 6, 28), datetime(2017, 6, 29))


@HOURS
@pytest.mark.parametrize("text", ["amanhã tenho que trabalhar das 9 às 5 da tarde",
                                  "amanhã tenho que trabalhar das 9 horas às 17 horas"])
def test_the_mentions_hold_a_range_that_is_read(text, hour):
    found, = extract_timespans(text, "pt", datetime(2017, 6, 27, hour))
    assert (found.span.start.datetime(), found.span.end.datetime()) == (
        datetime(2017, 6, 28, 9), datetime(2017, 6, 28, 17, 1))


@pytest.mark.xfail(strict=True, reason="#2632: a name before the clock reads as the start of a range")
def test_a_number_that_opens_no_range():
    assert start("it", "domani esco dalla 3 alle 8", 9) == "06-28 08:00"


@HOURS
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "amanhã tenho que trabalhar das 9h às 12h", ("06-28 09:00", "06-28 12:01")),
    ("pt", "amanhã tenho que trabalhar das 9 e meia às 17", ("06-28 09:30", "06-28 17:01")),
    ("pt", "amanhã tenho que trabalhar das 9 às 5 da tarde", ("06-28 09:00", "06-28 17:01")),
    ("es", "mañana tengo que trabajar de las 9 a las 12", ("06-28 09:00", "06-28 12:01")),
    ("es", "mañana hay que estar en casa entre las 9 y las 12", ("06-28 09:00", "06-28 12:01")),
    ("fr", "demain il faut que je travaille de 9h à 12h", ("06-28 09:00", "06-28 12:01")),
    ("it", "domani bisogna che io lavori dalle 9 alle 12", ("06-28 09:00", "06-28 12:01")),
    # a number of something is no start of a range
    ("pt", "amanhã tenho que ir à sala 9 às 17", ("06-28 17:00", "06-28 17:01")),
    ("pt", "amanhã tenho uma reunião de 2 horas às 8", ("06-28 08:00", "06-28 08:01")),
    ("pt", "amanhã o autocarro das 7 chega às 8", ("06-28 08:00", "06-28 08:01")),
    ("pt", "amanhã tenho que ir à aula das 2 turmas às 5", ("06-28 05:00", "06-28 05:01")),
    ("en", "tomorrow I take the train from 7 at 8", ("06-28 08:00", "06-28 08:01")),
    ("nl", "morgen komt de trein van 7 om 8 uur", ("06-28 08:00", "06-28 08:01"))])
def test_a_range_on_the_day(lang, text, expected, hour):
    assert both(lang, text, hour) == expected


@HOURS
@pytest.mark.parametrize("lang, text, evening", [
    ("pt", "esta noite tenho que sair às 2", "06-27 19:00"),
    ("pt", "hoje à noite tenho que sair à uma", "06-27 19:00"),
    ("pt", "esta noite tenho que sair às 2 da manhã", "06-27 19:00"),
    ("pt", "esta noite tenho que trabalhar das 10 às 6", "06-27 19:00"),
    ("pt", "amanhã à noite saio às 2", "06-28 19:00"),
    ("es", "esta noche tengo que salir a las 3", "06-27 20:00"),
    ("es", "esta noche tengo que salir a las 2 de la madrugada", "06-27 20:00"),
    ("fr", "ce soir il faut que je sorte à 3 heures", "06-27 18:00"),
    ("it", "stasera bisogna che esca alle 3", "06-27 18:00"),
    ("it", "stasera esco alle 3", "06-27 18:00"),
    ("en", "tomorrow evening we meet at 2", "06-28 18:00"),
    ("ru", "сегодня вечером мне надо уйти в 2", "06-27 18:00")])
def test_an_evening_holds_no_small_hour(lang, text, evening, hour):
    # the English evening ends at 21:00
    first, last = both(lang, text, hour)
    assert (first, last[6:]) == (evening, "21:00" if lang == "en" else "00:00")


@HOURS
@pytest.mark.parametrize("lang, text, expected", [
    ("pt", "esta noite tenho que ligar ao João às 9", "06-27 21:00"),
    ("pt", "esta noite tenho que sair às 12", "06-28 00:00"),
    ("es", "esta noche tengo que tomar la pastilla a las 11", "06-27 23:00"),
    ("fr", "ce soir est-ce que tu viens à 8 heures", "06-27 20:00"),
    ("it", "stasera bisogna che chiami alle 9", "06-27 21:00"),
    # five in the afternoon is said of an evening from 18:00
    ("en", "this evening we meet at 5", "06-27 17:00"),
    # a clock that contradicts the part of the day leaves it alone
    ("pt", "amanhã de manhã tenho que sair às 15h", "06-28 06:00")])
def test_an_hour_of_the_evening(lang, text, expected, hour):
    assert start(lang, text, hour) == expected


@pytest.mark.xfail(strict=True, reason="#2633: a limit reads as the clock itself")
@pytest.mark.parametrize("text", [
    "mañana tengo que terminar antes de las 8", "mañana termino antes de las 8",
    "mañana tengo que llamar después de las 8", "mañana hay que llamar a partir de las 8"])
def test_a_limit_is_no_time_of_the_event(text):
    assert both("es", text, 9) != ("06-28 08:00", "06-28 08:01")


@HOURS
@pytest.mark.parametrize("lang, text, expected", [
    ("en", "tonight the restaurant opens at 5 pm", "06-27 17:00"),
    ("en", "tonight at 5 pm the restaurant opens", "06-27 17:00"),
    ("en", "tonight the game starts at 17:30", "06-27 17:30"),
    ("en", "tonight at 17:30 the game starts", "06-27 17:30"),
    ("en", "saturday night the concert starts at 5 pm", "07-01 17:00"),
    ("en", "this evening we meet at 4:30", "06-27 16:30"),
    ("de", "heute Abend öffnet die Praxis um 15:30", "06-27 15:30"),
    ("de", "heute Abend um 15:30 öffnet die Praxis", "06-27 15:30"),
    ("de", "heute Abend treffen wir uns um halb 5", "06-27 16:30"),
    ("nl", "vanavond begint de wedstrijd om 16:30", "06-27 16:30"),
    ("nl", "vanavond om 16:30 begint de wedstrijd", "06-27 16:30"),
    ("nl", "vanavond begint de wedstrijd om half 5", "06-27 16:30"),
    ("pt", "hoje à noite saio às 4 da tarde", "06-27 16:00"),
    ("pt", "esta noite o jogo começa às 17h", "06-27 17:00"),
    ("pt", "esta noite às 17h o jogo começa", "06-27 17:00"),
    ("es", "esta noche el partido empieza a las 17:00", "06-27 17:00"),
    ("es", "esta noche a las 17:00 empieza el partido", "06-27 17:00"),
    ("fr", "demain soir le train part à 15h30", "06-28 15:30"),
    ("fr", "demain soir à 15h30 le train part", "06-28 15:30"),
    ("it", "stasera il negozio apre alle 16:30", "06-27 16:30"),
    ("it", "stasera alle 16:30 apre il negozio", "06-27 16:30"),
    ("ru", "сегодня вечером матч начинается в 16:30", "06-27 16:30"),
    ("ru", "сегодня вечером в 16:30 матч", "06-27 16:30")])
def test_an_exact_clock_keeps_its_time(lang, text, expected, hour):
    assert start(lang, text, hour) == expected
