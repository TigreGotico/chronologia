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


# a clock at the hour that an ordinal names is a clock in these languages
@pytest.mark.parametrize("lang,text,want", [
    ("de", "Morgen öffnet das Museum um 10.", datetime(2026, 11, 23, 10)),
    ("de", "Am Montag habe ich ein Treffen um 9.", datetime(2026, 11, 23, 9)),
    ("da", "I dag mødes vi klokken 15.", datetime(2026, 11, 22, 15)),
    ("cs", "Zítra se muzeum otevírá v 10.", datetime(2026, 11, 23, 10)),
    ("pl", "Jutro mam spotkanie o piątej", datetime(2026, 11, 23, 5)),
    ("sk", "Zajtra mám stretnutie o piatej", datetime(2026, 11, 23, 5)),
    ("fa", "فردا جلسه ساعت پنجم", datetime(2026, 11, 23, 5)),
])
def test_an_ordinal_hour_keeps_its_day(lang, text, want):
    assert _start(text, lang) == want


@pytest.mark.parametrize("lang,text", [
    ("es", "hoy a la primera"), ("ca", "avui a la primera"),
    ("pt", "hoje à primeira"), ("gl", "hoxe á primeira"),
    ("it", "oggi alla prima"),
])
def test_first_try_beside_a_day_is_no_clock(lang, text):
    assert _start(text, lang) == datetime(2026, 11, 22)


@pytest.mark.parametrize("lang,text,want", [
    ("pt", "No dia 14 vou ao médico", datetime(2026, 12, 14)),
    ("pt", "reunião no dia 14 em Lisboa", datetime(2026, 12, 14)),
    ("pt", "o dia 14 é feriado", datetime(2026, 12, 14)),
    ("pt", "no dia 14 de manhã", datetime(2026, 12, 14, 6)),
    ("pt", "no dia 14 pelas 15h", datetime(2026, 12, 14, 15)),
    ("pt", "a renda vence no dia 8 e a luz no dia 10",
     datetime(2026, 12, 8)),
    ("ru", "двадцатого числа", datetime(2026, 12, 20)),
    ("uk", "двадцятого числа", datetime(2026, 12, 20)),
    ("es", "el día 14 a las 5", datetime(2026, 12, 14, 5)),
    ("es", "el día 14 a mediodía", datetime(2026, 12, 14, 12)),
    ("es", "desde el día 3 hasta el día 7", datetime(2026, 12, 3)),
    ("gl", "no día 14 ás 5", datetime(2026, 12, 14, 5)),
])
def test_other_labelled_days_read(lang, text, want):
    assert _start(text, lang) == want


@pytest.mark.parametrize("lang,text", [
    ("es", "ganaron el día 3 a 1"), ("es", "todo el día 5 a 6 personas"),
    ("es", "durante el día 3 a 4 veces"),
    ("es", "pasamos todo el día 2 a oscuras"), ("es", "caminé todo el día 10"),
    ("es", "ventas en el día: 5"), ("es", "cobran el día 15 €"),
    ("es", "el día 5 %"), ("es", "el día 5 -10 grados"),
    ("es", "En el día 3, el paciente mejoró"),
    ("es", "desde el día 3 hasta el 7"), ("gl", "desde o día 3 ata o 7"),
])
def test_a_counted_day_or_a_score_is_no_date(lang, text):
    assert extract_timespan(text, lang, A) is None


def test_a_day_after_a_clock_range_leaves_the_range():
    found = extract_timespan("de las 3 a las 5 el día 14", "es", A)
    assert found.span.end_datetime == datetime(2026, 11, 23, 5, 1)
