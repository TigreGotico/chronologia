"""pt "até hoje": a limit ("until today") names the day; "to this day" names
no date (#1816).  Expected values are set by hand for the anchor Tuesday
2017-06-27 13:04."""
from datetime import datetime

import pytest

from chronologia import Reason
from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

KEEP = [
    ("pt-PT", "O prazo é até hoje.", "2017-06-27T00:00"),
    ("pt-BR", "O prazo é até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "A loja fica aberta até hoje.", "2017-06-27T00:00"),
    ("pt-BR", "A loja fica aberta até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "Posso entregar o relatório até hoje.", "2017-06-27T00:00"),
    ("pt-BR", "As inscrições estão abertas até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "Tens até hoje para responder.", "2017-06-27T00:00"),
    ("pt-BR", "Você tem até hoje para pagar o boleto.", "2017-06-27T00:00"),
    ("pt-BR", "A promoção vale até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "O desconto é válido até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "Espero a resposta até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "A exposição está patente até hoje.", "2017-06-27T00:00"),
    ("pt-BR", "Envie os documentos até hoje, por favor.", "2017-06-27T00:00"),
    ("pt-PT", "O museu abre até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "Hoje vou ao cinema.", "2017-06-27T00:00"),
    ("pt-BR", "A oferta termina hoje.", "2017-06-27T00:00"),
    ("pt-PT", "O pagamento vence até hoje às 18h.", "2017-06-27T18:00"),
    # a leading "até" opens the span at the anchor instant
    ("pt-BR", "Até hoje às 18h você precisa enviar o formulário.",
     "2017-06-27T13:04"),
    ("pt-PT", "Até hoje à noite tens de enviar o formulário.",
     "2017-06-27T13:04"),
    ("pt-BR", "Fico aqui até hoje à noite.", "2017-06-27T19:00"),
    ("pt-PT", "Lembra-me de ligar ao médico hoje.", "2017-06-27T00:00"),
]

# A fronted "até" opens the span at the anchor instant; a later one names the
# whole day.  Either way the span ends at the end of 2017-06-27.
DEADLINE = [
    ("Até hoje o banco fica aberto.", "2017-06-27T13:04"),
    ("Até hoje vale o desconto.", "2017-06-27T13:04"),
    ("Até hoje podem votar.", "2017-06-27T13:04"),
    ("Até hoje tens de pagar a fatura.", "2017-06-27T13:04"),
    ("Até hoje é possível inscrever-se.", "2017-06-27T13:04"),
    ("Até hoje dá para entregar.", "2017-06-27T13:04"),
    ("Mas até hoje dá para entregar.", "2017-06-27T00:00"),
    ("Que até hoje entreguem o relatório.", "2017-06-27T00:00"),
    ("Até hoje mesmo podem votar.", "2017-06-27T13:04"),
    ("Até hoje inclusive podem votar.", "2017-06-27T13:04"),
    ("Até hoje é o último dia.", "2017-06-27T13:04"),
    ("Até hoje não podem votar.", "2017-06-27T13:04"),
    ("Lembro que até hoje o prazo é válido.", "2017-06-27T00:00"),
    ("Lembra-te: até hoje tens de pagar.", "2017-06-27T00:00"),
    ("Lembra que até hoje tens de pagar.", "2017-06-27T00:00"),
    ("Lembra até hoje de pagar a conta.", "2017-06-27T00:00"),
    ("Até hoje não fechem a porta.", "2017-06-27T13:04"),
    ("Até hoje não deixem de pagar.", "2017-06-27T13:04"),
    ("Até hoje não esqueçam de votar.", "2017-06-27T13:04"),
    ("Até hoje não se pode estacionar.", "2017-06-27T13:04"),
    ("Até hoje eu penso entregar o trabalho.", "2017-06-27T13:04"),
    ("Até hoje acho que devo pagar.", "2017-06-27T13:04"),
    ("Até hoje eu acho que deves entregar.", "2017-06-27T13:04"),
    ("Até hoje sinto que tenho de pagar.", "2017-06-27T13:04"),
    ("Até hoje acho importante votar.", "2017-06-27T13:04"),
    ("Até hoje acho bom pagar a conta.", "2017-06-27T13:04"),
    ("Até hoje acho preferível votar.", "2017-06-27T13:04"),
    ("Até hoje penso em pagar a conta.", "2017-06-27T13:04"),
    ("Até hoje guardamos a mesa para vocês.", "2017-06-27T13:04"),
    ("Até hoje eu guardo o lugar.", "2017-06-27T13:04"),
    ("Até hoje concordo que devem pagar.", "2017-06-27T13:04"),
]

HABITUAL = [
    ("pt-PT", "A tradição continua até hoje.", "2017-06-27T00:00"),
    ("pt-BR", "Essa casa existe até hoje.", "2017-06-27T00:00"),
    ("pt-PT", "O costume perdura até hoje.", "2017-06-27T00:00"),
]

CHANGE = [
    ("pt-BR", "Lembro até hoje de uma manhã de inverno em que meu avô me "
              "levou para pescar no rio antes de o sol nascer."),
    ("pt-BR", "Minha mãe disse que eu devia estudar, e até hoje eu concordo "
              "com ela."),
    ("pt-BR", "Minha avó sempre dizia que o espírito natalino começa no "
              "cheiro do panetone, e até hoje eu concordo com ela."),
    ("pt-BR", "Lembro até hoje do cheiro da casa da minha avó."),
    ("pt-PT", "Recordo até hoje aquela viagem a Coimbra."),
    ("pt-PT", "Até hoje acredito em ti."),
    ("pt-BR", "Até hoje acredito em ti."),
]


def start(got):
    return str(got.span.start)[:16]


@pytest.mark.parametrize("lang,text,expected", KEEP)
def test_limit_keeps_today(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None and start(got) == expected
    assert Reason.HABITUAL not in got.reasons


@pytest.mark.parametrize("lang", ["pt-PT", "pt-BR"])
@pytest.mark.parametrize("text,expected", DEADLINE)
def test_deadline_keeps_today(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert (start(got), str(got.span.end)[:16]) == (expected, "2017-06-28T00:00")
    assert got.reasons == frozenset()


@pytest.mark.parametrize("lang,text,expected", HABITUAL)
def test_duration_verb_keeps_today_with_reason(lang, text, expected):
    got = extract_timespan(text, lang, ANCHOR)
    assert start(got) == expected
    assert got.reasons == {Reason.HABITUAL}


@pytest.mark.parametrize("lang,text,expected", HABITUAL)
def test_duration_verb_refused_on_request(lang, text, expected):
    assert extract_timespan(text, lang, ANCHOR,
                            refuse=frozenset({Reason.HABITUAL})) is None


@pytest.mark.parametrize("lang,text", CHANGE)
def test_to_this_day_names_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


MISSED = [
    "Até hoje não recebi o pagamento.",
    "Até hoje nunca vi neve.",
    "E até hoje ninguém explicou o motivo.",
    "Até hoje guardo a carta que me escreveste.",
    "Até hoje penso nisso.",
]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1879 a fronted «até hoje» with a negated past or a verb of memory or opinion")
def test_other_persistive_senses_name_no_date():
    assert [extract_timespan(t, "pt-PT", ANCHOR) for t in MISSED] \
        == [None] * len(MISSED)
