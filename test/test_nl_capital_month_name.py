import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime.datetime(2017, 6, 28, 10)


@pytest.mark.parametrize("text", [
    "Keizer Augustus liet in Rome talloze tempels restaureren om zijn macht te tonen.",
    "Keizer Augustus liet in Rome talloze vervallen tempels met glanzend marmer restaureren.",
    "Mijn neef Juni speelt piano.",
])
def test_capital_month_after_a_word_is_a_name(text):
    assert Reason.PROPER_NAME in extract_timespan(text, anchor=ANCHOR, lang="nl").reasons


@pytest.mark.parametrize("text, month, day", [
    ("We gaan in Augustus naar Rome.", 8, 1),
    ("Begin Augustus gaan we op vakantie.", 8, 1),
    ("Op 3 Augustus is het feest.", 8, 3),
    ("Eind Augustus vertrekken we.", 8, 21),
    ("De maand Augustus is warm.", 8, 1),
    ("Sinds Augustus woon ik hier.", 8, 1),
    ("Vanaf Augustus werk ik thuis.", 8, 1),
    ("Volgende Augustus trouwen we.", 8, 1),
    ("In Maart begint de lente.", 3, 1),
    ("We zien elkaar half Augustus.", 8, 1),
    ("We vertrekken op 12 augustus.", 8, 12),
])
def test_month_after_a_date_word_stays_a_plain_date(text, month, day):
    r = extract_timespan(text, anchor=ANCHOR, lang="nl")
    assert (r.span.start.month, r.span.start.day) == (month, day)
    assert not r.reasons
