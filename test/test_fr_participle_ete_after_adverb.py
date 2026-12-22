"""fr «été» after "avoir" and one adverb is the participle of "être".

Anchor: Saturday 2026-10-24 13:00. The next 15 May is 2027-05-15; the summer
of 2026 runs from 1 June to 1 September, the summer of 2027 a year later.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 10, 24, 13)

NO_DATE = [
    "Ma voisine a toujours été passionnée par les orchidées sauvages.",
    "Mon frère a toujours été fasciné par les volcans.",
    "Il n'a jamais été aussi heureux.",
    "Elle n'a pas été prévenue.",
    "Nous avons souvent été en retard.",
    "Il avait déjà été malade.",
    "Il a enfin été reçu.",
]

DATES = [
    ("Il a vraiment été là le 15 mai.", (2027, 5, 15), (2027, 5, 16)),
    ("Elle n'a pas été là le 15 mai.", (2027, 5, 15), (2027, 5, 16)),
    ("Il a déjà été en vacances l'été dernier.", (2026, 6, 1), (2026, 9, 1)),
    ("Il a toujours voulu partir l'été prochain.", (2027, 6, 1), (2027, 9, 1)),
    ("On part toujours en été 2027.", (2027, 6, 1), (2027, 9, 1)),
    ("Cet été a été chaud.", (2026, 6, 1), (2026, 9, 1)),
    ("Il a plu cet été.", (2026, 6, 1), (2026, 9, 1)),
    ("Il y a encore l'été prochain.", (2027, 6, 1), (2027, 9, 1)),
]


@pytest.mark.parametrize("text", NO_DATE)
def test_the_participle_names_no_time(text):
    assert extract_timespan(text, "fr", ANCHOR) is None


@pytest.mark.parametrize("text,start,end", DATES)
def test_the_date_beside_it_stays(text, start, end):
    got = extract_timespan(text, "fr", ANCHOR)
    assert got is not None
    assert (got.span.start, got.span.end) == (AstroDate(*start), AstroDate(*end))
