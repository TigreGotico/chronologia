# -*- coding: utf-8 -*-
"""A numbered day "of the month" behind "every" is a day of each month:
"tous les 24 du mois" is no step of 24 months.
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_recurrence
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 6, 1, 9)


def _rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got and got.recurrence.to_string().removeprefix("FREQ=")


@pytest.mark.parametrize("day", (1, 2, 5, 12, 24, 31))
@pytest.mark.parametrize("lang,text", [
    ("fr", "tous les {} du mois"), ("fr", "chaque {} du mois"),
    ("it", "ogni {} del mese"), ("it", "tutti i {} del mese"),
    ("de", "jeden {}. des Monats"), ("de", "jeden {}. im Monat"),
    ("es", "cada {} del mes"), ("es", "todos los {} del mes"),
    ("pt", "todos os {} do mês"), ("ca", "cada {} del mes"),
    ("gl", "cada {} do mes"), ("ast", "cada {} del mes"),
    ("oc", "cada {} del mes"),
])
def test_a_numbered_day_of_the_month(lang, text, day):
    assert _rule(text.format(day), lang) == f"MONTHLY;BYMONTHDAY={day}"


@pytest.mark.parametrize("lang,text", [
    ("fr", "tous les 24 du mois à 9h"), ("fr", "à 9h tous les 24 du mois"),
    ("it", "ogni 24 del mese alle 9"),
    ("de", "jeden 24. des Monats um 9 Uhr"),
])
def test_the_first_date_is_that_day(lang, text):
    assert _rule(text, lang) == "MONTHLY;BYMONTHDAY=24;BYHOUR=9"
    got = extract_event(text, lang, ANCHOR)
    assert got.span.start == AstroDate(2026, 6, 24, 9, 0)


@pytest.mark.parametrize("lang,text", [
    ("fr", "tous les 32 du mois"), ("it", "ogni 32 del mese"),
    ("de", "jeden 32. des Monats"), ("es", "cada 32 del mes"),
    ("ast", "cada 32 del mes"), ("oc", "cada 32 del mes"),
])
def test_no_month_has_that_day(lang, text):
    assert _rule(text, lang) is None


@pytest.mark.parametrize("lang,text,rule", [
    ("fr", "tous les 2 mois", "MONTHLY;INTERVAL=2"),
    ("fr", "tous les 24 mois", "MONTHLY;INTERVAL=24"),
    ("fr", "tous les 24 jours", "DAILY;INTERVAL=24"),
    ("fr", "toutes les 2 semaines", "WEEKLY;INTERVAL=2"),
    ("it", "ogni 3 mesi", "MONTHLY;INTERVAL=3"),
    ("it", "ogni 24 giorni", "DAILY;INTERVAL=24"),
    ("de", "alle 2 Monate", "MONTHLY;INTERVAL=2"),
    ("de", "jeden 2. Monat", "MONTHLY;INTERVAL=2"),
    ("ast", "cada 2 meses", "MONTHLY;INTERVAL=2"),
    ("oc", "cada 2 meses", "MONTHLY;INTERVAL=2"),
    ("it", "ogni secondo lunedì del mese", "MONTHLY;BYDAY=2MO"),
    ("de", "jeden 2. Montag des Monats", "MONTHLY;BYDAY=2MO"),
])
def test_a_count_before_its_unit(lang, text, rule):
    assert _rule(text, lang) == rule
