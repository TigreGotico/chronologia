"""Open defects #1630, #1631 and #1632, pinned as strict xfails.

Anchor: Tuesday 2017-06-27 13:04.  Gold is calendar arithmetic from the anchor.
"""
from datetime import datetime, timedelta

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
TODAY = ANCHOR.replace(hour=0, minute=0)


def _span(text, lang):
    r = extract_timespan(text, lang, anchor=ANCHOR)
    assert r is not None
    s, e = r.span.start, r.span.end
    return (datetime(s.year, s.month, s.day, s.hour, s.minute),
            datetime(e.year, e.month, e.day, e.hour, e.minute))


@pytest.mark.parametrize("text,start", [
    ("klokken 12 i aftes", TODAY),
    ("klokken 24 i aftes", TODAY),
    ("klokken 12 i aften", TODAY + timedelta(days=1)),
])
@pytest.mark.xfail(strict=True, reason="#1630: da hour 12/24 with i aften/i aftes reads as noon, not midnight")
def test_da_evening_hour_12_24_is_midnight(text, start):
    assert _span(text, "da")[0] == start


@pytest.mark.parametrize("text,lang", [
    ("o carro de segunda a preço baixo", "pt-PT"),
    ("nasceu de segunda a segunda geração", "pt-PT"),
    ("subiu de segunda a primeira divisão", "pt-BR"),
    ("pasou de segunda a terceira", "gl"),
])
@pytest.mark.xfail(strict=True, reason="#1631: ordinal or second-rate 'de segunda' reads as Monday")
def test_ordinal_segunda_is_no_date(text, lang):
    assert extract_timespan(text, lang, anchor=ANCHOR) is None


@pytest.mark.xfail(strict=True, reason="#1632: pt length 'turno de 8h' blocks the day word amanhã")
def test_pt_shift_length_keeps_amanha():
    assert _span("o turno de 8h termina amanhã", "pt-PT") == (TODAY + timedelta(days=1), TODAY + timedelta(days=2))
