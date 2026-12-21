"""Known misses: «primavera» plant sentences (pt-BR).

Each case is a native sentence that describes a past or ongoing event without
a calendar expression. extract_timespan must return None for these. The tests
are strict xfails: when a case starts to pass, the run reports XPASS and the
case must be removed or moved.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

PRIMAVERA_PLANTOU = (
    "A primavera que minha avó plantou junto ao muro cobriu o portão inteiro "
    "com flores roxas."
)
PRIMAVERA_ALFACE = "A primavera que minha mãe plantou alface foi chuvosa."


def test_primavera_grandmother_planted_wall():
    assert extract_timespan(PRIMAVERA_PLANTOU, lang="pt-BR", anchor=ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1877 a singular bare object of the planting verb keeps the season")
def test_primavera_mother_planted_lettuce_keeps_spring():
    got = extract_timespan(PRIMAVERA_ALFACE, lang="pt-BR", anchor=ANCHOR)
    assert got is not None and (str(got.span.start)[:10], str(got.span.end)[:10]) == ("2017-09-01", "2017-12-01")
