# -*- coding: utf-8 -*-
"""A recurrence repeats after a whole number of periods.

RFC 5545 section 3.3.10: INTERVAL and COUNT are positive integers ("1*DIGIT"),
so "every two and a half days" has no rule.  "Every 2 days" is a different
statement and no approximation of it.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2026, 12, 9, 10, 0)


@pytest.mark.parametrize("text,lang", [
    ("hver to og en halv dag", "da"),
    ("hver en og en halv uge", "da"),
    ("hver halvanden uge", "da"),
    ("hver halvannen uke", "nb"),
    ("kvar to og ein halv dag", "nn"),
    ("varje en och en halv vecka", "sv"),
    ("elke twee en een half dagen", "nl"),
    ("elke anderhalve week", "nl"),
    ("alle zwei und ein halb tage", "de"),
    ("alle zweieinhalb tage", "de"),
    ("her iki buçuk gün", "tr"),
    ("setiap dua setengah hari", "id"),
    ("setiap dua setengah hari", "ms"),
    ("כל שתיים וחצי ימים", "he"),
    ("joka kaksi ja puoli päivää", "fi"),
    ("каждые два с половиной дня", "ru"),
    ("हर ढाई दिन", "hi"),
    ("de 2,5 em 2,5 dias", "pt"),
    ("every two and a half days", "en"),
    ("every two days and a half", "en"),
    ("every 2.5 weeks on monday", "en"),
    ("every 2.5 years on christmas", "en"),
    ("every 2.5 years on july 4", "en"),
    ("every 2.25 days", "en"),
    ("de 2 em 2,5 dias", "pt"),
])
def test_a_fraction_of_a_period_is_no_interval(text, lang):
    assert extract_recurrence(text, lang, ANCHOR) is None


def test_a_fraction_is_no_count_of_occurrences():
    res = extract_recurrence("every monday 2.5 times", "en", ANCHOR)
    assert res is None or res[0].count is None


@pytest.mark.parametrize("text,lang,rule", [
    ("every two days", "en", "FREQ=DAILY;INTERVAL=2"),
    ("every 2.0 days", "en", "FREQ=DAILY;INTERVAL=2"),
    ("hver anden uge", "da", "FREQ=WEEKLY;INTERVAL=2"),
    ("every monday 3 times", "en", "FREQ=WEEKLY;COUNT=3;BYDAY=MO"),
    ("take a pill every 1.5 hours and call me every monday", "en",
     "FREQ=WEEKLY;BYDAY=MO"),
    ("der bus fährt alle 7,5 minuten jeden tag", "de", "FREQ=DAILY"),
])
def test_a_whole_interval_is_a_rule(text, lang, rule):
    assert str(extract_recurrence(text, lang, ANCHOR)[0]) == rule
