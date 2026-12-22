"""fr: a bare part of the day after a noun and «de» names a kind, not a time.

«Une infirmière de nuit» is a night nurse.  A date or a clock beside the
phrase keeps its own reading.  Anchor: Tuesday 2017-06-27 13:04; each value is
hand arithmetic (the fr evening band is 18:00 to 24:00, the night 00:00 to
04:00).
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)

NO_DATE = [
    "Pour une infirmière de nuit, la journée de travail semble interminable.",
    "Le gardien de nuit dort.",
    "Mon équipe de nuit arrive.",
    "Elle a acheté une table de nuit.",
]

DATES = [
    ("Le train de nuit part demain soir.", (2017, 6, 28, 18), (2017, 6, 29)),
    ("Les oiseaux de nuit chantent le 3 mai.", (2018, 5, 3), (2018, 5, 4)),
    ("Le service de nuit commence à 22h.", (2017, 6, 27, 22), (2017, 6, 27, 22, 1)),
    ("Le 3 mai de nuit.", (2018, 5, 3), (2018, 5, 3, 4)),
    ("Rendez-vous mardi de nuit.", (2017, 7, 4), (2017, 7, 4, 4)),
    ("Demain de nuit.", (2017, 6, 28), (2017, 6, 28, 4)),
    ("Le train de cette nuit est annulé.", (2017, 6, 27), (2017, 6, 27, 4)),
    ("La réunion de ce matin.", (2017, 6, 27, 4), (2017, 6, 27, 12)),
    ("cette nuit", (2017, 6, 27), (2017, 6, 27, 4)),
]


@pytest.mark.parametrize("text", NO_DATE)
def test_a_day_part_that_names_a_kind_is_no_date(text):
    assert extract_timespan(text, "fr", ANCHOR) is None


@pytest.mark.parametrize("text,start,end", DATES)
def test_a_date_beside_it_keeps_its_reading(text, start, end):
    got = extract_timespan(text, "fr", ANCHOR)
    assert got is not None
    assert (got.span.start, got.span.end) == (AstroDate(*start), AstroDate(*end))
