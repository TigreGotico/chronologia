"""Dutch "zijn", "haar", "hun" and "ons" before "morgen" are the verb "are" and the pronouns
"her", "them" and "us", so "morgen" is tomorrow.  They are possessives only before the land
measure ("hun morgen grasland").  Anchor: Monday 2026-06-01 09:00.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 1, 9, 0)

ROWS = [
    ("we zijn morgen thuis", (2, 0), "we zijn thuis"),
    ("de winkels zijn morgen dicht", (2, 0), "de winkels zijn dicht"),
    ("kun je ons morgen bellen", (2, 0), "kun je ons bellen"),
    ("hij belt haar morgen", (2, 0), "hij belt haar"),
    ("ik geef hun morgen het boek", (2, 0), "ik geef hun het boek"),
    ("herinner ons morgen aan de vergadering", (2, 0), "herinner ons aan de vergadering"),
    ("de kinderen zijn morgen vrij", (2, 0), "de kinderen zijn vrij"),
    ("bel ons morgen om 10 uur", (2, 10), "bel ons"),
    ("ik zie haar morgen om 9 uur", (2, 9), "ik zie haar"),
    ("wij zijn morgenochtend thuis", (2, 6), "wij zijn thuis"),
    # Tatoeba
    ("Zal er zon zijn morgen?", (2, 0), "Zal er zon zijn"),
    ("Mijn oom komt ons morgen een bezoek brengen.", (2, 0),
     "Mijn oom komt ons een bezoek brengen"),
    ("Heeft u tijd om ons morgen te helpen?", (2, 0), "Heeft u tijd om ons te helpen"),
    ("Bel haar morgen op.", (2, 0), "Bel haar op"),
]


@pytest.mark.parametrize("text, start, remainder", ROWS)
def test_extract_timespan(text, start, remainder):
    got = extract_timespan(text, "nl", ANCHOR)
    assert got is not None
    assert (got.span.start.day, got.span.start.hour) == start
    assert got.remainder.rstrip(".?") == remainder


@pytest.mark.parametrize("text, start, remainder", ROWS)
def test_extract_timespans(text, start, remainder):
    starts = [got.span.start for got in extract_timespans(text, "nl", ANCHOR)]
    assert [(s.day, s.hour) for s in starts] == [start]


def test_two_days():
    text = "de kinderen zijn morgen en overmorgen vrij"
    assert [got.span.start.day for got in extract_timespans(text, "nl", ANCHOR)] == [2, 3]
    assert extract_timespan(text, "nl", ANCHOR).span.start.day == 2


@pytest.mark.parametrize("text", [
    "Hun morgen grasland ligt naast de rivier.",
    "zijn morgen weiland",
    "haar laatste morgen bouwland",
    "mijn morgen begon slecht",
    "onze morgen was druk",
])
def test_the_noun_is_no_date(text):
    assert extract_timespan(text, "nl", ANCHOR) is None


@pytest.mark.parametrize("text, lang", [
    ("ich sehe ihren morgen", "de"),
    ("wir sehen ihr morgen beim Tanzen zu", "de"),
    ("kommt ihr morgen", "de"),
    ("die Läden sind morgen zu", "de"),
    ("ich hole seinen morgen ab", "de"),
    ("jeg ser hans i morgen", "da"),
    ("vi møter vår venn i morgen", "nb"),
    ("ring vår kund imorgon", "sv"),
    ("je leur parle demain", "fr"),
    ("la chiamo domani", "it"),
    ("la llamo mañana", "es"),
    ("ela o encontra amanhã", "pt"),
    ("call her tomorrow", "en"),
])
def test_a_pronoun_before_tomorrow_in_other_languages(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert got.span.start.isoformat()[:10] == "2026-06-02"
    assert "2026-06-02" in [g.span.start.isoformat()[:10]
                            for g in extract_timespans(text, lang, ANCHOR)]


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2310")
@pytest.mark.parametrize("text, lang", [
    ("la vedo d'estate", "it"),
    ("loro partono d'estate", "it"),
    ("os vejo de verão", "pt"),
    ("els veig d'estiu", "ca"),
    ("elle les vend d'été", "fr"),
])
def test_a_pronoun_before_a_verb_and_a_season(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None and got.span.start.isoformat()[:10] == "2026-06-01"


@pytest.mark.parametrize("text, lang", [
    ("zal er om half zes in de avond zonsondergang zijn morgen", "nl"),
    ("om half zes in de avond is het donker morgen", "nl"),
    ("um halb sechs am Abend ist es dunkel morgen", "de"),
])
def test_a_day_behind_other_words_leaves_the_part_of_the_day_to_the_clock(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert (got.span.start.hour, got.span.start.minute) == (17, 30)
    assert "avond" not in got.remainder and "Abend" not in got.remainder
