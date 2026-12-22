# -*- coding: utf-8 -*-
"""A phrase that names one whole week, right before or after a weekday range,
scopes the range to that week.

Gold is calendar arithmetic from the anchors, 2026-11-29 (a Sunday) and
2026-12-02 (a Wednesday).  Next week starts on Monday 2026-11-30 from the
Sunday and on Monday 2026-12-07 from the Wednesday; a span ends at midnight
after its last day.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

SUNDAY = datetime(2026, 11, 29)
WEDNESDAY = datetime(2026, 12, 2)


def read(text, lang, anchor):
    got = extract_timespan(text, lang, anchor)
    assert got is not None, text
    s, e = got.span.start, got.span.end
    return date(s.year, s.month, s.day), date(e.year, e.month, e.day), got.remainder


# Thursday and Friday of next week, from the Wednesday
THU_FRI = (date(2026, 12, 10), date(2026, 12, 12), "")

BEFORE = [
    ("en", "next week from thursday to friday"),
    ("es", "la próxima semana de jueves a viernes"),
    ("fr", "la semaine prochaine du jeudi au vendredi"),
    ("pt-PT", "na próxima semana de quinta a sexta"),
    ("pt-BR", "na semana que vem de quinta a sexta"),
    ("it", "la settimana prossima da giovedì a venerdì"),
    ("de", "nächste Woche von Donnerstag bis Freitag"),
    ("nl", "volgende week van donderdag tot vrijdag"),
    ("ca", "la setmana vinent de dijous a divendres"),
    ("gl", "a semana que vén de xoves a venres"),
]


@pytest.mark.parametrize("lang,text", BEFORE)
def test_week_before_range(lang, text):
    assert read(text, lang, WEDNESDAY) == THU_FRI


@pytest.mark.parametrize("lang,text", [
    ("en", "from thursday to friday next week"),
    ("es", "de jueves a viernes la próxima semana"),
    ("fr", "du jeudi au vendredi la semaine prochaine"),
    ("pt-PT", "de quinta a sexta na próxima semana"),
    ("it", "da giovedì a venerdì la settimana prossima"),
    ("de", "von Donnerstag bis Freitag nächste Woche"),
    ("nl", "van donderdag tot vrijdag volgende week"),
    ("ca", "de dijous a divendres la setmana vinent"),
    ("gl", "de xoves a venres a semana que vén"),
])
def test_week_after_range(lang, text):
    assert read(text, lang, WEDNESDAY) == THU_FRI


@pytest.mark.parametrize("lang,text", [
    ("en", "next week from monday to friday"),
    ("es", "la próxima semana de lunes a viernes"),
    ("es-CO", "la próxima semana del lunes al viernes"),
    ("fr", "la semaine prochaine du lundi au vendredi"),
    ("pt-PT", "na próxima semana de segunda a sexta"),
    ("it", "la settimana prossima da lunedì a venerdì"),
    ("de", "nächste Woche von Montag bis Freitag"),
    ("nl", "volgende week van maandag tot vrijdag"),
    ("ca", "la setmana vinent de dilluns a divendres"),
    ("gl", "a semana que vén de luns a venres"),
])
@pytest.mark.parametrize("anchor,monday", [(SUNDAY, date(2026, 11, 30)),
                                           (WEDNESDAY, date(2026, 12, 7))])
def test_monday_to_friday_of_next_week(lang, text, anchor, monday):
    start, end, rem = read(text, lang, anchor)
    assert (start, end, rem) == (monday, date.fromordinal(monday.toordinal() + 5), "")


def test_last_week_scopes_the_range():
    assert read("last week from monday to friday", "en", WEDNESDAY) == (
        date(2026, 11, 23), date(2026, 11, 28), "")


@pytest.mark.parametrize("lang,text,expected", [
    ("en", "from thursday to friday", (date(2026, 12, 3), date(2026, 12, 5), "")),
    ("es", "de jueves a viernes", (date(2026, 12, 3), date(2026, 12, 5), "")),
    ("fr", "du jeudi au vendredi", (date(2026, 12, 3), date(2026, 12, 5), "")),
    ("en", "next week", (date(2026, 12, 7), date(2026, 12, 14), "")),
    ("en", "next week. from thursday to friday",
     (date(2026, 12, 3), date(2026, 12, 5), "next week")),
    ("en", "from thursday to friday. next week",
     (date(2026, 12, 3), date(2026, 12, 5), "next week")),
    ("es", "de jueves a viernes. la próxima semana",
     (date(2026, 12, 3), date(2026, 12, 5), "la próxima semana")),
    ("en", "next week from thursday to friday at 5 pm",
     (date(2026, 12, 3), date(2026, 12, 4), "next week")),
])
def test_unscoped_readings_stay(lang, text, expected):
    assert read(text, lang, WEDNESDAY) == expected
