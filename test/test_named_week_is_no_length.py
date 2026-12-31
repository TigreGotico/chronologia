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
    ("de", "die letzte woche"),
    ("pt", "a semana que vem inteira"),
    ("ca", "la setmana vinent"),
    ("da", "slutningen af den uge"),
    ("nb", "slutten av den uken"),
    ("nn", "slutten av den veka"),
    ("sv", "slutet av den veckan"),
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
    # "in the week", the same words as "of the week"
    ("de", "urlaub in der woche ab dem 6. juli", WEEK),
    ("de", "nach der woche urlaub", WEEK),
    ("de", "während der woche", WEEK),
    ("pt", "passei a semana em lisboa", WEEK),
    # "in that week", with a word that is also "of"
    ("da", "ferie i den uge", WEEK),
    ("nb", "jeg er borte i den uken", WEEK),
    ("nn", "ferie i den veka", WEEK),
    ("sv", "jag är borta i den veckan", WEEK),
    ("sv", "jag är borta på den veckan", WEEK),
    ("cs", "dovolená v ten týden", WEEK),
])
def test_a_length_stays(lang, text, length):
    assert extract_duration(text, lang, anchor=ANCHOR).duration == length


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "august fifteenth is what day of the week",
     datetime(2026, 8, 15), datetime(2026, 8, 16)),
    ("en", "book a room from thursday until the end of the week",
     datetime(2026, 6, 11), datetime(2026, 6, 15)),
    ("en", "book a room from friday through the end of the week",
     datetime(2026, 6, 12), datetime(2026, 6, 15)),
    ("es", "reunión lunes de la semana que viene",
     datetime(2026, 6, 15), datetime(2026, 6, 16)),
    ("fr", "réunion avec joe la semaine prochaine mardi",
     datetime(2026, 6, 16), datetime(2026, 6, 17)),
    ("it", "incontro con giovanni martedì della settimana prossima",
     datetime(2026, 6, 16), datetime(2026, 6, 17)),
])
def test_the_event_ends_on_its_own_day(lang, text, start, end):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert (event.span.start, event.span.end, event.duration) == (start, end, None)


@pytest.mark.parametrize("lang, text", [
    ("de", "urlaub in der woche ab dem 6. juli"),
    ("da", "ferie i den uge fra den 6. juli"),
    ("da", "ferie i den uge der starter den 6. juli"),
    ("nb", "ferie i den uken fra 6. juli"),
    ("nn", "ferie i den veka frå 6. juli"),
    ("sv", "semester i den veckan från den 6 juli"),
])
def test_a_week_of_leave_lasts_the_week(lang, text):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert (event.span.start, event.span.end, event.duration) == (
        datetime(2026, 7, 6), datetime(2026, 7, 13), WEEK)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2620")
@pytest.mark.parametrize("text", [
    "das ende der woche",
    "welcher tag der woche ist heiligabend",
    "termin am freitag der woche",
])
def test_a_german_genitive_week_is_no_length(text):
    assert extract_duration(text, "de", anchor=ANCHOR) is None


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
    ("en", "instead of the week in rome"),
    ("es", "disfruta de la semana de vacaciones"),
    # the whole of the week
    ("en", "book a room from monday for all of the week"),
    ("en", "i am away for the whole of the week"),
    ("en", "book a room from monday for the duration of the week"),
    ("fr", "vacances à partir de lundi pour la durée de la semaine"),
    ("fr", "réserve une chambre à partir de lundi pour l'ensemble de la semaine"),
    ("fr", "vacances au cours de la semaine du 6 juillet"),
    ("es", "habitación desde el lunes por la duración de la semana"),
    ("es", "habitación desde el lunes para la totalidad de la semana"),
    ("es", "vacaciones a lo largo de la semana del 6 de julio"),
    ("it", "vacanza a partire da lunedì per la durata della settimana"),
    ("it", "vacanza nel corso della settimana del 6 luglio"),
    ("nl", "kamer vanaf maandag voor de duur van de week"),
    ("nl", "vakantie in de loop van de week vanaf maandag"),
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


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2630")
@pytest.mark.parametrize("text", [
    "book a room from monday through the end of the week",
    "book a room from monday until the end of the week",
    "vacation from monday to the end of the week",
    "vacation starting monday the rest of the week",
])
def test_an_event_to_the_end_of_the_week(text):
    event = extract_event(text, "en", anchor=ANCHOR)
    assert (event.span.start, event.span.end) == (
        datetime(2026, 6, 15), datetime(2026, 6, 22))
