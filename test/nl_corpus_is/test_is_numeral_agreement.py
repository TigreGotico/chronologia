"""Numeral agreement: one to four inflect, five and up never do.

Icelandic numerals are not governed by a counting rule -- 1..4 are strong
adjectives agreeing in case, gender and number with the noun they count, and
everything from five up is an invariant token.  A compound inflects its last
element only, so 21 agrees on its one and a teen (a single invariant word)
agrees not at all.

The forms and the phrases are typed by hand from the declension tables that
:mod:`chronologia.extract.numfold_icelandic` cites.
"""
from datetime import timedelta

import pytest
from dateutil.relativedelta import relativedelta

from chronologia.extract.numfold_icelandic import read_run

from ._corpus import ANCHOR, ad, start

# -- each form reads its value ----------------------------------------------

@pytest.mark.parametrize("phrase,value", [
    ("einn", 1), ("ein", 1), ("eitt", 1), ("eina", 1), ("einum", 1),
    ("einni", 1), ("einu", 1), ("eins", 1), ("einnar", 1), ("tveir", 2),
    ("tvær", 2), ("tvö", 2), ("tvo", 2), ("tveimur", 2), ("tveggja", 2),
    ("þrír", 3), ("þrjár", 3), ("þrjú", 3), ("þrjá", 3), ("þremur", 3),
    ("þriggja", 3), ("fjórir", 4), ("fjórar", 4), ("fjögur", 4), ("fjóra", 4),
    ("fjórum", 4), ("fjögurra", 4),
])
def test_each_form_of_one_to_four_reads(phrase, value):
    assert read_run(phrase) == value


@pytest.mark.parametrize("phrase,value", [
    ("tuttugu og einn", 21), ("tuttugu og eitt", 21), ("tuttugu og tvær", 22),
    ("tuttugu og þremur", 23), ("tuttugu og fjögur", 24),
    ("þrjátíu og einn", 31), ("tuttugu og fimm", 25), ("hundrað og einn", 101),
    ("hundrað", 100), ("tvö hundruð", 200), ("tuttugu og einum", 21),
])
def test_a_compound_inflects_its_last_element(phrase, value):
    assert read_run(phrase) == value


# -- the counted noun -------------------------------------------------------

@pytest.mark.parametrize("phrase,n", [
    ("eftir einn dag", 1), ("eftir tvo daga", 2), ("eftir þrjá daga", 3),
    ("eftir fjóra daga", 4), ("eftir fimm daga", 5), ("eftir tólf daga", 12),
    ("eftir tuttugu daga", 20),
])
def test_days_ahead(phrase, n):
    assert start(phrase) == ad(ANCHOR + timedelta(days=n))


@pytest.mark.parametrize("phrase,n", [
    ("fyrir einni viku", 1), ("fyrir tveimur vikum", 2),
    ("fyrir þremur vikum", 3), ("fyrir fjórum vikum", 4),
    ("fyrir fimm vikum", 5), ("fyrir ellefu vikum", 11),
    ("fyrir tuttugu vikum", 20),
])
def test_weeks_ago(phrase, n):
    assert start(phrase) == ad(ANCHOR - timedelta(weeks=n))


@pytest.mark.parametrize("phrase,n", [
    ("fyrir einu ári", 1), ("fyrir tveimur árum", 2), ("fyrir þremur árum", 3),
    ("fyrir fjórum árum", 4), ("fyrir fimm árum", 5), ("fyrir tíu árum", 10),
    ("fyrir hundrað árum", 100),
])
def test_years_ago(phrase, n):
    assert start(phrase) == ad(ANCHOR - relativedelta(years=n))


@pytest.mark.parametrize("phrase,n", [
    ("eftir tvær mínútur", 2), ("eftir þrjár mínútur", 3),
    ("eftir fjórar mínútur", 4), ("eftir fimm mínútur", 5),
    ("eftir fimmtán mínútur", 15), ("eftir þrjátíu mínútur", 30),
    ("eftir fjörutíu og fimm mínútur", 45),
])
def test_minutes_ahead(phrase, n):
    assert start(phrase) == ad(ANCHOR + timedelta(minutes=n))


@pytest.mark.parametrize("phrase,n", [
    ("fyrir einum degi", 1), ("fyrir tveimur dögum", 2),
    ("fyrir þremur dögum", 3), ("fyrir fjórum dögum", 4),
    ("fyrir fimm dögum", 5), ("fyrir tíu dögum", 10),
    ("fyrir ellefu dögum", 11), ("fyrir tólf dögum", 12),
    ("fyrir tuttugu dögum", 20), ("fyrir þrjátíu dögum", 30),
    ("fyrir hundrað dögum", 100),
])
def test_days_ago(phrase, n):
    assert start(phrase) == ad(ANCHOR - timedelta(days=n))


@pytest.mark.parametrize("phrase,delta", [
    ("eftir eina viku", timedelta(weeks=1)),
    ("eftir tvær vikur", timedelta(weeks=2)),
    ("eftir þrjár vikur", timedelta(weeks=3)),
    ("eftir fjórar vikur", timedelta(weeks=4)),
    ("eftir fimm vikur", timedelta(weeks=5)),
])
def test_feminine_week_agreement(phrase, delta):
    """The feminine accusative of two is "tvær", not the masculine "tvo": a
    fold that ignored gender would spell -- and read -- the wrong word."""
    assert start(phrase) == ad(ANCHOR + delta)


@pytest.mark.parametrize("phrase,n", [
    ("eftir eitt ár", 1), ("eftir tvö ár", 2), ("eftir þrjú ár", 3),
    ("eftir fjögur ár", 4), ("eftir fimm ár", 5),
])
def test_neuter_year_agreement(phrase, n):
    assert start(phrase) == ad(ANCHOR + relativedelta(years=n))


@pytest.mark.parametrize("phrase,value", [
    ("tuttugu og einn", 21), ("þrjátíu og tveir", 32),
    ("hundrað og fimm", 105), ("fimm hundruð", 500), ("eitt þúsund", 1000),
    ("níutíu og níu", 99), ("ellefu", 11), ("núll", 0),
])
def test_run_reader(phrase, value):
    assert read_run(phrase) == value


@pytest.mark.parametrize("phrase", ["og", "júní", "dagur", "hálf"])
def test_run_reader_refuses_a_non_number(phrase):
    assert read_run(phrase) is None
