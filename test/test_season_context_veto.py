"""A bare season after "every" or after a concessive word names no date.

"ogni inverno" is a recurrence.  "même en plein été" and "zelfs midden in
de zomer" set the season against the clause.  A season with a year or a
plain time preposition keeps its reading, and so does a season in a
later clause than the concessive word.

The anchor is Tuesday 2017-06-27.  Meteorological summer of the northern
hemisphere starts on 1 June, so summer 2017 starts on 2017-06-01 and summer
2018 on 2018-06-01.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def day(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    if got is None:
        return None
    s = got.span.start
    return date(s.year, s.month, s.day)


@pytest.mark.parametrize("lang,text", [
    ("fr", "Chaque fois que j'entends un chant de Noël à la radio, même en plein été, je souris."),
    ("fr", "L'odeur de la cannelle me rappelle mon enfance, même en plein été."),
    ("it", "Il profumo del panettone mi mette allegria, persino in piena estate."),
    ("it", "Mia nonna sforna biscotti alla cannella ogni inverno."),
    ("nl", "Ik krijg meteen dat warme kerstgevoel, zelfs midden in de zomer."),
    ("pt-PT", "A minha avó faz sopa quente, mesmo no verão."),
])
def test_season_in_context_names_no_date(lang, text):
    assert day(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("fr", "On part en vacances en plein été.", date(2017, 6, 1)),
    ("fr", "Même en été 2018 nous resterons ici.", date(2018, 6, 1)),
    ("it", "In estate andiamo al mare.", date(2017, 6, 1)),
    ("nl", "In de zomer gaan we naar zee.", date(2017, 6, 1)),
    ("it", "Ci vediamo anche in estate.", date(2017, 6, 1)),
    ("pt-PT", "Ele disse isso mesmo, e no verão vamos à praia.", date(2017, 6, 1)),
    ("it", "Anche lui lo sa: in estate andiamo al mare.", date(2017, 6, 1)),
    ("nl", "Zelfs hij weet het, in de zomer gaan we weg.", date(2017, 6, 1)),
    ("pt-PT", "Foi mesmo assim; no verão vamos viajar.", date(2017, 6, 1)),
    ("fr", "Il a dit la même chose, puis en été nous partons.", date(2017, 6, 1)),
    ("fr", "C'est la même chose en été.", date(2017, 6, 1)),
])
def test_season_with_a_time_cue_still_reads(lang, text, want):
    assert day(text, lang) == want
