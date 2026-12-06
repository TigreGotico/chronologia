"""pt "verão" before an object is the verb "ver", not the season.

Priberam, conjugação do verbo "ver", Futuro: "eles/ elas/ vocês verão".  The
anchor is Wednesday 2017-06-28.  Summer is 2017-06-01 to 2017-09-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 28)
SUMMER = ((2017, 6, 1), (2017, 9, 1))
LANGS = ["pt-BR", "pt-PT"]

SEASON_ROWS = [
    ("É verão o ano todo aqui.", SUMMER),
    ("Já é verão a sério.", SUMMER),
    ("No Rio é verão o tempo todo.", SUMMER),
    ("Ainda é verão, a praia está cheia.", SUMMER),
    ("Ainda é verão a esta hora.", SUMMER),
    ("Sempre que é verão a gente viaja.", SUMMER),
    ("Meu verão mais feliz.", SUMMER),
    ("O meu verão a dois.", SUMMER),
    ("Verão: uma estação quente.", SUMMER),
    ("No verão vamos à praia.", SUMMER),
    ("Neste verão viajo para o Porto.", SUMMER),
    ("O verão passado foi quente.", ((2016, 6, 1), (2016, 9, 1))),
    ("Verão de 2019", ((2019, 6, 1), (2019, 9, 1))),
    ("Este verão a cidade estava cheia.", SUMMER),
    ("Durante o verão, os turistas chegam.", SUMMER),
    ("Chegou o verão e as aulas acabaram.", SUMMER),
    ("Os turistas chegam no verão.", SUMMER),
    ("As férias de verão começam em julho.", ((2017, 7, 1), (2017, 8, 1))),
    ("Eles verão o filme amanhã.", ((2017, 6, 29), (2017, 6, 30))),
    ("Adoro o Verão.", SUMMER),
    ("O Verão passado foi bom.", ((2016, 6, 1), (2016, 9, 1))),
    ("Em Verão o calor aperta.", SUMMER),
    ("Vamos ao campo no verão uma vez por ano.", SUMMER),
    ("Este verão os turistas vão ao Algarve.", SUMMER),
    ("Passei o verão em Lisboa.", SUMMER),
    ("Gosto do verão.", SUMMER),
    ("Vamos à praia no verão", SUMMER),
    ("Fomos a Faro no Verão.", SUMMER),
    ("Desde o verão que não chove.", ((2017, 6, 1), (2017, 6, 28))),
]

NO_DATE_ROWS = [
    "Verão é a minha estação preferida.",
    "verão o calor",
    "Se subirem pela trilha da esquerda, os turistas verão uma cachoeira "
    "escondida entre as pedras cobertas de musgo.",
    "Os visitantes do museu verão uma coleção rara de mapas antigos do "
    "litoral baiano.",
    "Quando abrirem as cortinas do teatro, os convidados verão um cenário "
    "inteiramente pintado à mão pelos alunos da escola.",
    "Quando abrirem a cortina do teatro, as crianças verão um dragão de papel "
    "enorme pendurado sobre o palco.",
    "Os turistas que subirem a trilha da serra verão uma cachoeira escondida "
    "entre as pedras cobertas de musgo.",
    "Vocês verão que tenho razão.",
    "Eles verão isso depois.",
    "Eles verão tudo.",
    "As crianças verão um filme.",
    "Os alunos verão muitos barcos.",
    "Elas verão uma peça no teatro.",
    "Quando chegarem, verão o mar.",
    "Os pais verão as notas.",
]


def bounds(text, lang):
    result = extract_timespan(text, anchor=ANCHOR, lang=lang)
    if result is None:
        return None
    span = result.span
    return ((span.start.year, span.start.month, span.start.day),
            (span.end.year, span.end.month, span.end.day))


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("text,expected", SEASON_ROWS)
def test_season_and_other_dates_stay(text, expected, lang):
    assert bounds(text, lang) == expected


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("text", NO_DATE_ROWS)
def test_verb_reading_has_no_date(text, lang):
    assert bounds(text, lang) is None
