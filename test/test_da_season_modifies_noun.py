"""da: a bare season after a determiner, a noun and «af» names a quality.

«Nu dufter hele gaden af sommer» says the street smells of summer.  A season
with its own preposition keeps its reading.  Anchor: Tuesday 2017-06-27 13:04;
the summer of 2017 runs from 1 June to 1 September.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)
SUMMER = (AstroDate(2017, 6, 1), AstroDate(2017, 9, 1))

NO_DATE = [
    "Nu dufter hele gaden af sommer.",
    "Min nabo har plantet ni rosenbuske, og nu dufter hele haven af sommer.",
]

SEASON = [
    "Vi ses i sommer.",
    "Hele holdet mødes i sommer.",
    "Hele ugen i sommer.",
    "Vi rejser i løbet af sommeren.",
    "Vi er væk resten af sommeren.",
    "Vi er væk hele sommeren.",
    "Vi er væk hele resten af sommeren.",
    "Vi er væk hele resten af sommer.",
    "Vi rejser hele starten af sommeren.",
]


@pytest.mark.parametrize("text", NO_DATE)
def test_a_season_that_names_a_quality_is_no_date(text):
    assert extract_timespan(text, "da", ANCHOR) is None


@pytest.mark.parametrize("text", SEASON)
def test_a_season_with_its_own_preposition_stays(text):
    got = extract_timespan(text, "da", ANCHOR)
    assert got is not None and (got.span.start, got.span.end) == SUMMER
