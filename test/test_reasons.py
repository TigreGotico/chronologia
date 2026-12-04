"""The ``Reason`` set, its confidence factors and the hook that gives a
reading a reason from its neighbour tokens.

The anchor is Tuesday 2017-06-27; a 3 June already past falls in 2018.
"""
from datetime import datetime

import numtag
import pytest

from chronologia import (REASON_CONFIDENCE, Reason, extract_candidates,
                         extract_timespan, extract_timespans)
from chronologia.extract import timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def test_every_reason_has_a_lower_case_value():
    assert [r.value for r in Reason] == [
        "location_name", "holiday_name", "proper_name", "article",
        "homograph", "habitual", "concessive", "scene_frame",
        "counted_noun"]


def test_shared_names_have_numtag_values():
    shared = set(Reason.__members__) & set(numtag.Reason.__members__)
    assert {"ARTICLE", "HOMOGRAPH"} <= shared
    for name in shared:
        assert Reason[name].value == numtag.Reason[name].value


def test_every_reason_has_a_factor():
    assert set(REASON_CONFIDENCE) == set(Reason)
    assert all(0 < f < 1 for f in REASON_CONFIDENCE.values())
    assert REASON_CONFIDENCE[Reason.LOCATION_NAME] == 0.3
    assert REASON_CONFIDENCE[Reason.HOLIDAY_NAME] == 0.4
    assert REASON_CONFIDENCE[Reason.ARTICLE] == numtag.ARTICLE_CONFIDENCE


def test_no_rule_gives_a_reason_by_default():
    assert timespan._REASON_RULES == ()


TEXT = "Vou ao hospital no dia 3 de junho."


def june_is_habitual(tokens, match, spec):
    """A rule that marks every reading that names June as habitual."""
    words = {t.text for t in tokens[match.span[0]:match.span[1]]}
    return Reason.HABITUAL if "junho" in words else None


@pytest.fixture
def habitual_june(monkeypatch):
    monkeypatch.setattr(timespan, "_REASON_RULES", (june_is_habitual,))


def day(span):
    return span.start.year, span.start.month, span.start.day


def test_hook_reason_reaches_the_reading(monkeypatch):
    plain = extract_candidates(TEXT, "pt", ANCHOR)[0]
    assert plain.reasons == frozenset()
    monkeypatch.setattr(timespan, "_REASON_RULES", (june_is_habitual,))
    got = extract_timespan(TEXT, "pt", ANCHOR)
    s = got.span.start
    assert (s.year, s.month, s.day) == (2018, 6, 3)
    assert got.reasons == {Reason.HABITUAL}
    top = extract_candidates(TEXT, "pt", ANCHOR)[0]
    assert top.reasons == {Reason.HABITUAL}
    assert top.confidence < plain.confidence


def test_hook_reason_is_refused(habitual_june):
    habitual = frozenset({Reason.HABITUAL})
    # "dia 3" alone is the next third of a month
    got = extract_timespan(TEXT, "pt", ANCHOR, refuse=habitual)
    assert day(got.span) == (2017, 7, 3)
    assert "junho" in got.remainder
    for found in (extract_timespans(TEXT, "pt", ANCHOR, refuse=habitual)
                  + extract_candidates(TEXT, "pt", ANCHOR, refuse=habitual)):
        assert day(found.span) != (2018, 6, 3)
    other = frozenset({Reason.CONCESSIVE})
    got = extract_timespan(TEXT, "pt", ANCHOR, refuse=other)
    assert day(got.span) == (2018, 6, 3)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1749 reasons lost on a range")
def test_range_carries_the_reason_of_its_endpoint():
    got = extract_timespan("desde la calle 2 de mayo hasta el 5 de junio",
                           "es", ANCHOR)
    assert got.reasons == {Reason.LOCATION_NAME}
