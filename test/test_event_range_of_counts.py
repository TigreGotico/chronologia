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


@pytest.mark.parametrize("lang,text,start", [
    ("es", "concierto el 20 de junio de 2028 a las 21 horas", (2028, 6, 20)),
    ("es", "reunión el 5 de marzo de 2027 a las 15 horas", (2027, 3, 5)),
    ("it", "concerto il 20 giugno 2028 alle 21 ore", (2028, 6, 20)),
    ("ro", "întâlnire pe 5 martie 2027 la 15 ore", (2027, 3, 5)),
    ("pt", "o hotel abriu em 2019 a duas horas de Lisboa", (2019, 1, 1)),
    ("pt", "festival em agosto de 2027 a duas horas do Porto", (2027, 8, 1)),
    ("es", "el pueblo se fundó en 1850 a tres horas de Sevilla", (1850, 1, 1)),
    ("fr", "réunion en mars 2027 à 10 minutes de la gare", (2027, 3, 1)),
    ("it", "villaggio fondato nel 1950 a 3 ore da Roma", (1950, 1, 1)),
    ("pt", "entrega 2 a 3 dias depois do natal", (2026, 12, 28)),
    ("es", "entrega de 2 a 3 días después de navidad", (2026, 12, 28)),
    ("fr", "livraison 2 à 3 jours après noël", (2026, 12, 28)),
    ("es", "de 9 a 17 horas mañana", (2026, 1, 31)),
    ("es", "garantía desde el 5 de marzo de 2027 hasta 3000 horas de uso", (2027, 3, 5)),
    ("pt", "válido desde 5 de março de 2027 até 3000 horas de uso", (2027, 3, 5)),
    ("fr", "départ le 5 mars 2027 à 2100 heures", (2027, 3, 5)),
    ("it", "partenza il 5 marzo 2027 alle 2100 ore", (2027, 3, 5)),
    ("ro", "plecare pe 5 martie 2027 la 2100 ore", (2027, 3, 5)),
    ("pt", "1º de março de 1995 a 2000 dias", (1995, 3, 1)),
    ("es", "En 2027, hasta 3000 horas de formación gratuita", (2027, 1, 1)),
    ("pt", "em 2027 até 3000 horas de trabalho", (2027, 1, 1)),
    ("fr", "En 2027, jusqu'à 3000 heures de formation gratuite", (2027, 1, 1)),
    ("de", "im Jahr 2027 bis 3000 Stunden Arbeit", (2027, 1, 1)),
    ("es", "en el 2027 hasta 3000 horas de uso", (2027, 1, 1)),
    ("it", "nel 2027 a 3000 ore di volo", (2027, 1, 1)),
    ("es", "en el verano de 2027 hasta 3000 horas de sol", (2027, 6, 1)),
    ("pt", "verão de 2027 até 3000 horas de sol", (2027, 6, 1)),
    ("fr", "été 2027 à 3000 heures", (2027, 6, 1)),
])
def test_a_number_that_is_no_lower_bound_stays(lang, text, start):
    found = extract_event(text, lang, anchor=ANCHOR)
    assert found.span.start.datetime().date() == date(*start)


@pytest.mark.parametrize("lang,text", [
    ("en", "between 2000 and 3000 hours"), ("pt", "entre 2000 e 3000 horas"),
    ("es", "entre 2000 y 3000 horas"), ("pt", "2000 a 3000 horas"),
])
def test_a_range_of_thousands_is_a_length_with_no_word_left(lang, text):
    found = extract_duration(text, lang, anchor=ANCHOR)
    assert found.duration == timedelta(hours=3000)
    assert found.remainder == ""
