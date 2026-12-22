"""An "until"/"since" marker opens a span only over the endpoint next to it.

Anchor: Tuesday 2017-06-27 13:04.  Each gold is calendar arithmetic from it.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

XF_1663 = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="#1663: an open range opens over a reading that is not next to its marker")
XF_1858 = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="#1858: a leading «Til/Till X» before a clause reads as until X, not for X")


def _span(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    s, e = got.span.start, got.span.end
    return ((s.year, s.month, s.day, s.hour, s.minute),
            (e.year, e.month, e.day, e.hour, e.minute))


@pytest.mark.parametrize("lang,text,gold", [
    # a reading far from the marker is not its endpoint
    pytest.param("en", "Until then, the shop stays closed on friday.",
     ((2017, 6, 30, 0, 0), (2017, 7, 1, 0, 0)),
                 marks=XF_1663),
    # a trailing "til"/"till" ("vente litt til" = wait a bit more)
    ("nb", "Pakken kommer om en dag, så vi må vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("nn", "Pakken kjem fram om ein dag, så vi lyt vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("sv", "Paketet levereras om två arbetsdagar, så vi får vänta lite till.",
     ((2017, 6, 29, 0, 0), (2017, 6, 30, 0, 0))),
    ("ms", "Tukang tala piano akan datang ke rumah kita pukul tiga petang "
           "ini, jadi tolong kemaskan ruang tamu sebelum dia sampai",
     ((2017, 6, 27, 15, 0), (2017, 6, 27, 15, 1))),
    # a leading "til"/"till" that a clause follows names the day itself
    pytest.param("da", "Til juleaften har vi tænkt os at tage op i sommerhuset.",
     ((2017, 12, 24, 0, 0), (2017, 12, 25, 0, 0)),
                 marks=XF_1858),
    pytest.param("nb", "Til helga har vi planer.",
     ((2017, 7, 1, 0, 0), (2017, 7, 3, 0, 0)),
                 marks=XF_1858),
    pytest.param("nn", "Til julaftan har vi tenkt å reise heim.",
     ((2017, 12, 24, 0, 0), (2017, 12, 25, 0, 0)),
                 marks=XF_1858),
    pytest.param("sv", "Till julafton tänkte vi åka hem.",
     ((2017, 12, 24, 0, 0), (2017, 12, 25, 0, 0)),
                 marks=XF_1858),
    pytest.param("da", "Til påskedag næste år vil vi samle familien.",
     ((2018, 4, 1, 0, 0), (2018, 4, 2, 0, 0)),
                 marks=XF_1858),
])
def test_no_open_range_without_adjacent_endpoint(lang, text, gold):
    assert _span(text, lang) == gold


@pytest.mark.parametrize("lang,text,gold", [
    ("en", "until friday", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "Until Friday, we stay home.",
     ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "since christmas", ((2016, 12, 25, 0, 0), (2017, 6, 27, 13, 4))),
    ("nb", "til fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    # the end of the Monday morning band (CLDR 47, locale no: 06:00 to 10:00)
    ("nb", "til mandag morgen", ((2017, 6, 27, 13, 4), (2017, 7, 3, 10, 0))),
    ("nb", "til jul i år", ((2017, 6, 27, 13, 4), (2017, 12, 26, 0, 0))),
    ("nb", "Til fredag, sa hun.", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("da", "indtil fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("sv", "till fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("cs", "do pátku", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("ms", "hingga Jumaat", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
])
def test_real_open_range_kept(lang, text, gold):
    assert _span(text, lang) == gold
