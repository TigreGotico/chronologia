"""Known misses: German «Uhr» clocks.

The tests are strict xfails: when a case starts to pass, the run reports XPASS
and the case must be removed or moved.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import Reason
from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))


def _read(text):
    return extract_timespan(text, "de", ANCHOR, refuse=frozenset(Reason))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1810: a negation before «um» vetoes the clock")
def test_negated_verb_keeps_the_clock():
    r = _read("Wer die Diskussion verpassen möchte, sollte besser nicht um 18 Uhr einschalten.")
    assert r is not None and r.span.start.isoformat()[:16] == "2017-06-27T18:00"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1855: a zone abbreviation after «Uhr» is dropped")
def test_zone_abbreviation_after_uhr_keeps_the_zone():
    r = _read("sollte um 18 Uhr CET einschalten")
    assert r.span.start == datetime(2017, 6, 27, 17, 0, tzinfo=timezone.utc)
    assert r.span.start.utcoffset() == timedelta(hours=1)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#1852: «von 9 bis 17 Uhr» starts on a day that differs from «von 9 Uhr bis 17 Uhr»")
def test_range_with_and_without_first_uhr_start_together():
    short = _read("von 9 bis 17 Uhr")
    full = _read("von 9 Uhr bis 17 Uhr")
    assert full.span.start.isoformat()[:16] == "2017-06-28T09:00"
    assert short.span.start == full.span.start
