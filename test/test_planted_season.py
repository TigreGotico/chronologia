"""Portuguese «primavera» as the object of a planting verb is the plant
(Priberam s.v. "primavera", 7), not the season (#1817)."""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

# Meteorological seasons: northern spring is March to May, southern spring
# (pt-BR) is September to November; the end is exclusive.
SPRING_2017 = ("2017-03-01", "2017-06-01")
SPRING_2018 = ("2018-03-01", "2018-06-01")
SUMMER_2017 = ("2017-06-01", "2017-09-01")
AUTUMN_2017 = ("2017-09-01", "2017-12-01")
WINTER_2017 = ("2017-12-01", "2018-03-01")
BR_WINTER_2017 = ("2017-06-01", "2017-09-01")
BR_SPRING_2017 = ("2017-09-01", "2017-12-01")


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=frozenset(Reason))
    return got and (str(got.span.start)[:10], str(got.span.end)[:10])


@pytest.mark.parametrize("text, lang", [
    ("Na varanda da avó, a primavera que ela plantou no vaso de barro já está cheia de flores amarelas.", "pt-PT"),
    ("a primavera que plantei morreu", "pt-PT"),
    ("reguei a primavera", "pt-PT"),
    ("reguei a primavera do vaso", "pt-BR"),
    ("Ela plantou uma primavera no vaso.", "pt-PT"),
    ("A primavera que você plantou secou.", "pt-BR"),
    ("Semeei a primavera no canteiro.", "pt-PT"),
    ("Vou transplantar a primavera para um vaso maior.", "pt-PT"),
    ("A primavera que ele semeou ainda não floriu.", "pt-PT"),
    ("Esqueci-me de regar a minha primavera.", "pt-PT"),
])
def test_planted_season_is_the_plant(text, lang):
    assert read(text, lang) is None


@pytest.mark.parametrize("text, lang, span", [
    ("na primavera vamos a Paris", "pt-PT", SPRING_2017),
    ("esta primavera foi chuvosa", "pt-PT", SPRING_2017),
    ("a primavera chegou", "pt-PT", SPRING_2017),
    ("na primavera passada", "pt-PT", SPRING_2017),
    ("a primavera de 2018", "pt-PT", SPRING_2018),
    ("a primavera que vem", "pt-PT", SPRING_2018),
    ("O verão que ela passou em Paris foi quente.", "pt-PT", SUMMER_2017),
    ("A primavera que nós tivemos foi chuvosa.", "pt-PT", SPRING_2017),
    ("a primavera está cheia de surpresas", "pt-PT", SPRING_2017),
    ("na primavera plantámos tomates", "pt-PT", SPRING_2017),
    ("esta primavera vamos semear alfaces", "pt-PT", SPRING_2017),
    ("plantei tomates na primavera passada", "pt-PT", SPRING_2017),
    ("Regámos a horta. A primavera chegou cedo.", "pt-PT", SPRING_2017),
    ("na primavera plantamos tomates", "pt-BR", BR_SPRING_2017),
    ("Ela regou as flores durante a primavera.", "pt-BR", BR_SPRING_2017),
    ("semeamos o verão inteiro", "pt-PT", SUMMER_2017),
    ("regámos o verão todo", "pt-PT", SUMMER_2017),
    ("plantamos o inverno inteiro", "pt-BR", BR_WINTER_2017),
    ("plantar o outono", "pt-PT", AUTUMN_2017),
    ("o verão que eu plantei batatas foi quente", "pt-PT", SUMMER_2017),
    ("o outono que nós semeámos trigo foi seco", "pt-PT", AUTUMN_2017),
    ("o inverno que regámos pouco foi chuvoso", "pt-PT", WINTER_2017),
    ("regámos a primavera toda", "pt-PT", SPRING_2017),
    ("regamos a primavera toda", "pt-PT", SPRING_2017),
    ("regámos a primavera inteirinha", "pt-PT", SPRING_2017),
    ("regámos a primavera, toda ela", "pt-PT", SPRING_2017),
    ("plantamos a primavera toda", "pt-BR", BR_SPRING_2017),
    ("as plantas a primavera faz crescer", "pt-PT", SPRING_2017),
    ("o rego a primavera enche", "pt-PT", SPRING_2017),
    ("a rega a primavera dispensa", "pt-PT", SPRING_2017),
    ("en primavera vamos a París", "es", SPRING_2017),
    ("la primavera que ella plantó", "es", SPRING_2017),
    ("na primavera imos a Vigo", "gl", SPRING_2017),
    ("a primavera chegou", "gl", SPRING_2017),
])
def test_season_as_time_keeps_its_span(text, lang, span):
    assert read(text, lang) == span
