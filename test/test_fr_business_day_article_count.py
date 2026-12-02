"""French "d'ici / dans / en un jour ouvré" counts one business day.

The anchors come from the calendar: 2017-06-27 is a Tuesday, so one business
day on is Wednesday 2017-06-28; 2017-06-30 is a Friday, so one business day on
is Monday 2017-07-03 (not Saturday the 1st).  A bare "un jour ouvrable" with
no lead word names no offset.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

TUESDAY = datetime(2017, 6, 27, 13, 4)
FRIDAY = datetime(2017, 6, 30, 13, 4)


def _day(text, anchor):
    res = extract_timespan(text, "fr", anchor)
    return res.span.start.date() if res else None


@pytest.mark.parametrize("text", [
    "Votre colis sera livré d'ici un jour ouvré, alors gardez votre téléphone à portée de main.",
    "Votre colis sera livré d'ici un jour ouvrable, alors gardez un œil sur votre boîte aux lettres.",
    "Le colis arrivera d'ici un jour ouvré.",
    "Votre colis sera livré dans un jour ouvré.",
    "Votre colis sera livré dans un jour ouvré, comme prévu.",
])
def test_lead_and_article_count_one_business_day(text):
    assert _day(text, TUESDAY) == date(2017, 6, 28)
    assert _day(text, FRIDAY) == date(2017, 7, 3)


@pytest.mark.parametrize("text", [
    "Un jour ouvrable comme un autre.",
    "Pour un employé, un jour ouvré commence tôt.",
    "Les jours ouvrés sont longs.",
    "Il est ici un jour ouvré sur deux.",
    "J'ai fini le dossier en un jour ouvré.",
    "Il a tout réglé en un jour ouvrable, comme promis.",
    "En un jour ouvré on traite cent dossiers.",
    "Nous sommes d'ici, un jour ouvré suffit pas.",
    "Un jour ouvrable ne ressemble pas à un dimanche.",
])
def test_generic_business_day_names_no_offset(text):
    assert _day(text, TUESDAY) is None
