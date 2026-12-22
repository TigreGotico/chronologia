"""The first number of a spelled range of time units is no year.

"durou entre dois mil e três mil horas ontem" is a stay of 2000 to 3000 hours
that ends or starts at the day word, so the event starts on "ontem".  A row
with no day word has no start.  Anchor: Friday 2026-01-30 10:00, so yesterday
is Thursday 29 January, "amanhã" is Saturday 31 January, "na segunda" is
Monday 2 February and "na sexta" is Friday 30 January.
"""
from datetime import date, datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event

ANCHOR = datetime(2026, 1, 30, 10, 0)

DAY_WORD = [
    ("pt", "durou entre dois mil e três mil horas ontem", date(2026, 1, 29)),
    ("pt", "a viagem durou entre dois mil e três mil minutos na segunda",
     date(2026, 2, 2)),
    ("pt", "entre dois mil e três mil segundos na sexta", date(2026, 1, 30)),
    ("pt", "durou entre dois mil e três mil dias ontem", date(2026, 1, 29)),
    ("pt", "entre dois mil e três mil dias a partir de amanhã",
     date(2026, 1, 31)),
    ("pt-BR", "durou entre dois mil e três mil horas ontem",
     date(2026, 1, 29)),
    ("pt", "durou desde dois mil até três mil horas ontem",
     date(2026, 1, 29)),
    ("en", "it lasted between two thousand and three thousand hours "
     "yesterday", date(2026, 1, 29)),
    ("es", "duró entre dos mil y tres mil horas ayer", date(2026, 1, 29)),
    ("fr", "ça a duré entre deux mille et trois mille heures hier",
     date(2026, 1, 29)),
    ("de", "es dauerte zwischen zweitausend und dreitausend Stunden gestern",
     date(2026, 1, 29)),
]

NO_DAY_WORD = [
    ("pt", "de dois mil a três mil dias"),
    ("pt", "desde dois mil até três mil dias"),
    ("pt-BR", "de dois mil a três mil horas"),
]


@pytest.mark.parametrize("lang,text,day", DAY_WORD)
def test_the_event_starts_at_the_day_word(lang, text, day):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert event.span.start.datetime().date() == day


@pytest.mark.parametrize("lang,text", NO_DAY_WORD)
def test_a_range_of_lengths_with_no_day_word_has_no_start(lang, text):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert event is None or event.span is None


def test_a_year_after_a_length_stays_the_date():
    event = extract_event("durou três horas em dois mil e dez", "pt",
                          anchor=ANCHOR)
    assert event.span.start.datetime() == datetime(2010, 1, 1)
    assert event.duration == timedelta(hours=3)


@pytest.mark.parametrize("lang,text,start", [
    ("en", "meeting for two hours in 2027", datetime(2027, 1, 1)),
    ("es", "reunión de dos horas en 2027", datetime(2027, 1, 1)),
    ("de", "Besprechung für zwei Stunden in 2027", datetime(2027, 1, 1)),
    ("pt", "reunião de duas horas em 2027", datetime(2027, 1, 1)),
])
def test_a_year_that_no_range_word_joins_to_the_length_is_the_date(
        lang, text, start):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert event.span.start.datetime() == start
    assert event.duration == timedelta(hours=2)


@pytest.mark.parametrize("lang,text", [
    ("en", "between 3 and 5 days"), ("pt", "entre 3 e 5 dias"),
    ("es", "entre 3 y 5 días"), ("de", "zwischen 3 und 5 Tagen"),
    ("fr", "entre 3 et 5 jours"), ("pt", "3 a 5 dias"),
])
def test_a_range_of_counts_is_a_length_with_no_word_left(lang, text):
    found = extract_duration(text, lang, anchor=ANCHOR)
    assert found.duration == timedelta(days=5)
    assert found.remainder == ""
