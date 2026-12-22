"""A noun before "um dia útil" is no connector: "sob o sol, um dia útil
parece longo" names no date.  "sol" is in marker_weather_noun.voc, which
lists nouns, not linking words.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text", [
    "Para quem trabalha nas obras sob o sol, um dia útil parece sempre mais longo.",
    "Com tanto sol, um dia útil custa mais a passar.",
])
def test_indefinite_business_word_after_noun_is_no_date(text):
    assert extract_timespan(text, "pt-PT", ANCHOR) is None


# Only pt sets business_article_skips_word_classes.  A noun before the
# business count elsewhere keeps the dev reading.  Tue 2017-06-27 plus one
# working day is Wed 2017-06-28.
WED = datetime(2017, 6, 28)


@pytest.mark.parametrize("lang,text,when", [
    ("pt-PT", "Entrega em um dia útil", WED),
    ("pt-PT", "Dentro de um dia útil", WED),
    ("pt-PT", "daqui a um dia útil", WED),
    ("nl", "De avond een werkdag later", datetime(2017, 6, 28, 18)),
    ("nl", "Levering de middag een werkdag later", datetime(2017, 6, 28, 12)),
    ("nl", "de dag een werkdag later", WED),
    ("de", "einen Werktag später", WED),
    ("de", "Antwort einen Werktag später", WED),
    ("de", "Wir liefern einen Arbeitstag später", WED),
    ("de", "Er kam einen Arbeitstag später zurück", WED),
    ("de", "ein Werktag später", WED),
    ("de", "Wir melden uns einen Werktag später", WED),
])
def test_business_count_keeps_date(lang, text, when):
    w = when
    assert extract_timespan(text, lang, ANCHOR).span.start == AstroDate(
        w.year, w.month, w.day, w.hour, w.minute)
