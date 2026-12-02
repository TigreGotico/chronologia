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
])
def test_a_clause_opening_day_times_its_clock(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert got.span.start.datetime() == expected


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "Monday he said at 3 o'clock he left", datetime(2017, 7, 3, 0, 0)),
    ("en", "Monday I said, at 3 o'clock", datetime(2017, 7, 3, 0, 0)),
    ("en", "Monday, but at 3 o'clock I rest", datetime(2017, 7, 3, 0, 0)),
    ("en", "today I rest, the meeting was at 9 yesterday", datetime(2017, 6, 27, 0, 0)),
    ("en", "Tomorrow. The meeting is at 9.", datetime(2017, 6, 28, 0, 0)),
    ("fr", "Lundi il a dit : à 3 heures je pars", datetime(2017, 7, 3, 0, 0)),
    ("fr", "Lundi je travaille et à 10 heures je dors", datetime(2017, 7, 3, 0, 0)),
    ("fr", "Demain je dors 8 heures", datetime(2017, 6, 28, 0, 0)),
    ("fr", "ce soir pendant 2 heures", datetime(2017, 6, 27, 18, 0)),
    ("de", "Am Montag sagte er, um 3 Uhr ging er", datetime(2017, 7, 3, 0, 0)),
    ("de", "Montag, aber um 3 Uhr ruhe ich", datetime(2017, 7, 3, 0, 0)),
    ("nl", "maandag zei hij om 3 uur te vertrekken", datetime(2017, 7, 3, 0, 0)),
    ("pt", "Na segunda-feira ele disse que às 3 horas saía", datetime(2017, 7, 3, 0, 0)),
    ("pt", "Hoje descanso, a reunião foi às 9 ontem", datetime(2017, 6, 27, 0, 0)),
    ("es", "El lunes dijo que a las 3 salía", datetime(2017, 7, 3, 0, 0)),
    ("it", "Lunedì ha detto che alle 3 usciva", datetime(2017, 7, 3, 0, 0)),
])
def test_two_clauses_keep_the_day_alone(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got.span.start.datetime() == expected
