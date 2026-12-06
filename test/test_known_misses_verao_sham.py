"""Known misses: «verão» as the verb «they will see» (pt, pt-BR) and bare hi «शाम».

Each case is a native sentence that names no calendar date. extract_timespan
must return None for these. The tests are strict xfails: when a case starts to
pass, the run reports XPASS and the case must be removed or moved.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

VERAO_CACHOEIRA_TRILHA_ESQUERDA = (
    "Se subirem pela trilha da esquerda, os turistas verão uma cachoeira "
    "escondida entre as pedras cobertas de musgo."
)
VERAO_MAPAS_MUSEU = (
    "Os visitantes do museu verão uma coleção rara de mapas antigos do "
    "litoral baiano."
)
VERAO_CENARIO_TEATRO = (
    "Quando abrirem as cortinas do teatro, os convidados verão um cenário "
    "inteiramente pintado à mão pelos alunos da escola."
)
VERAO_DRAGAO_PALCO = (
    "Quando abrirem a cortina do teatro, as crianças verão um dragão de papel "
    "enorme pendurado sobre o palco."
)
VERAO_CACHOEIRA_SERRA = (
    "Os turistas que subirem a trilha da serra verão uma cachoeira escondida "
    "entre as pedras cobertas de musgo."
)

SHAM_ADVICE_RESTO = (
    "लंबे कार्यदिवस के बाद थकान होना स्वाभाविक है, इसलिए शाम को थोड़ा आराम "
    "ज़रूर कीजिए।"
)
SHAM_ADVICE_ZAROOR = (
    "लंबे कार्यदिवस के बाद थकान महसूस होना स्वाभाविक है, इसलिए शाम को थोड़ा "
    "आराम ज़रूर करना चाहिए।"
)
SHAM_NARRATION_ANKHEN = (
    "लगातार बैठकों और फ़ाइलों के बीच कार्यदिवस इतना लंबा लगा कि शाम तक सबकी "
    "आँखें थक गईं।"
)

VERAO_REASON = "#1808 pt «verão» as «they will see» before um/uma/duas"
SHAM_REASON = "benchmarks ruling: habitual/generic «शाम» names no date; no issue yet"


@pytest.mark.parametrize(
    "text, lang",
    [
        pytest.param(VERAO_CACHOEIRA_TRILHA_ESQUERDA, "pt-BR", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=VERAO_REASON)),
        pytest.param(VERAO_MAPAS_MUSEU, "pt-BR", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=VERAO_REASON)),
        pytest.param(VERAO_CENARIO_TEATRO, "pt-BR", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=VERAO_REASON)),
        pytest.param(VERAO_DRAGAO_PALCO, "pt-BR", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=VERAO_REASON)),
        pytest.param(VERAO_CACHOEIRA_SERRA, "pt-BR", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=VERAO_REASON)),
    ],
)
def test_verao_verb_names_no_date(text, lang):
    assert extract_timespan(text, lang=lang, anchor=ANCHOR) is None


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(SHAM_ADVICE_RESTO, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=SHAM_REASON)),
        pytest.param(SHAM_ADVICE_ZAROOR, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=SHAM_REASON)),
        pytest.param(SHAM_NARRATION_ANKHEN, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=SHAM_REASON)),
    ],
)
def test_habitual_sham_names_no_date(text):
    assert extract_timespan(text, lang="hi", anchor=ANCHOR) is None
