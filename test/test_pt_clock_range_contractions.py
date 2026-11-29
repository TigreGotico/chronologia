# -*- coding: utf-8 -*-
"""Portuguese clock ranges led by the contractions "da"/"das" and "à"/"às".

"das duas às cinco" is "de as duas a as cinco": the range lead "de" and the
terminator "a" fused with the article of "horas" (Priberam s.v. "das", "às";
Acordo Ortografico de 1990, Base XII).  A bare hour above 12 ("das 14 às
16") is an hour of the 24-hour clock.  Gold is plain arithmetic: an
afternoon hour h is h + 12, a clock end is end-exclusive by one minute, and
a range that starts before the anchor reads on the next day, as "from 9 to
6" does.  Anchor: Tuesday 27 June 2017, 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _span(start, end, day=27):
    return (datetime(2017, 6, day, start, 0), datetime(2017, 6, day, end, 1))


ROWS = [
    ("pt-PT", "A reunião de condomínio decorre esta tarde, das duas às "
              "quatro, na sala do rés-do-chão.", 14, 16),
    ("pt-PT", "A exposição de fotografia na biblioteca municipal fica aberta "
              "ao público esta tarde, das cinco às oito.", 17, 20),
    ("pt-PT", "A reunião do clube de leitura decorre hoje à tarde, das cinco "
              "às seis, na biblioteca municipal.", 17, 18),
    ("pt-PT", "A reunião decorre das 14 às 16.", 14, 16),
    ("pt-PT", "A consulta é entre as 14 e as 16 no centro de saúde.", 14, 16),
    ("pt-BR", "A reunião com os fornecedores vai durar das duas às três da "
              "tarde, então reserve esse horário na sua agenda.", 14, 15),
    ("pt-BR", "A reunião do clube de leitura acontece hoje à tarde, das "
              "quatro às cinco, na biblioteca do bairro.", 16, 17),
    ("pt-BR", "A loja fica aberta das 9 às 18.", 9, 18, 28),
]


@pytest.mark.parametrize("lang,text,start,end,day",
                         [r if len(r) == 5 else r + (27,) for r in ROWS])
def test_contracted_clock_range(lang, text, start, end, day):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    assert (got.span.start_datetime, got.span.end_datetime) \
        == _span(start, end, day)


@pytest.mark.parametrize("lang,text,rest", [
    ("pt-PT", "A reunião decorre das 14 às 16.", "A reunião decorre"),
    ("pt-BR", "A loja fica aberta das 9 às 18.", "A loja fica aberta"),
])
def test_contracted_clock_range_remainder(lang, text, rest):
    assert extract_timespan(text, lang, ANCHOR).remainder == rest
