"""A week that "of" or its name makes a calendar week is no length of 7 days.

Most requests are from the MASSIVE corpus (Amazon Science, 1.1).
Anchor: Wednesday 10 June 2026, 09:00.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event

ANCHOR = datetime(2026, 6, 10, 9)
WEEK = timedelta(days=7)


@pytest.mark.parametrize("lang, text", [
    ("en", "what day of the week is halloween"),
    ("en", "at the end of the week"),
    ("en", "book of the week"),
    ("fr", "quel jour de la semaine est le quinze mars"),
    ("fr", "la semaine dernière j'étais malade"),
    ("fr", "météo pour la semaine prochaine à paris"),
    ("es", "a mediados de la semana"),
    ("es", "qué tengo en el calendario la semana que viene"),
    ("it", "in che giorno della settimana è halloween"),
    ("it", "la settimana scorsa"),
    ("nl", "het einde van de week"),
    ("de", "das ende der woche"),
    ("pt", "a semana que vem inteira"),
    ("ca", "la setmana vinent"),
])
def test_a_calendar_week_is_no_length(lang, text):
    assert extract_duration(text, lang, anchor=ANCHOR) is None


@pytest.mark.parametrize("lang, text, length", [
    ("en", "what is the forecast for the week", WEEK),
    ("en", "a week from the wedding", WEEK),
    ("fr", "toute la semaine", WEEK),
    ("fr", "pendant la semaine", WEEK),
    ("fr", "deux jours de la semaine", timedelta(days=2)),
    ("es", "muestra el tiempo para la semana", WEEK),
    ("es", "la semana entera", WEEK),
    ("es", "tres días de la semana que viene", timedelta(days=3)),
    ("it", "tutta la settimana", WEEK),
    ("nl", "ik ben de week weg", WEEK),
    ("nl", "gedurende de week", WEEK),
    ("de", "wetter für die woche", WEEK),
    ("pt", "passei a semana em lisboa", WEEK),
])
def test_a_length_stays(lang, text, length):
    assert extract_duration(text, lang, anchor=ANCHOR).duration == length


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "august fifteenth is what day of the week",
     datetime(2026, 8, 15), datetime(2026, 8, 16)),
    ("es", "reunión lunes de la semana que viene",
     datetime(2026, 6, 15), datetime(2026, 6, 16)),
    ("fr", "réunion avec joe la semaine prochaine mardi",
     datetime(2026, 6, 16), datetime(2026, 6, 17)),
    ("it", "incontro con giovanni martedì della settimana prossima",
     datetime(2026, 6, 16), datetime(2026, 6, 17)),
])
def test_the_event_lasts_its_day(lang, text, start, end):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert (event.span.start, event.span.end, event.duration) == (start, end, None)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2617")
@pytest.mark.parametrize("lang, text", [
    ("en", "the trip takes the best part of the week"),
    ("en", "the length of the week off is fine"),
    ("fr", "j'ai besoin de la semaine pour finir"),
    ("fr", "je rêve de la semaine à la mer"),
    ("fr", "la semaine passée à la mer était belle"),
    ("es", "la duración de la semana de vacaciones"),
    ("nl", "ik geniet van de week vakantie"),
    ("it", "ho bisogno della settimana per finire"),
    ("it", "la durata della settimana di ferie"),
])
def test_a_length_behind_of(lang, text):
    length = extract_duration(text, lang, anchor=ANCHOR)
    assert length is not None and length.duration == WEEK


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2618")
def test_the_weekday_question_of_halloween():
    event = extract_event("que día de la semana es halloween", "es", anchor=ANCHOR)
    assert event is not None
    assert (event.span.start, event.span.end) == (
        datetime(2026, 10, 31), datetime(2026, 11, 1))
