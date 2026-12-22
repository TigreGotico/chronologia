"""Date readings in es, ca, gl, an, ast and it where the value was wrong.

Each expected value is calendar arithmetic on the words.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

A = datetime(2026, 11, 22, 9)


def _start(text, lang, anchor=A):
    found = extract_timespan(text, lang, anchor)
    return None if found is None else found.span.start_datetime


# #1306: an article is no ordinal, so no day of the month is named
@pytest.mark.parametrize("lang,text", [
    ("es", "un día de marzo"), ("pt", "um dia de março"),
    ("de", "ein Tag im März"), ("nl", "een dag van maart"),
    ("ca", "un dia de març"),
])
def test_a_day_of_a_month_is_not_the_first(lang, text):
    found = extract_timespan(text, lang, A)
    assert found is None or (found.span.end_datetime
                             - found.span.start_datetime).days > 1


@pytest.mark.parametrize("lang,text,anchor,want", [
    # #1790: a cardinal, a month abbreviation and a year
    ("es", "3 mar 2019", A, datetime(2019, 3, 3)),
    ("es", "15 mar. 2019", A, datetime(2019, 3, 15)),
    ("gl", "3 mar 2019", A, datetime(2019, 3, 3)),
    # #1302: a labelled day with no month is the next one
    ("es", "el día 14", A, datetime(2026, 12, 14)),
    ("gl", "no día 14", A, datetime(2026, 12, 14)),
    # #1681: the idiom leaves the day alone
    ("ca", "Ha aprovat avui l'examen de conduir a la primera.",
     datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27)),
    ("es", "Aprobó hoy el examen a la primera.",
     datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27)),
    ("pt", "Passou hoje no exame à primeira.",
     datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27)),
])
def test_date_reading(lang, text, anchor, want):
    assert _start(text, lang, anchor) == want


# #1229: a labelled day opens the range, it is no hour
@pytest.mark.parametrize("lang,text,day", [
    ("es", "desde el día 3 hasta las 5 de la tarde", 3),
    ("es", "entre el día 3 y las 5 de la tarde", 3),
    ("es", "desde el día 10 hasta las 8 de la noche", 10),
    ("gl", "desde o día 10 ata as 8 da noite", 10),
    pytest.param(
        "it", "tra il giorno 10 e le 8 di sera", 10,
        marks=pytest.mark.xfail(strict=True, reason="#1229")),
    pytest.param(
        "ca", "entre el dia 10 i les 8 del vespre", 10,
        marks=pytest.mark.xfail(strict=True, reason="#1229")),
])
def test_labelled_day_starts_the_range(lang, text, day):
    found = extract_timespan(text, lang, datetime(2026, 1, 30, 10))
    assert found.span.start_datetime == datetime(2026, 2, day)


# the same words in another sense keep the reading they had
@pytest.mark.parametrize("lang,text", [
    ("es", "todo el día 3 personas"), ("es", "llevo el día 3 cafés"),
    ("es", "el día 24 horas"), ("es", "el día 2 de la huelga"),
    ("gl", "o día 3 do tratamento"),
])
def test_counted_days_are_no_date(lang, text):
    assert extract_timespan(text, lang, A) is None


@pytest.mark.parametrize("lang,text,start", [
    ("es", "una semana de marzo", datetime(2027, 3, 1)),
    ("es", "un martes de marzo", datetime(2027, 3, 2)),
    ("es", "el día 14 de marzo", datetime(2027, 3, 14)),
    ("gl", "no día 14 de marzo", datetime(2027, 3, 14)),
])
def test_article_before_a_longer_unit_is_unchanged(lang, text, start):
    assert _start(text, lang) == start
