"""Dutch "morgen" is also an old land measure, not only "tomorrow".

WNT, MORGEN III: "Benaming van een landmaat die niet overal even groot is. De in
Nederland meest voorkomende morgen is de Rijnlandsche morgen , van 8516 M² of
ruim 4 / 5 van een H.A." (also "per morgen lands berekend", "de morgen op 600
roeden genomen").  After a determiner, a number or "in", and before a land noun,
it is the measure and names no date.  Anchor Wednesday 2017-06-28 10:00, so
"tomorrow" is 2017-06-29 up to 2017-06-30.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 28, 10, 0)
TOMORROW = (datetime(2017, 6, 29), datetime(2017, 6, 30))

MEASURE = [
    "De oude boer verpachtte zijn laatste morgen weiland aan de buurman met de rode tractor.",
    "Langs de dijk pachtte de boer een morgen hooiland van de kerk, waar zijn koeien graag graasden.",
    "De oude boer kocht stilletjes nog een morgen grond bij de rivier, tot grote ergernis van zijn buren.",
    "De boer kocht er stilletjes nog een morgen weiland bij, tot grote ergernis van zijn buren.",
    "Het oude kadaster vermeldt de oppervlakte van die akkers nog keurig in morgen en roeden.",
    "De oude boer verkocht met pijn in het hart zijn laatste morgen weiland aan de buurman.",
    "Ik koop een morgen bos.",
]

TOMORROW_ROWS = [
    "Gate 12. Morgen land ik in Rome.",
    "Het was 2-1. Morgen land ik in Rome.",
    "Ik zie er een. Morgen land ik.",
    "Ik werk tot 5 morgen grond ik de muur.",
    "Morgen ga ik naar de markt.",
    "Ik zie je morgen.",
    "Morgen weiland maaien we het gras.",
    "morgen weiland bezoeken",
    "morgen land ik in Amsterdam",
    "Morgen, land ik pas laat.",
    "Morgen en overmorgen ben ik vrij.",
    "morgen grond ik de muur",
    "Ik wil morgen land kopen.",
    "We bezoeken morgen een akker.",
    "Zie je morgen in het bos?",
    "Hij komt morgen bos kappen.",
    "Ik land morgen en grond de muur.",
    "De boer maait morgen het weiland.",
    "Hij verkoopt de akker morgen.",
    "Het weiland is voor morgen.",
    "Wat doen we morgen?",
]


@pytest.mark.parametrize("text", MEASURE)
def test_measure_names_no_date(text):
    assert extract_timespan(text, "nl", ANCHOR) is None


@pytest.mark.parametrize("text", TOMORROW_ROWS)
def test_tomorrow_stays(text):
    found = extract_timespan(text, "nl", ANCHOR)
    assert (found.span.start.datetime(), found.span.end.datetime()) == TOMORROW


def test_tot_morgen_reaches_end_of_tomorrow():
    found = extract_timespan("Tot morgen!", "nl", ANCHOR)
    assert (found.span.start.datetime(), found.span.end.datetime()) == (
        ANCHOR, TOMORROW[1])


def test_morgen_om_nine():
    found = extract_timespan("morgen om 9 uur", "nl", ANCHOR)
    assert found.span.start.datetime() == datetime(2017, 6, 29, 9)


def test_morgenochtend_is_tomorrow_morning():
    found = extract_timespan("Ik ga morgenochtend weg.", "nl", ANCHOR)
    assert (found.span.start.datetime(), found.span.end.datetime()) == (
        datetime(2017, 6, 29, 6), datetime(2017, 6, 29, 12))


@pytest.mark.parametrize("text", [
    "Ik kom om 8 morgen, land ik dan?",
    "Om 3 morgen land ik.",
    "Om half 8 morgen land ik.",
])
def test_tomorrow_with_a_clock_stays(text):
    assert extract_timespan(text, "nl", ANCHOR)[0].start_datetime.date() == date(2017, 6, 29)


@pytest.mark.parametrize("text", [
    "Ik vertrek om acht. Morgen land ik in Rome.",
    "Hij belt om 8, morgen land ik.",
])
def test_the_clock_before_tomorrow_in_the_next_clause_is_the_next_one(text):
    # said at 10:00, the next eight o'clock is 20:00
    assert extract_timespan(text, "nl", ANCHOR)[0].start_datetime == datetime(2017, 6, 28, 20)
