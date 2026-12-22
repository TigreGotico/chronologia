"""Italian "da" before a plain noun is no range start (#1560).

Anchor Tuesday 2017-06-27 13:04.  Expected values are worked out by hand.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _read(text):
    got = extract_timespan(text, lang="it", anchor=ANCHOR)
    s, e = got.span.start, got.span.end
    return ((s.year, s.month, s.day, s.hour, s.minute),
            (e.year, e.month, e.day, e.hour, e.minute), got.remainder)


@pytest.mark.parametrize("text,start,end", [
    ("Ho prenotato il campo da tennis per oggi alle sei del pomeriggio",
     (2017, 6, 27, 18, 0), (2017, 6, 27, 18, 1)),
    ("Ho preso una tazza da tè per oggi alle 4 del pomeriggio",
     (2017, 6, 27, 16, 0), (2017, 6, 27, 16, 1)),
])
def test_da_before_a_noun_leaves_the_clock_alone(text, start, end):
    got = _read(text)
    assert (got[0], got[1]) == (start, end)


def test_da_before_a_noun_stays_in_the_remainder():
    assert _read("Ho prenotato il campo da tennis per oggi alle sei del pomeriggio")[2] \
        == "Ho prenotato il campo da tennis per"


@pytest.mark.parametrize("text,start,end", [
    ("da lunedì a venerdì", (2017, 7, 3, 0, 0), (2017, 7, 8, 0, 0)),
    ("Il negozio è aperto da lunedì a venerdì", (2017, 7, 3, 0, 0), (2017, 7, 8, 0, 0)),
    ("dal 3 al 5 maggio", (2018, 5, 3, 0, 0), (2018, 5, 6, 0, 0)),
    ("Ho chiamato da casa dal 3 al 5 maggio", (2018, 5, 3, 0, 0), (2018, 5, 6, 0, 0)),
])
def test_da_before_a_date_still_opens_a_range(text, start, end):
    got = _read(text)
    assert (got[0], got[1]) == (start, end)



@pytest.mark.parametrize("text,lang,start,end", [
    ("Το εργαστήρι θα γίνεται από τη Δευτέρα έως και την Πέμπτη της επόμενης εβδομάδας.",
     "el", (2017, 7, 3), (2017, 7, 7)),
    ("Pameran kerajinan tangan dari berbagai daerah itu akan digelar mulai hari Selasa "
     "sampai hari Rabu minggu depan di balai kota.", "id", (2017, 7, 4), (2017, 7, 6)),
])
def test_other_languages_keep_a_range_with_words_after_the_lead(text, lang, start, end):
    got = extract_timespan(text, lang=lang, anchor=ANCHOR).span
    assert ((got.start.year, got.start.month, got.start.day),
            (got.end.year, got.end.month, got.end.day)) == (start, end)
