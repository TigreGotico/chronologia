"""Marwari (mwr) corpus: "आज भी" is "even today, still", not today.

Source: ``marker_named_day_refused_next.voc``.  Gold is by hand: the anchor
is Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "दादीसा री बातां आज भी गूंजै",
    "गांव आळा आज भी वां री बातां करै",
    "आज भी म्हारै कानां में गूंजै",
    "म्हैं आज भी बजार जावूं",
])
def test_aaj_bhi_gives_no_reading(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None


@pytest.mark.parametrize("text, gold", [
    ("आज", datetime(2017, 6, 27, 0, 0)),
    ("म्हैं आज बजार जासूं", datetime(2017, 6, 27, 0, 0)),
    ("आज सिंझ्या म्हैं आवूंला", datetime(2017, 6, 27, 18, 0)),
    ("म्हैं भी आज आवूंला", datetime(2017, 6, 27, 0, 0)),
    ("आज, भी बजार बंद है", datetime(2017, 6, 27, 0, 0)),
    ("आज भी, आज म्हैं बजार जासूं", datetime(2017, 6, 27, 0, 0)),
])
def test_other_today_readings_stay(text, gold):
    s = extract_timespan(text, "mwr", ANCHOR).span.start
    assert datetime(s.year, s.month, s.day, s.hour, s.minute) == gold
