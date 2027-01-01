"""Lone day-part words with no reading yet, pinned as strict xfails.

Anchor: Tuesday 2023-06-27 13:04.  Bands: CLDR 47, de morgen [05:00, 10:00).
"""
from datetime import datetime, timedelta

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2023, 6, 27, 13, 4)
TODAY = ANCHOR.replace(hour=0, minute=0)
#: the morning of the anchor day has ended (ruling 28)
NEXT_MORNING = TODAY + timedelta(days=1, hours=5)


def _start(text, lang):
    r = extract_timespan(text, lang, anchor=ANCHOR)
    assert r is not None
    s = r.span.start
    return datetime(s.year, s.month, s.day, s.hour, s.minute)


def test_de_am_morgen_is_the_morning():
    assert _start("Am Morgen hat mich meine Schwester angerufen", "de") == NEXT_MORNING


def test_de_in_der_frueh_is_the_morning():
    assert _start("Ausgerechnet in der Früh ist mir das Wechselgeld unter die Theke gerollt", "de") == NEXT_MORNING

