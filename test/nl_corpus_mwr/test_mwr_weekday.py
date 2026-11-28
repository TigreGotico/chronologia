"""Marwari (mwr) corpus: weekdays, with आगलै / पछलै and हफ्तै.

Anchor 2017-06-27 is a Tuesday.  Each gold date is counted by hand on the
calendar, never read from the parser.  Every surface is cited in the ``.voc``
file that ships it.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def day(text):
    r = extract_timespan(text, "mwr", ANCHOR)
    assert r is not None, text
    s = r.span.start
    return datetime(s.year, s.month, s.day)


def test_anchor_is_a_tuesday():
    assert ANCHOR.isoweekday() == 2


@pytest.mark.parametrize("text, gold", [
    ("म्हैं सोमवार नै जोधपुर जासूं", datetime(2017, 7, 3)),
    ("मंगळवार", datetime(2017, 6, 27)),
    ("बुधवार नै मेळो है", datetime(2017, 6, 28)),
    ("गुरुवार नै आवजो", datetime(2017, 6, 29)),
    ("बिसपत नै", datetime(2017, 6, 29)),
    ("सुकरवार नै बजार चालांला", datetime(2017, 6, 30)),
    ("सनीसरवार नै", datetime(2017, 7, 1)),
    ("अदीतवार नै छुट्टी है", datetime(2017, 7, 2)),
    ("रविवार नै", datetime(2017, 7, 2)),
])
def test_bare_weekday_is_its_next_occurrence(text, gold):
    assert day(text) == gold


@pytest.mark.parametrize("text, gold", [
    ("म्हारी परीक्षा आगले सोमवार नैं होसी", datetime(2017, 7, 3)),
    ("आगलै मंगळवार नै आवजो", datetime(2017, 7, 4)),
    ("पछलै सुकरवार नै म्हैं गांव गयो", datetime(2017, 6, 23)),
    ("पछलै सोमवार", datetime(2017, 6, 26)),
    ("भाभी आगलै हफ्तै रै गुरुवार नै पीहर जासी", datetime(2017, 7, 6)),
    ("म्हे इण सुकरवार नै किलो देखण जावांला", datetime(2017, 6, 30)),
])
def test_marked_weekday(text, gold):
    assert day(text) == gold


@pytest.mark.parametrize("text", [
    "बापड़ै माथै तो सनीचर चढ्योड़ो है",
    "मां सोमवारी व्रत राखै",
])
def test_no_date(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None


def test_weekday_range_with_tai():
    r = extract_timespan("मेळो सोमवार सूं गुरुवार ताई चालसी", "mwr", ANCHOR)
    assert (r.span.start, r.span.end) == (datetime(2017, 7, 3),
                                          datetime(2017, 7, 7))


# Each phrase names a day that this locale cannot compute, so a bare weekday
# reading would be a wrong date.
@pytest.mark.parametrize("text", [
    "मेळो आगलै हफ्तै सोमवार सूं गुरुवार तांई चालसी",
    "म्हे ईस्टर रै अदीतवार नै गिरजाघर जासां",
    "भुआजी काल सोमवार नै आया",
    "परसूं अदीतवार नै म्हे मेळै में गया",
    "आगलै हफ्तै मंगळवार रै पछै आळै दिन आसी",
    "पछलै हफ्तै मंगळवार रै आगलै दिन म्हैं जीम्यो",
    "बैन आगलै हफ्तै रै सनीचर नै आवैला",
    "मेळो आगलै हफ्तै रै मंगळवार सूं सरू होय नै उणरै आगलै दिन तांई चालसी",
    "मेळो मंगळवार सूं सरू होय'र उण सूं आगलै दिन री सांझ तांई चालसी",
    "म्हे आगलै ईस्टर रविवार नै गिरजाघर जासां",
    "सनीचर नै तैयारी होसी, क्यूंकै आगलै दिन ईस्टर है",
    "मेळो आगलै हफ्तै मंगळवार पछै आवण वाळै दिन सूं लेय'र गुरुवार तांई "
    "भरीजैला, इण दिनां आप पधारजो",
    "मेळो आगलै हफ्तै मंगळवार रै पछै आळै दिन सूं गुरुवार तांई चालसी, "
    "गुरुवार समेत",
    "मेळो आगलै हफ्तै मंगळवार रै पछै वाळै दिन सूं सुकरवार तांई भरीजसी",
    "भाभीसा काल सोमवार री सांझ मंदिर में भजन गाया",
])
def test_undated_weekday_phrase_refused(text):
    assert extract_timespan(text, "mwr", ANCHOR) is None
