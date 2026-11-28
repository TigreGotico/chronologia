"""Marwari (mwr) corpus: hour and minute lengths, and the month spelling सितंबर.

Gold comes from arithmetic (hours * 3600, minutes * 60) and from the calendar,
never from the parser. Every surface is cited in the ``.voc`` file that ships it.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text, hours, minutes", [
    ("मेळो पूरा दस घंटा चाल्यो", 10, 0),
    ("सभा तीन घंटा तांई चाली", 3, 0),
    ("एक घंटो लाग्यो", 1, 0),
    ("चा उकाळण में पांच मिनट लागै", 0, 5),
    ("आरती इग्यारै मिनट चालै", 0, 11),
])
def test_reads_length(text, hours, minutes):
    r = extract_duration(text, "mwr", anchor=ANCHOR)
    assert r is not None, text
    assert r.duration == timedelta(seconds=hours * 3600 + minutes * 60)


@pytest.mark.parametrize("text, gold", [
    ("बैन रो ब्याव 14 सितंबर नै है", datetime(2017, 9, 14)),
    ("सत्ताईस सितंबर नै मेळो भरसी", datetime(2017, 9, 27)),
])
def test_reads_sitambar(text, gold):
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s = r.span.start
    assert datetime(s.year, s.month, s.day) == gold


@pytest.mark.parametrize("text", [
    "आज दोपारां दोय वज्या पैंतालीस मिनट माथै मीटिंग है",
    "आज दिनूगै सात वज्या दस मिनट माथै आवजो",
    "दोय वज्या पैंतालीस मिनट",
])
def test_refuses_clock_with_unread_minutes(text):
    # No source gives minutes after बज्या, so reading only the hour is a
    # time the speaker did not say.
    assert extract_timespan(text, "mwr", ANCHOR) is None
