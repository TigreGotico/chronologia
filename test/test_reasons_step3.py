"""A weekday or month after a proper-noun cue reads with ``PROPER_NAME``, and
a holiday in a clause of custom reads with ``HABITUAL``.  ``refuse`` of the
reason gives ``None`` again.

The anchor is Tuesday 2017-06-27.  The next Sunday is 2017-07-02, the next
Monday 2017-07-03 and the next Friday 2017-06-30; July is 2017-07-01 to
2017-08-01; Christmas Eve is 2017-12-24 and Christmas Day 2017-12-25.  The
factors are those of the design table: 0.3 for a proper name and 0.4 for a
custom.
"""
from datetime import datetime

import pytest

from chronologia import (Reason, extract_candidates, extract_timespan,
                         extract_timespans)
from chronologia.extract import timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
ALL = frozenset(Reason)

FLAGGED = [
    ("es", "Mi primo Julio vino.", (2017, 7, 1), Reason.PROPER_NAME, 0.3),
    ("es", "Hablé con don Domingo.", (2017, 7, 2), Reason.PROPER_NAME, 0.3),
    ("es", "A mi tía Lunes la veo.", (2017, 7, 3), Reason.PROPER_NAME, 0.3),
    ("es", "Señor Lunes llegó.", (2017, 7, 3), Reason.PROPER_NAME, 0.3),
    ("pt", "O bacalhau nunca falta na consoada.", (2017, 12, 24),
     Reason.HABITUAL, 0.4),
    ("pt", "Sempre comemos peru no Natal.", (2017, 12, 25),
     Reason.HABITUAL, 0.4),
    ("pt", "Nunca passo no Natal sozinho.", (2017, 12, 25),
     Reason.HABITUAL, 0.4),
]


def day(span):
    s = span.start
    return s.year, s.month, s.day


def test_rule_table():
    assert [r for _, r in timespan._REASON_RULES] == [Reason.HABITUAL,
                                                      Reason.PROPER_NAME]


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_default_call_reads_the_date_with_the_reason(lang, text, expected,
                                                     reason, factor):
    got = extract_timespan(text, lang, ANCHOR)
    assert day(got.span) == expected
    assert got.reasons == {reason}


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_reason_scales_the_unflagged_score(lang, text, expected, reason,
                                           factor, monkeypatch):
    flagged = extract_candidates(text, lang, ANCHOR)[0]
    monkeypatch.setattr(timespan, "_REASON_RULES", ())
    plain = extract_candidates(text, lang, ANCHOR)[0]
    assert plain.reasons == frozenset()
    assert day(plain.span) == day(flagged.span) == expected
    assert flagged.confidence == pytest.approx(plain.confidence * factor,
                                               abs=1e-3)


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_refused_reason_reads_nothing(lang, text, expected, reason, factor):
    assert extract_timespan(text, lang, ANCHOR, refuse={reason}) is None
    assert extract_timespans(text, lang, ANCHOR, refuse=ALL) == []
    assert extract_candidates(text, lang, ANCHOR, refuse=ALL) == []


def test_range_from_a_name_carries_proper_name():
    text = "don Domingo hasta el viernes"
    got = extract_timespan(text, "es", ANCHOR)
    assert (day(got.span), got.span.end.day) == ((2017, 7, 2), 8)
    assert got.reasons == {Reason.PROPER_NAME}
    refused = extract_timespan(text, "es", ANCHOR, refuse=ALL)
    assert day(refused.span) == (2017, 6, 30)
    assert refused.reasons == frozenset()
    assert refused.remainder == "don Domingo hasta"


def test_holiday_and_part_of_day_carry_habitual():
    text = "Nunca trabalho na consoada à noite."
    got = extract_timespan(text, "pt", ANCHOR)
    assert (day(got.span), got.span.start.hour) == ((2017, 12, 24), 19)
    assert got.reasons == {Reason.HABITUAL}
    # the part of the day alone is tonight
    refused = extract_timespan(text, "pt", ANCHOR, refuse=ALL)
    assert (day(refused.span), refused.span.start.hour) == ((2017, 6, 27), 19)
    assert "consoada" in refused.remainder
