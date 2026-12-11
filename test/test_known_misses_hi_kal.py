"""Known misses for Hindi कल; each row xfails strictly until its issue is fixed."""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27)
FRAME = "उसने बताया था कि "

REPORTED = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="#1862: कल after a past reporting verb has no known date")
PAST_EVENT = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="#1861: genitive कल with a past-event noun next to आज is yesterday")

ROWS = [
    pytest.param(FRAME + "कल की बारिश से बचने के लिए वे छाते ढूँढ रहे हैं", None, marks=REPORTED),
    pytest.param(FRAME + "कल वे छाते ढूँढ रहे हैं", None, marks=REPORTED),
    pytest.param(FRAME + "कल की परीक्षा के लिए बच्चे तैयारी कर रहे हैं", None, marks=REPORTED),
    pytest.param("कल की गलती से बचने के लिए हम आज फिर से जाँच कर रहे हैं", date(2017, 6, 26), marks=PAST_EVENT),
    pytest.param("कल के झगड़े की वजह से वह आज बात नहीं कर रहा है", date(2017, 6, 26), marks=PAST_EVENT),
    pytest.param("कल की ठंड की वजह से वह आज भी रज़ाई में दुबका बैठा है", date(2017, 6, 26), marks=PAST_EVENT),
]


@pytest.mark.parametrize("text,expected", ROWS)
def test_hi_kal_known_miss(text, expected):
    result = extract_timespan(text, "hi", ANCHOR)
    if expected is None:
        assert result is None
    else:
        assert result is not None
        start = result.span.start
        assert (start.year, start.month, start.day) == (expected.year, expected.month, expected.day)
