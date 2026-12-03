"""An indefinite article before a business-day word names a kind of day, not
a date, unless an in/after lead stands before it or a trail word follows; a modifier right after the unit makes it no count
("dentro de um dia útil", "einen Werktag später").  Anchor Tue 2017-06-27.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)

NO_DATE = [
    ("pt-PT", "Depois de um dia útil tão cansativo, só me apetece chegar a casa e descansar no sofá."),
    ("pt-PT", "Depois de um dia útil passado entre reuniões e telefonemas, a Marta só queria descansar."),
    ("pt-PT", "Quando o trabalho nos dá prazer, até um dia útil cheio de reuniões parece passar mais depressa."),
    ("pt-PT", "Depois de um dia útil inteiro ao telefone, estou rouco."),
    ("de", "Ein Arbeitstag in der Pflege verlangt oft mehr Geduld, als man von außen vermuten würde."),
    ("de", "Für viele Pflegekräfte fühlt sich ein Arbeitstag oft endlos an."),
    ("de", "Nach einem Arbeitstag voller Termine bin ich müde."),
]


@pytest.mark.parametrize("lang,text", NO_DATE)
def test_article_business_noun_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


KEEP = [
    ("pt-PT", "Dentro de um dia útil estará pronto.", (2017, 6, 28)),
    ("pt-PT", "Entrega em um dia útil", (2017, 6, 28)),
    ("pt-PT", "A entrega faz-se em 2 dias úteis.", (2017, 6, 29)),
    ("pt-PT", "Após um dia útil recebe a resposta.", (2017, 6, 28)),
    ("pt-PT", "O reembolso é feito ao fim de um dia útil.", (2017, 6, 28)),
    ("pt-PT", "Em um dia útil o pagamento cai.", (2017, 6, 28)),
    ("pt-PT", "Daqui a um dia útil está pronto.", (2017, 6, 28)),
    ("de", "Nach einem Werktag erhalten Sie die Antwort.", (2017, 6, 28)),
    ("de", "Die Lieferung erfolgt in einem Arbeitstag.", (2017, 6, 28)),
    ("de", "Wir liefern einen Arbeitstag später", (2017, 6, 28)),
    ("de", "Die Lieferung erfolgt innerhalb von 3 Arbeitstagen.", (2017, 6, 30)),
]


@pytest.mark.parametrize("lang,text,ymd", KEEP)
def test_counted_business_day_keeps_date(lang, text, ymd):
    assert extract_timespan(text, lang, ANCHOR).span.start == AstroDate(*ymd)
