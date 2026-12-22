"""'every weekday' / 'every weekend' in Scandinavian, Germanic and Romance
locales: the class words (marker_weekday.voc / marker_weekend.voc) were
missing, so "hver hverdag kl 7" found no recurrence at all."""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2026, 12, 14, 19, 40)
WORKWEEK = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
WEEKEND = "FREQ=WEEKLY;BYDAY=SA,SU"


@pytest.mark.parametrize("lang, text, rule, rest", [
    ("da", "fortæl mig vejret hver hverdag kl 7", WORKWEEK + ";BYHOUR=7", "fortæl mig vejret"),
    ("da", "hver hverdag klokken 6.30 tænd lyset", WORKWEEK + ";BYHOUR=6;BYMINUTE=30", "tænd lyset"),
    ("da", "spil radio hver weekend kl 9", WEEKEND + ";BYHOUR=9", "spil radio"),
    ("sv", "varje vardag klockan 7", WORKWEEK + ";BYHOUR=7", ""),
    ("sv", "varje helg klockan 9", WEEKEND + ";BYHOUR=9", ""),
    ("nb", "hver hverdag klokka 7", WORKWEEK + ";BYHOUR=7", ""),
    ("nb", "hver helg klokka 9", WEEKEND + ";BYHOUR=9", ""),
    ("de", "jedes Wochenende um 9", WEEKEND + ";BYHOUR=9", ""),
    ("nl", "elk weekend om 9 uur", WEEKEND + ";BYHOUR=9", ""),
    ("fr", "chaque week-end à 9 heures", WEEKEND + ";BYHOUR=9", ""),
    ("es", "cada fin de semana a las 9", WEEKEND + ";BYHOUR=9", ""),
    ("pt", "todos os fins de semana às 9", WEEKEND + ";BYHOUR=9", ""),
    ("ca", "cada cap de setmana a les 9", WEEKEND + ";BYHOUR=9", ""),
    ("gl", "cada fin de semana ás 9", WEEKEND + ";BYHOUR=9", ""),
])
def test_class_words(lang, text, rule, rest):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is not None, text
    assert found[0].to_string() == rule
    assert found[1] == rest


@pytest.mark.parametrize("lang, text", [
    ("da", "fortæl om mandag"),
    ("da", "tænd for varmen i bilen om en time"),
])
def test_no_recurrence_invented(lang, text):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is None or "BYDAY=MO,TU,WE,TH,FR" not in found[0].to_string()
