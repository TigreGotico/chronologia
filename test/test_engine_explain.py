"""Explain window: winners with bindings + resolved value, and losers
with a reason naming the rival that beat them."""
from datetime import datetime

import pytest
from engine_helpers import ANCHOR, zz_engine

from chronologia import explain, extract_timespan


def test_winner_reports_binding_and_value():
    trace = zz_engine().explain("3 zdays zhence", ANCHOR)
    assert len(trace.winners) == 1
    won = trace.winners[0]
    assert won.match.construction == "relative_offset"
    assert won.match.slots["NUM"].text == "3"
    assert won.resolution.value is not None
    assert "relative_offset" in trace.report()


def test_losers_have_reasons_for_subsumed_spans():
    # "5 zof zjun 2027" matches the DMY order over (0,4); the trailing
    # "zjun 2027" also matches the MDY order over (2,4), which must lose.
    trace = zz_engine().explain("5 zof zjun 2027", ANCHOR)
    assert trace.winners[0].match.span == (0, 4)
    assert trace.losers, "expected an overlapping shorter candidate as loser"
    assert any("longer" in lost.reason for lost in trace.losers)


def test_report_is_stringable_for_empty_text():
    trace = zz_engine().explain("", ANCHOR)
    assert trace.winners == () and str(trace)


def test_report_lists_tokens():
    trace = zz_engine().explain("zmorrow", ANCHOR)
    assert "zmorrow" in trace.report()


@pytest.mark.parametrize("text,lang,day", [
    ("15 de março de 2027", "pt-BR", (2027, 3, 15)),
    ("03/04/2027", "en", (2027, 3, 4)),
    ("03/04/2027", "en-US", (2027, 3, 4)),
    ("03/04/2027", "en-GB", (2027, 4, 3)),
    ("03/04/2027", "en_gb", (2027, 4, 3)),
])
def test_takes_the_language_tag_of_extract_timespan(text, lang, day):
    anchor = datetime(2027, 1, 1, 9)
    won, = explain(text, lang, anchor).winners
    start = won.resolution.value.start
    assert (start.year, start.month, start.day) == day
    assert extract_timespan(text, lang, anchor).span == won.resolution.value


@pytest.mark.parametrize("lang", ["xx", "tlh", "xx-BR"])
def test_an_unknown_language_raises_the_error_of_extract_timespan(lang):
    anchor = datetime(2027, 1, 1, 9)
    with pytest.raises(NotImplementedError) as want:
        extract_timespan("5 march", lang, anchor)
    with pytest.raises(NotImplementedError) as got:
        explain("5 march", lang, anchor)
    assert str(got.value) == str(want.value)
