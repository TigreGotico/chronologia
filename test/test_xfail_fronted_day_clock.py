"""A day that opens a clause does not join a later clock.

Issue: https://github.com/TigreGotico/chronologia/issues/1656.  Each row
is a bench row whose day or part of the day opens the clause and whose
clock comes later in the same clause.  Gold is calendar arithmetic on the
anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/1656"


@pytest.mark.xfail(raises=AssertionError, strict=True, reason=ISSUE)
@pytest.mark.parametrize("lang, text, expected", [
    ("fr", "Ce soir, on se retrouve devant le cinéma à 21 heures pour voir le film dont tout le monde parle.",
     datetime(2017, 6, 27, 21, 0)),
    ("fr-BE", "Ce soir, on se retrouve devant le cinéma à neuf heures moins le quart, alors ne traîne pas après le souper !",
     datetime(2017, 6, 27, 20, 45)),
    ("eu", "Afaltzeko mahaia gaur iluntzeko zortzietan erreserbatu dut, beraz saiatu garaiz iristen.",
     datetime(2017, 6, 27, 20, 0)),
])
def test_a_clause_opening_day_times_its_clock(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert got.span.start.datetime() == expected
