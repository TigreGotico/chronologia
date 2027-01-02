"""A day that opens a clause does not join a later clock.

Issue: https://github.com/TigreGotico/chronologia/issues/1656.  Each row
is a bench row whose day or part of the day opens the clause and whose
clock comes later in the same clause.  Gold is calendar arithmetic on the
anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/1656"


@pytest.mark.parametrize("lang, text, expected", [
    ("fr", "Ce soir, on se retrouve devant le cinéma à 21 heures pour voir le film dont tout le monde parle.",
     datetime(2017, 6, 27, 21, 0)),
    ("fr-BE", "Ce soir, on se retrouve devant le cinéma à neuf heures moins le quart, alors ne traîne pas après le souper !",
     datetime(2017, 6, 27, 20, 45)),
    ("eu", "Afaltzeko mahaia gaur iluntzeko zortzietan erreserbatu dut, beraz saiatu garaiz iristen.",
     datetime(2017, 6, 27, 20, 0)),
    ("fr", "Dans le carnet du potager, j'inscris pour aujourd'hui l'arrosage des tomates à huit heures et quart du matin, puis celui des courgettes.",
     datetime(2017, 6, 27, 8, 15)),
    ("de", "Heute Abend, wir treffen uns vor dem Kino um 9 Uhr.",
     datetime(2017, 6, 27, 21, 0)),
    ("nl", "Morgen kom ik om 9 uur.", datetime(2017, 6, 28, 9, 0)),
    ("en", "Tomorrow, the big museum opens at 10 am.", datetime(2017, 6, 28, 10, 0)),
    ("da", "I morgen åbner museet klokken 10.", datetime(2017, 6, 28, 10, 0)),
])
def test_a_clause_opening_day_times_its_clock(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert got.span.start.datetime() == expected


@pytest.mark.parametrize("lang, text, expected", [
    pytest.param("en", "Monday he said at 3 o'clock he left", datetime(2017, 7, 3, 0, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    pytest.param("en", "Monday I said, at 3 o'clock", datetime(2017, 7, 3, 0, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    ("en", "Monday, but at 3 o'clock I rest", datetime(2017, 7, 3, 0, 0)),
    ("en", "today I rest, the meeting was at 9 yesterday", datetime(2017, 6, 27, 0, 0)),
    ("en", "Tomorrow. The meeting is at 9.", datetime(2017, 6, 28, 0, 0)),
    ("fr", "Lundi il a dit : à 3 heures je pars", datetime(2017, 7, 3, 0, 0)),
    ("fr", "Lundi je travaille et à 10 heures je dors", datetime(2017, 7, 3, 0, 0)),
    ("fr", "Demain je dors 8 heures", datetime(2017, 6, 28, 0, 0)),
    ("fr", "ce soir pendant 2 heures", datetime(2017, 6, 27, 18, 0)),
    ("de", "Am Montag sagte er, um 3 Uhr ging er", datetime(2017, 7, 3, 0, 0)),
    ("de", "Montag, aber um 3 Uhr ruhe ich", datetime(2017, 7, 3, 0, 0)),
    pytest.param("nl", "maandag zei hij om 3 uur te vertrekken", datetime(2017, 7, 3, 0, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    ("pt", "Na segunda-feira ele disse que às 3 horas saía", datetime(2017, 7, 3, 0, 0)),
    ("pt", "Hoje descanso, a reunião foi às 9 ontem", datetime(2017, 6, 27, 0, 0)),
    ("es", "El lunes dijo que a las 3 salía", datetime(2017, 7, 3, 0, 0)),
    ("it", "Lunedì ha detto che alle 3 usciva", datetime(2017, 7, 3, 0, 0)),
])
def test_two_clauses_keep_the_day_alone(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got.span.start.datetime() == expected


D = datetime
SUBORDINATE = [
    ("en", "On Friday we discussed the train that left at 7:15.", D(2017, 6, 30)),
    ("pt", "Ontem ele disse que saía às 3.", D(2017, 6, 26)),
    ("es", "El lunes dijo que salía a las 3.", D(2017, 7, 3)),
    ("fr", "Lundi il a dit qu'il partait à 15 heures.", D(2017, 7, 3)),
    ("en", "On Monday I met the man who arrives at 5 pm.", D(2017, 7, 3)),
    ("en", "Tomorrow I will ask whether the shop opens at 9 am.", D(2017, 6, 28)),
    ("en", "On Friday she asked if the bus leaves at 8 am.", D(2017, 6, 30)),
    ("en", "Saturday we stay home because the bank closes at 4 pm.", D(2017, 7, 1)),
    ("en", "Yesterday I saw the film which starts at 9 pm.", D(2017, 6, 26)),
    ("pt", "Amanhã vou perguntar quando abre a loja às 9 horas.", D(2017, 6, 28)),
    ("pt", "No sábado conheci o homem que chega às 5 horas.", D(2017, 7, 1)),
    ("pt", "Segunda-feira ele perguntou se o autocarro sai às 8.", D(2017, 7, 3)),
    ("es", "Mañana pregunto cuando abre la tienda a las 9.", D(2017, 6, 28)),
    ("es", "El viernes vi el tren que sale a las 7.", D(2017, 6, 30)),
    ("es", "El sábado me quedo porque el banco cierra a las 4.", D(2017, 7, 1)),
    ("fr", "Demain je demande si le magasin ouvre à 9 heures.", D(2017, 6, 28)),
    ("fr", "Vendredi j'ai vu le train qui part à 7 heures.", D(2017, 6, 30)),
    ("fr", "Samedi nous restons parce que la banque ferme à 16 heures.", D(2017, 7, 1)),
    ("it", "Domani chiedo quando apre il negozio alle 9.", D(2017, 6, 28)),
    ("it", "Venerdì ho visto il treno che parte alle 7.", D(2017, 6, 30)),
    ("it", "Sabato restiamo perché la banca chiude alle 4.", D(2017, 7, 1)),
    ("nl", "Morgen vraag ik of de winkel om 9 uur opent.", D(2017, 6, 28)),
    pytest.param("nl", "Vrijdag zag ik de trein die om 7 uur vertrok.", D(2017, 6, 30), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    ("nl", "Zaterdag blijven we thuis omdat de bank om 4 uur sluit.", D(2017, 7, 1)),
    ("da", "Mandag sagde han at toget kører klokken 15.", D(2017, 7, 3)),
    ("da", "Fredag så jeg toget som kører klokken 7.", D(2017, 6, 30)),
    ("da", "I morgen spørger jeg om butikken åbner klokken 9.", D(2017, 6, 28)),
]


@pytest.mark.parametrize("lang, text, expected", SUBORDINATE)
def test_a_clock_in_a_subordinate_clause_keeps_the_day_alone(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got.span.start.datetime() == expected


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2621")
def test_a_report_with_no_subordinator_keeps_the_day_alone():
    got = extract_timespan("Monday he said he leaves at 3 pm.", "en", ANCHOR)
    assert got.span.start.datetime() == D(2017, 7, 3)


@pytest.mark.parametrize("lang, text, expected", [
    ("ro", "Bunica ne-a promis că face plăcinta cu vișine după-amiază, așa că nu mâncați prea mult la prânz.",
     D(2017, 6, 27, 12, 0)),
    ("ro", "Luni a spus că la 3 pleacă.", D(2017, 7, 3)),
    ("ro", "Mâine întreb dacă magazinul se deschide la 9.", D(2017, 6, 28)),
])
def test_romanian_subordinator_keeps_the_clock_out(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got.span.start.datetime() == expected


def test_another_date_between_day_part_and_clock_owns_the_clock():
    text = ("Kita akan merayakan ulang tahun Nenek dengan makan malam "
            "sederhana enam hari lagi pukul sepuluh malam.")
    got = extract_timespan(text, "id", ANCHOR)
    assert got.span.start.datetime() == D(2017, 7, 3, 22, 0)


def test_a_la_primera_is_not_the_clock_at_one():
    text = "La meva germana petita ha aprovat avui l'examen de conduir a la primera."
    got = extract_timespan(text, "ca", ANCHOR)
    assert got.span.start.datetime() == D(2017, 6, 27, 0, 0)
    assert got.remainder.endswith("a la primera")
