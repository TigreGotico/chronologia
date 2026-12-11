"""A holiday or a season in a generic clause names no date (#1847).

Anchor Tuesday 2017-06-27 13:04.  Expected values come from the calendar by
hand: the next Christmas is 2017-12-25, the next Christmas Eve 2017-12-24, the
last Christmas 2016-12-25, the next Easter 2018-04-01 (Western computus), the
next Diwali 2017-10-19, and the Hindi winter starts on 1 December.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=frozenset(Reason))
    return got and got.span.start


KEEP = [
    ("pt-PT", "No Natal vamos a Lisboa.", "2017-12-25T00:00"),
    ("pt-PT", "Este Natal fico em casa.", "2017-12-25T00:00"),
    ("pt-PT", "Neste Natal quero paz.", "2017-12-25T00:00"),
    ("pt-PT", "No próximo Natal vamos aos Açores.", "2017-12-25T00:00"),
    pytest.param("pt-PT", "No Natal passado fomos ao Porto.", "2016-12-25T00:00",
                 marks=pytest.mark.xfail(strict=True, reason="#1866: «Natal passado» reads the next Christmas")),
    pytest.param("pt-PT", "A consoada é amanhã.", "2017-06-28T00:00",
                 marks=pytest.mark.xfail(strict=True, reason="#1867: the holiday wins over «amanhã»")),
    ("pt-PT", "Amanhã é a consoada.", "2017-06-28T00:00"),
    ("pt-PT", "A festa é no Natal.", "2017-12-25T00:00"),
    ("pt-PT", "O jantar é na consoada.", "2017-12-24T00:00"),
    ("pt-PT", "A ideia é reunir a família no Natal.", "2017-12-25T00:00"),
    ("pt-PT", "No Natal às 20h jantamos com a avó.", "2017-12-25T20:00"),
    ("pt-PT", "Na consoada às 21:00 abrimos os presentes.", "2017-12-24T21:00"),
    ("pt-PT", "É sagrado no Natal de 2018.", "2018-12-25T00:00"),
    ("pt-PT", "Na Páscoa vou ver os meus pais.", "2018-04-01T00:00"),
    ("pt-PT", "Vamos jantar fora na Páscoa.", "2018-04-01T00:00"),
    ("pt-PT", "No dia de Natal almoçamos com os avós.", "2017-12-25T00:00"),
    ("pt-PT", "O bolo é para o Natal.", "2017-12-25T00:00"),
    ("pt-BR", "No Natal a gente viaja pra praia.", "2017-12-25T00:00"),
    ("pt-BR", "A ceia é no Natal, lá em casa.", "2017-12-25T00:00"),
    ("en", "At Christmas we fly home.", "2017-12-25T00:00"),
    ("en", "On Christmas at 9 pm we open the gifts.", "2017-12-25T21:00"),
    ("en", "We fly home on Christmas Eve.", "2017-12-24T00:00"),
    ("es", "En Navidad volvemos a casa.", "2017-12-25T00:00"),
    ("es", "En Nochebuena cenamos en casa de mis padres.", "2017-12-24T00:00"),
    ("de", "An Weihnachten fahren wir nach Hause.", "2017-12-25T00:00"),
    ("fr", "À Noël nous rentrons à la maison.", "2017-12-25T00:00"),
    ("hi", "क्रिसमस पर हम घर जाएँगे।", "2017-12-25T00:00"),
    ("hi", "क्रिसमस को हम चर्च जाएँगे।", "2017-12-25T00:00"),
    ("hi", "दिवाली पर हम घर जाएँगे।", "2017-10-19T00:00"),
    ("hi", "सर्दियों में हम शिमला जाएँगे।", "2017-12-01T00:00"),
    ("hi", "इस सर्दी हम शिमला जाएँगे।", "2017-12-01T00:00"),
    ("hi", "अगली सर्दियों में हम घर जाएँगे।", "2017-12-01T00:00"),
    ("hi", "सर्दियों के मौसम में हम घूमने जाएँगे।", "2017-12-01T00:00"),
    ("hi", "सर्दियाँ", "2017-12-01T00:00"),
    ("hi", "सर्दियों ही में चलेंगे।", "2017-12-01T00:00"),
    ("hi", "जो सर्दियाँ आएँगी वे ठंडी होंगी।", "2017-12-01T00:00"),
    ("hi", "सर्दियाँ शुरू होंगी।", "2017-12-01T00:00"),
    ("pt-PT", "O jantar é cedo no Natal.", "2017-12-25T00:00"),
    ("pt-PT", "O almoço é tarde na Páscoa.", "2018-04-01T00:00"),
    ("pt-BR", "A ceia é cedo no Natal.", "2017-12-25T00:00"),
]

DROP = [
    ("pt-PT", "Lá em casa, o bacalhau é sagrado no Natal."),
    ("pt-PT", "O bolo-rei é obrigatório no Natal."),
    ("pt-PT", "As rabanadas são típicas na consoada."),
    ("pt-PT", "A missa do galo é tradição na consoada."),
    ("pt-PT", "O peru é rei no Natal, e ninguém discute."),
    ("pt-PT", "A família é tudo no Natal."),
    ("pt-PT", "Os presentes são importantes no Natal, dizem as crianças."),
    ("pt-PT", "A casa é pequena na Páscoa, com tanta gente."),
    ("pt-BR", "Panetone é obrigatório no Natal."),
    ("hi", "मुझे सर्दियाँ बहुत पसंद हैं।"),
    ("hi", "सर्दियाँ मुझे उदास करती हैं।"),
    ("hi", "गर्मियाँ यहाँ बहुत लंबी होती हैं।"),
]


@pytest.mark.parametrize("lang, text, start", KEEP)
def test_dated_holiday_keeps_its_date(lang, text, start):
    got = read(text, lang)
    assert got is not None and got.isoformat()[:16] == start


@pytest.mark.parametrize("lang, text", DROP)
def test_generic_clause_names_no_date(lang, text):
    assert read(text, lang) is None
