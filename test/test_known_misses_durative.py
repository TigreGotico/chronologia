"""Known misses: durative «até hoje» and the «primavera» plant sentence (pt-BR).

Each case is a native sentence that describes a past or ongoing event without
a calendar expression. extract_timespan must return None for these. The tests
are strict xfails: when a case starts to pass, the run reports XPASS and the
case must be removed or moved.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

ATE_HOJE_MANHA = (
    "Lembro até hoje de uma manhã de inverno em que meu avô me levou para "
    "pescar no rio antes de o sol nascer."
)
ATE_HOJE_CONCORDO = (
    "Minha mãe disse que eu devia estudar, e até hoje eu concordo com ela."
)
PRIMAVERA_PLANTOU = (
    "A primavera que minha avó plantou junto ao muro cobriu o portão inteiro "
    "com flores roxas."
)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1816 durative «até hoje» with a morning-of-winter clause")
def test_ate_hoje_morning_winter_fishing():
    assert extract_timespan(ATE_HOJE_MANHA, lang="pt-BR", anchor=ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1816 durative «até hoje» after a clause about a mother's advice")
def test_ate_hoje_agree_with_mother():
    assert extract_timespan(ATE_HOJE_CONCORDO, lang="pt-BR", anchor=ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1817 «primavera» as the season noun in a plant sentence")
def test_primavera_grandmother_planted_wall():
    assert extract_timespan(PRIMAVERA_PLANTOU, lang="pt-BR", anchor=ANCHOR) is None
