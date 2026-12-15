"""A singular weekend with an article names one weekend, not a weekly rule."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence
from chronologia.events import extract_event

ANCHOR = datetime(2026, 12, 16, 10)  # a Wednesday

ONE_WEEKEND = [
    ("de", "Erinnere mich am Wochenende daran, den Müll rauszubringen"),
    ("de", "Termin am Wochenende um 15 Uhr"),
    ("nl", "op weekend naar Parijs"),
    ("fr", "le week-end prochain"),
    ("fr", "le week-end dernier nous étions à Lyon"),
    ("es", "el fin de semana pasado"),
    ("es", "recuérdame el fin de semana que tengo que llamar"),
    ("pt", "no fim de semana que vem"),
    ("pt", "vou ao Porto no fim de semana"),
    ("pt", "choveu todo o fim de semana passado"),
    ("pt", "vou trabalhar todo o fim de semana"),
    ("pt-BR", "vou viajar todo o fim de semana"),
]


@pytest.mark.parametrize("lang,text", ONE_WEEKEND)
def test_one_weekend_is_not_a_rule(lang, text):
    assert extract_recurrence(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text", [
    ("es", "cena el fin de semana pasado"),
    ("fr", "dîner le week-end dernier"),
    ("pt", "jantar no fim de semana passado"),
    ("pt", "choveu todo o fim de semana passado"),
])
def test_an_event_last_weekend_keeps_its_date(lang, text):
    event = extract_event(text, lang, ANCHOR)
    assert event.recurrence is None
    start = event.span.start
    assert (start.year, start.month, start.day) == (2026, 12, 12)


@pytest.mark.parametrize("text", ["on weekends at 9", "on weekend at 9"])
def test_english_on_weekends_is_a_rule(text):
    rule, rest = extract_recurrence(text, "en", ANCHOR)
    assert rule.to_string() == "FREQ=WEEKLY;BYDAY=SA,SU;BYHOUR=9"
    assert rest == ""
