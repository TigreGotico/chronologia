"""``extract_timespans`` drops a mention only when the negation or exclusion
governs it: "do not forget the meeting tomorrow" names tomorrow.

Said on Tuesday 27 June 2017 at 14:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespans


def mentions(text, lang):
    return [(m.span.start_datetime, m.span.end_datetime) for m in
            extract_timespans(text, lang, datetime(2017, 6, 27, 14, 4))]


def day(month, number):
    start = datetime(2017, month, number)
    return start, start + timedelta(days=1)


@pytest.mark.parametrize("lang, text, date", [
    ("en", "no problem, see you tomorrow", (6, 28)),
    ("en", "i am not free tomorrow", (6, 28)),
    ("en", "i can not sleep and on friday i travel", (6, 30)),
    ("en", "everyone except bob comes on friday", (6, 30)),
    ("en", "more than ten people come on friday", (6, 30)),
    ("en", "no wait, tuesday", (6, 27)),
    ("es", "no olvides la reunión de mañana", (6, 28)),
    ("de", "vergiss nicht das Treffen am Freitag", (6, 30)),
    ("de", "ich habe keine Zeit, wir sehen uns am Freitag", (6, 30)),
    ("fr", "n'oublie pas la réunion de demain", (6, 28)),
    ("it", "non dimenticare la riunione di domani", (6, 28)),
    ("pt", "não esqueça a reunião de amanhã", (6, 28)),
])
def test_a_negation_of_other_words_keeps_the_mention(lang, text, date):
    assert mentions(text, lang) == [day(*date)]


def test_a_count_behind_a_negation_keeps_the_mention():
    assert mentions("do not invite 5 people tomorrow", "en") == [day(6, 28)]


def test_a_clock_behind_a_far_negation():
    assert mentions("do not forget the meeting tomorrow at 9 am", "en") \
        == [(datetime(2017, 6, 28, 9), datetime(2017, 6, 28, 9, 1))]


@pytest.mark.parametrize("lang, text", [
    ("en", "not tomorrow"),
    ("en", "it is not tomorrow"),
    ("en", "not on friday"),
    ("en", "any day but friday"),
    ("en", "every day except friday"),
    ("en", "not from monday to friday"),
    ("de", "jeden Tag außer Freitag"),
    ("fr", "tous les jours sauf le lundi"),
    ("it", "tutti i giorni tranne lunedì"),
    # the list reads only the end of these ranges
    ("en", "every day except from the 5th to the 10th of july"),
    ("en", "every day except july 5 to 10"),
    ("en", "every day except between 12 and 2 pm"),
    ("en", "except between 9 and 5 tomorrow"),
    ("es", "todos los días salvo del 5 al 10 de julio"),
    ("fr", "tous les jours sauf du 5 au 10 juillet"),
    ("fr", "tous les jours sauf de 12 à 14 heures"),
    ("pt", "todos os dias exceto de 5 a 10 de julho"),
    ("it", "tutti i giorni tranne dalle 12 alle 14"),
    ("de", "täglich außer zwischen 12 und 14 Uhr"),
])
def test_a_governed_mention_is_dropped(lang, text):
    assert mentions(text, lang) == []


@pytest.mark.parametrize("lang, text", [
    ("es", "no mañana, el viernes"),
    ("fr", "pas demain, vendredi"),
    ("de", "nicht morgen, sondern am Freitag"),
    ("pt", "não amanhã, sexta"),
])
def test_only_the_governed_mention_is_dropped(lang, text):
    assert mentions(text, lang) == [day(6, 30)]


def test_an_excluded_day_leaves_the_next_clock():
    assert mentions("except on sunday, tomorrow at 9", "en") \
        == [(datetime(2017, 6, 28, 9), datetime(2017, 6, 28, 9, 1))]
