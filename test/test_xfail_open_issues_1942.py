"""Open issue #1942: the start of a clock range does not take the noon or
night word of its end."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


@pytest.mark.xfail(strict=True, reason="#1942")
@pytest.mark.parametrize("lang,text,first,last", [
    ("es", "de la una a las tres del mediodía", 13, 15),
    ("es", "de las 2 a las 4 del mediodía", 14, 16),
    ("ca", "de les 2 a les 4 del migdia", 14, 16),
    ("it", "dalle ore 9 alle ore 11 di notte", 21, 23),
])
def test_range_start_takes_the_word_of_the_end(lang, text, first, last):
    span = extract_timespan(text, lang, datetime(2026, 6, 1)).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 6, 1, first), datetime(2026, 6, 1, last, 1))
