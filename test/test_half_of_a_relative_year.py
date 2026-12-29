"""The half of last, this or next year, said on 27 June 2017."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang,text,lo,hi", [
    ("en", "the first half of last year", (2016, 1), (2016, 7)),
    ("en", "the second half of next year", (2018, 7), (2019, 1)),
    ("ru", "первая половина прошлого года", (2016, 1), (2016, 7)),
    ("bg", "втората половина на миналата година", (2016, 7), (2017, 1)),
    ("mk", "првата половина на минатата година", (2016, 1), (2016, 7)),
])
def test_the_half(lang, text, lo, hi):
    span = extract_timespan(text, lang, ANCHOR).span
    assert (span.start, span.end) == (datetime(*lo, 1), datetime(*hi, 1))
