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
    ("Rond Augustus komt hij terug.", 8, 1),
    ("Per Augustus ben ik met pensioen.", 8, 1),
    ("Tegen Augustus is het klaar.", 8, 1),
    ("Omstreeks Augustus komt hij.", 8, 1),
    ("Uiterlijk Augustus beslissen we.", 8, 1),
    ("Hij komt pas Augustus terug.", 8, 1),
    ("Vóór Augustus moet het klaar.", 8, 1),
    ("Ná Augustus begint het schooljaar.", 8, 1),
    ("In de loop van Augustus beslissen we.", 8, 1),
    ("Begin van Augustus gaan we weg.", 8, 1),
    ("Aan het eind van Augustus sluiten we.", 8, 21),
    ("In het midden van Augustus is het druk.", 8, 11),
])
def test_month_after_a_date_word_stays_a_plain_date(text, month, day):
    r = extract_timespan(text, anchor=ANCHOR, lang="nl")
    assert (r.span.start.month, r.span.start.day) == (month, day)
    assert not r.reasons


@pytest.mark.xfail(strict=True, reason="#1803: «van» before a capital month is read as 'of', not as a range start")
def test_range_with_van_carries_no_reason():
    r = extract_timespan("Het festival is van Juli tot Augustus.", anchor=ANCHOR, lang="nl")
    assert (r.span.start.month, r.span.end.month) == (7, 9)
    assert not r.reasons
