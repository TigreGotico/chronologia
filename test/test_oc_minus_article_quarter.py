"""Occitan "mens lo quart": the quarter after a definite article is a clock
fraction when a clock "to" word comes before the article.

numtag tags "quart" as the ordinal 4.  Expected values are worked out by hand
from the anchor, Friday 2026-12-04 10:00.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2026, 12, 4, 10, 0)


@pytest.mark.parametrize("text, start", [
    ("uèi a sièis oras mens lo quart del matin", datetime(2026, 12, 4, 5, 45)),
    ("uèi a dètz oras mens lo quart del ser", datetime(2026, 12, 4, 21, 45)),
    ("uèi a cinc oras mens lo quart de la vrespada", datetime(2026, 12, 4, 16, 45)),
    ("uèi a sièis oras manca un quart del matin", datetime(2026, 12, 4, 5, 45)),
    ("uèi a sièis oras e quart del matin", datetime(2026, 12, 4, 6, 15)),
])
def test_quarter_to(text, start):
    r = extract_timespan(text, "oc", ANCHOR)
    assert r is not None
    assert r.span.start == start


@pytest.mark.parametrize("text, start, end", [
    # the ordinal stays an ordinal after the article alone
    ("lo quart trimèstre de 2025", datetime(2025, 10, 1), datetime(2026, 1, 1)),
    ("lo quart diluns de mai de 2027", datetime(2027, 5, 24), datetime(2027, 5, 25)),
    # "manca" with no hour before it is the verb "is missing"
    ("i manca lo quart jorn de mai", datetime(2027, 5, 4), datetime(2027, 5, 5)),
    ("manca lo quart diluns de mai", datetime(2027, 5, 24), datetime(2027, 5, 25)),
    ("manca lo quart de mai de 2027", datetime(2027, 5, 4), datetime(2027, 5, 5)),
    # a unit that is not the hour before the verb
    ("après tres jorns manca lo quart jorn de mai", datetime(2027, 5, 4), datetime(2027, 5, 5)),
    ("tres minutas mens lo quart jorn de mai", datetime(2027, 5, 4), datetime(2027, 5, 5)),
])
def test_ordinal_after_article(text, start, end):
    r = extract_timespan(text, "oc", ANCHOR)
    assert (r.span.start, r.span.end) == (start, end)
