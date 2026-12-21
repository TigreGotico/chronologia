"""Known misses: bare hi «शाम».

Each case is a native sentence that names no calendar date. extract_timespan
must return None for these. The tests are strict xfails: when a case starts to
pass, the run reports XPASS and the case must be removed or moved.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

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

SHAM_REASON = "benchmarks ruling: habitual/generic «शाम» names no date (#1830)"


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
