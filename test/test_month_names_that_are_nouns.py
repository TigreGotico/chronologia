"""A short month name behind an article is the noun: "set" and "mar" (sea).

The day is counted from Monday 2026-06-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def spans(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return ([(one.span.start.datetime(), one.span.end.datetime())] if one else [],
            [(m.span.start.datetime(), m.span.end.datetime())
             for m in extract_timespans(text, lang, anchor)])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("it", "un set di coltelli"),
    ("it", "ho perso il set"),
    ("it", "una vacanza sul mar Rosso"),
    ("pt", "vou jogar um set"),
    ("pt", "ganhou o set"),
    ("pt", "a casa perto do mar"),
    ("es", "la casa cerca del mar"),
    ("es", "un mar de dudas"),
    ("gl", "a casa preto do mar"),
    ("ca", "la casa prop del mar"),
    ("ast", "la casa cerca del mar"),
    ("ast", "la mar anda brava"),
    ("gl", "queren ver o mar"),
    ("de", "sie erbte einen Morgen Wiese am Bach"),
    ("nl", "zijn morgen weiland grenst aan de dijk"),
])
def test_the_noun_is_no_date(lang, text, hour):
    assert spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start,end", [
    ("it", "5 set", (2026, 9, 5), (2026, 9, 6)),
    ("it", "il 5 set 2026", (2026, 9, 5), (2026, 9, 6)),
    ("it", "set 2026", (2026, 9, 1), (2026, 10, 1)),
    ("it", "un set di coltelli per il 5 set", (2026, 9, 5), (2026, 9, 6)),
    ("it", "il 3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
    ("pt", "5 set 2026", (2026, 9, 5), (2026, 9, 6)),
    ("pt", "set 2026", (2026, 9, 1), (2026, 10, 1)),
    ("pt", "jogar um set amanhã", (2026, 6, 2), (2026, 6, 3)),
    ("es", "el 3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
    ("pt", "um de março de 2027", (2027, 3, 1), (2027, 3, 2)),
    ("es", "uno de marzo de 2027", (2027, 3, 1), (2027, 3, 2)),
    ("ca", "3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
])
def test_the_month_beside_a_number_stays(lang, text, start, end, hour):
    span = datetime(*start), datetime(*end)
    assert spans(lang, text, hour) == ([span], [span])
