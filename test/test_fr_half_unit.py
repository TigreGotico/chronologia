"""French half of a unit: "une demi-heure", "un demi-siècle".

numtag can read "une demi" before a hyphen and a unit as one FRACTION
mention of 0.5, or "une" alone as the article.  The ``numbers``
fixture runs each test on the installed numtag and on a fake that gives the
first reading, so each value holds for both readings.
"""
import re
from datetime import datetime, timedelta

import pytest
from numtag import Form, Kind, NumberMention, Part, Reason, Role

from chronologia import extract_duration, extract_timespan
from chronologia.extract import numlayer, pipeline

ANCHOR = datetime(2026, 12, 4, 10, 0)
_HALF_UNIT = re.compile(r"\b(?:(une?) )?(demi)-(?:heure|minute|seconde|siècle)\b",
                        re.IGNORECASE)


def _half_unit_mentions(text, lang, real=numlayer.tag_numbers):
    """The mentions of ``text``, with each half before a unit read as one
    FRACTION mention of 0.5."""
    found = list(real(text, lang))
    for m in _HALF_UNIT.finditer(text):
        start = m.start(1) if m.group(1) else m.start(2)
        span = (start, m.end(2))
        found = [f for f in found if not span[0] <= f.char_span[0] < span[1]]
        half = (m.start(2), m.end(2))
        if m.group(1):
            count = (m.start(1), m.end(1))
            parts = (Part(role=Role.COUNT, char_span=count, text=m.group(1),
                          value="1"),
                     Part(role=Role.DENOMINATOR, char_span=half, text=m.group(2),
                          value="2"))
        else:
            parts = (Part(role=Role.HALF, char_span=half, text=m.group(2),
                          value="0.5"),)
        found.append(NumberMention(
            char_span=span, text=text[span[0]:span[1]], value="0.5",
            kind=Kind.FRACTION, form=Form.WORDS, gender=None,
            confidence=1.0 if m.group(1) else 0.4, number_scale=None,
            reasons=frozenset() if m.group(1) else frozenset({Reason.HOMOGRAPH}),
            parts=parts, lang=found[0].lang if found else "fr"))
    return sorted(found, key=lambda f: f.char_span)


@pytest.fixture(params=["numtag", "half_fraction"])
def numbers(request, monkeypatch):
    # the fold cache keys on the tokens, and a token compares without its mention
    monkeypatch.setattr(pipeline, "_FOLD_CACHE", {})
    numlayer.mentions.cache_clear()
    if request.param == "half_fraction":
        monkeypatch.setattr(numlayer, "tag_numbers", _half_unit_mentions)
    yield request.param
    numlayer.mentions.cache_clear()


@pytest.mark.parametrize("text, start, remainder", [
    ("dans une demi-heure", datetime(2026, 12, 4, 10, 30), ""),
    ("dans une demi heure", datetime(2026, 12, 4, 10, 30), ""),
    ("il y a une demi-heure", datetime(2026, 12, 4, 9, 30), ""),
    ("DANS UNE DEMI-HEURE", datetime(2026, 12, 4, 10, 30), ""),
    ("rendez-vous dans une demi-heure à la gare",
     datetime(2026, 12, 4, 10, 30), "rendez-vous à la gare"),
    ("dans une demi-minute", datetime(2026, 12, 4, 10, 0, 30), ""),
    ("il y a une demi-minute", datetime(2026, 12, 4, 9, 59, 30), ""),
    ("dans une demi-heure et dix minutes", datetime(2026, 12, 4, 10, 40), ""),
    ("une demi-heure avant midi", datetime(2026, 12, 4, 11, 30), ""),
    ("dans un demi-siècle", datetime(2076, 12, 4, 10, 0), ""),
    ("il y a un demi-siècle", datetime(1976, 12, 4, 10, 0), ""),
    ("à trois heures et demie", datetime(2026, 12, 4, 15, 30), ""),
    ("dans une heure et demie", datetime(2026, 12, 4, 11, 30), ""),
    ("demain à midi et demi", datetime(2026, 12, 5, 12, 30), ""),
])
def test_half_unit_offset(numbers, text, start, remainder):
    got = extract_timespan(text, "fr", ANCHOR)
    assert got.span.start == start
    assert got.remainder == remainder


@pytest.mark.parametrize("text", ["la demi-heure", "à la demi"])
def test_no_date(numbers, text):
    assert extract_timespan(text, "fr", ANCHOR) is None


@pytest.mark.parametrize("text, seconds", [
    ("pendant une demi-heure", 1800),
    ("dans une demi-minute", 30),
    # a count with a half stays one number
    ("dans deux et demi jours", 216000),
    ("dans deux et demie heures", 9000),
])
def test_half_unit_duration(numbers, text, seconds):
    assert extract_duration(text, "fr").duration == timedelta(seconds=seconds)


def test_fake_gives_the_fraction(numbers):
    found = numlayer.mentions("dans une demi-heure", "fr")
    if numbers == "half_fraction":
        assert [(m.text, m.value, m.kind) for m in found] == [
            ("une demi", "0.5", Kind.FRACTION)]


@pytest.mark.parametrize("text, lang, seconds", [
    ("hace tres y media horas", "es", 12600),
    ("tra due e mezza ore", "it", 9000),
    ("dins doas e mièja oras", "oc", 9000),
    ("dentro de tres cuartos horas", "es", 2700),
])
def test_count_with_a_fraction_stays_a_number(text, lang, seconds):
    assert extract_duration(text, lang).duration.total_seconds() == seconds
