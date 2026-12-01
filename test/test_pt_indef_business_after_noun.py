"""A noun before "um dia útil" is no connector: "sob o sol, um dia útil
parece longo" names no date.  "sol" is in marker_weather_noun.voc, which
lists nouns, not linking words.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "Para quem trabalha nas obras sob o sol, um dia útil parece sempre mais longo.",
    "Com tanto sol, um dia útil custa mais a passar.",
])
def test_indefinite_business_word_after_noun_is_no_date(text):
    assert extract_timespan(text, "pt-PT", ANCHOR) is None
