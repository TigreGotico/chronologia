"""Portuguese «verão» before its object is the future of «ver» (they will
see), not the season (#1808).  Priberam s.v. "ver", futuro do indicativo:
«eles verão»."""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
ARMS = [frozenset(), frozenset(Reason)]


def start(text, lang, refuse):
    got = extract_timespan(text, lang, ANCHOR, refuse=refuse)
    return got and str(got.span.start)[:10]


@pytest.mark.parametrize("refuse", ARMS)
@pytest.mark.parametrize("text, lang", [
    ("Se subirem pela trilha da esquerda, os turistas verão uma cachoeira escondida entre as pedras cobertas de musgo.", "pt-BR"),
    ("Os visitantes do museu verão uma coleção rara de mapas antigos do litoral baiano.", "pt-BR"),
    ("Quando abrirem as cortinas do teatro, os convidados verão um cenário inteiramente pintado à mão pelos alunos da escola.", "pt-BR"),
    ("Quando abrirem a cortina do teatro, as crianças verão um dragão de papel enorme pendurado sobre o palco.", "pt-BR"),
    ("Os turistas que subirem a trilha da serra verão uma cachoeira escondida entre as pedras cobertas de musgo.", "pt-BR"),
    ("Vocês verão um espetáculo inesquecível.", "pt-PT"),
    ("Os leitores verão duas fotografias inéditas.", "pt-BR"),
    ("Eles verão uma diferença enorme.", "pt-PT"),
    ("Os pescadores verão três baleias.", "pt-PT"),
    ("Os moradores verão uma melhoria no bairro.", "pt-BR"),
])
def test_verao_before_its_object_is_the_verb(text, lang, refuse):
    assert start(text, lang, refuse) is None


# Northern summer is June to August; southern summer (pt-BR) starts in
# December.  The anchor is in the northern summer of 2017.
@pytest.mark.parametrize("refuse", ARMS)
@pytest.mark.parametrize("text, lang, want", [
    ("No verão vamos à praia.", "pt-PT", "2017-06-01"),
    ("Este verão foi quente.", "pt-PT", "2017-06-01"),
    ("O verão passado foi seco.", "pt-PT", "2016-06-01"),
    ("O verão de 2018 vai ser quente.", "pt-PT", "2018-06-01"),
    ("O verão chegou.", "pt-PT", "2017-06-01"),
    ("Verão!", "pt-PT", "2017-06-01"),
    ("Passámos o verão a ler.", "pt-PT", "2017-06-01"),
    ("Foi um verão quente.", "pt-PT", "2017-06-01"),
    ("No verão os dias são longos.", "pt-PT", "2017-06-01"),
    ("Neste verão a cidade fica vazia.", "pt-PT", "2017-06-01"),
    ("Durante o verão as praias enchem.", "pt-PT", "2017-06-01"),
    ("É verão a partir de hoje.", "pt-PT", "2017-06-01"),
    ("No próximo verão a família viaja.", "pt-PT", "2018-06-01"),
    ("O nosso verão a dois foi lindo.", "pt-PT", "2017-06-01"),
    ("Depois do verão os alunos voltam.", "pt-PT", "2017-06-01"),
    ("No verão que vem vamos viajar.", "pt-PT", "2018-06-01"),
    ("No verão, uma onda de calor atingiu o país.", "pt-PT", "2017-06-01"),
    ("No verão de 2018 os turistas verão o mar.", "pt-PT", "2018-06-01"),
    ("Verão de 2018", "pt-PT", "2018-06-01"),
    ("Desde o verão que não o vejo.", "pt-PT", "2017-06-01"),
    ("O verão que ela passou em Paris foi quente.", "pt-PT", "2017-06-01"),
    ("No verão vamos viajar para o Nordeste.", "pt-BR", "2017-12-01"),
    ("Neste verão a praia lotou.", "pt-BR", "2017-12-01"),
    ("No verão o rio seca.", "pt-BR", "2017-12-01"),
])
def test_verao_as_the_season_keeps_its_date(text, lang, want, refuse):
    assert start(text, lang, refuse) == want
