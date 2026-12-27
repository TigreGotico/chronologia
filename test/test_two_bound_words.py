"""A text with two words that can start a bound: da "indtil" and "til".

The words of a locale are a set, whose order changes with the hash seed, so the order
in the text decides which one is read.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence
from chronologia.extract.nseries import _marker_runs
from chronologia.extract.timespan import _timespan_engine

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("surfaces", [("til", "indtil"), ("indtil", "til")])
def test_the_first_marker_of_the_text_comes_first(surfaces):
    tokens = _timespan_engine("da").tokenize("hver mandag indtil august ring til mor")
    assert _marker_runs(tokens, surfaces, set()) == [(2, 3), (5, 6)]


@pytest.mark.parametrize("surfaces", [("hasta", "hasta el"), ("hasta el", "hasta")])
def test_the_longest_marker_comes_first(surfaces):
    tokens = _timespan_engine("es").tokenize("hasta agosto o hasta el lunes")
    assert _marker_runs(tokens, surfaces, set()) == [(3, 5), (0, 1), (3, 4)]


@pytest.mark.parametrize("text, lang", [
    ("hver mandag indtil august ring til mor", "da"),
    ("hver mandag inntil august ring til mor", "nb"),
    ("varje måndag tills augusti säg till mamma", "sv"),
])
def test_the_rule_ends_at_the_first_bound(text, lang):
    rule = extract_recurrence(text, lang, ANCHOR).recurrence.to_string()
    assert rule == "FREQ=WEEKLY;UNTIL=20170801T000000;BYDAY=MO"
