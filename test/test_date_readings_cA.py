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


def _read(text, lang):
    found = extract_timespan(text, lang, A)
    if found is None:
        return None
    return (found.span.start_datetime, found.span.end_datetime,
            found.remainder)


# 22 November 2026 is a Sunday.  A day after both clocks dates both; a clock
# holds its last minute.
@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("es", "de 14:00 a 16:00 el día 14", (14, 14, 0), (14, 16, 1), ""),
    ("es", "de las 3 a las 5 el día 14", (14, 3, 0), (14, 5, 1), ""),
    ("es", "de las 3 a las 5 y media el día 14",
     (14, 3, 0), (14, 5, 31), ""),
    ("es", "de 14h a 16h el día 14", (14, 14, 0), (14, 16, 1), ""),
    ("es", "de 9 am a 5 pm el día 14", (14, 9, 0), (14, 17, 1), ""),
    ("es", "de las 3 de la tarde a las 5 de la tarde el día 14",
     (14, 15, 0), (14, 17, 1), ""),
    ("es", "desde las 10:00 hasta las 11:30 el día 14",
     (14, 10, 0), (14, 11, 31), ""),
    ("es", "está cerrado entre las 14:00 y las 16:00 el día 14",
     (14, 14, 0), (14, 16, 1), "está cerrado"),
    ("es", "de 10 de la mañana a mediodía el día 14",
     (14, 10, 0), (14, 12, 1), ""),
    ("es", "de las 9 de la mañana a las 5 de la tarde el día 14",
     (14, 9, 0), (14, 17, 1), ""),
    ("gl", "de 9 da mañá a 5 da tarde o día 14",
     (14, 9, 0), (14, 17, 1), ""),
    ("es", "de 22:00 a 2:00 el día 14", (14, 22, 0), (15, 2, 1), ""),
    ("es", "el día 14 entre las 14:00 y las 16:00",
     (14, 14, 0), (14, 16, 1), ""),
    ("es", "de 14:00 a 16:00 en Navidad", (25, 14, 0), (25, 16, 1), ""),
    ("gl", "entre as 10:00 e as 11:30 o día 14",
     (14, 10, 0), (14, 11, 31), ""),
    ("gl", "de 14h a 16h o día 14", (14, 14, 0), (14, 16, 1), ""),
    ("gl", "desde as 10:00 ata as 11:30 o día 14",
     (14, 10, 0), (14, 11, 31), ""),
    ("pt", "de 14:00 a 16:00 no dia 14", (14, 14, 0), (14, 16, 1), ""),
    ("en", "from 14:00 to 16:00 on the 14th",
     (14, 14, 0), (14, 16, 1), ""),
    ("en", "between 14:00 and 16:00 on the 14th",
     (14, 14, 0), (14, 16, 1), ""),
    ("en", "from 9 in the morning to noon on the 14th",
     (14, 9, 0), (14, 12, 1), ""),
    ("en", "from morning to evening on the 14th",
     (14, 6, 0), (14, 21, 0), ""),
    ("en", "from noon to midnight on the 14th",
     (14, 12, 0), (15, 0, 1), ""),
    ("es", "desde sobre las 9:00 hasta las 11:00 el día 14",
     (14, 9, 0), (14, 11, 1), "sobre"),
    # one night: the day is that of the start
    ("en", "from 10pm to 2am on the 14th",
     (14, 22, 0), (15, 2, 1), ""),
    ("es", "de 20:00 a 12 de la noche el día 14",
     (14, 20, 0), (15, 0, 1), ""),
    ("es", "de las 10 de la noche a las 2 de la madrugada el día 14",
     (14, 22, 0), (15, 2, 1), ""),
    ("gl", "de 20:00 a 12 da noite o día 14",
     (14, 20, 0), (15, 0, 1), ""),
    ("de", "von 20 Uhr bis 12 Uhr nachts an Weihnachten",
     (25, 20, 0), (26, 0, 1), ""),
    ("nl", "van 9 uur 's ochtends tot 17 uur met Kerstmis",
     (25, 9, 0), (25, 17, 1), ""),
    ("da", "fra 9 om morgenen til 14:00 juleaften",
     (24, 9, 0), (24, 14, 1), ""),
    ("sv", "från 9 på morgonen till 16:00 på julafton",
     (24, 9, 0), (24, 16, 1), ""),
    ("fr", "de 9 heures du matin à 16 heures à noël",
     (25, 9, 0), (25, 16, 1), ""),
])
def test_a_day_after_a_clock_range_dates_both_ends(lang, text, start, end,
                                                   rest):
    assert _read(text, lang) == (datetime(2026, 12, *start),
                                 datetime(2026, 12, *end), rest)


@pytest.mark.parametrize("lang,text,start,end,rest", [
    # a weekday after the range: Tuesday
    ("es", "de las 3 a las 5 el martes",
     datetime(2026, 11, 24, 3), datetime(2026, 11, 24, 5, 1), ""),
    # a day before the right clock dates the right end only
    ("pt", "desde as 14:00 até ao dia 14 às 16:00",
     datetime(2026, 11, 22, 14), datetime(2026, 12, 14, 16, 1), ""),
    # but the midnight that ends the day gives it to the start
    ("en", "from 20:00 until christmas at 12 at night",
     datetime(2026, 12, 25, 20), datetime(2026, 12, 26, 0, 1), ""),
    ("en", "from 14:00 until christmas at 16:00",
     datetime(2026, 11, 22, 14), datetime(2026, 12, 25, 16, 1), ""),
    # so does a day that moves with the anchor
    ("en", "from 10pm to 6am tomorrow",
     datetime(2026, 11, 22, 22), datetime(2026, 11, 23, 6, 1), ""),
    # a left end with a day of its own keeps it
    ("en", "from tomorrow at 2pm to 4pm on the 14th",
     datetime(2026, 11, 23, 14), datetime(2026, 12, 14, 16, 1), ""),
    ("en", "from tomorrow at 9 in the morning to 5pm on the 14th",
     datetime(2026, 11, 23, 9), datetime(2026, 12, 14, 17, 1), ""),
    ("en", "from now to 16:00 on the 14th",
     datetime(2026, 11, 22, 9), datetime(2026, 12, 14, 16, 1), ""),
    # today, said by its part of the day
    ("en", "from tonight at 8 until 10am on christmas",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 25, 10, 1), ""),
    ("en", "from tonight at 8 to 4pm on the 14th",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 14, 16, 1), ""),
    ("en", "the office is closed from 6pm tonight until 9am on the 2nd",
     datetime(2026, 11, 22, 18), datetime(2026, 12, 2, 9, 1),
     "the office is closed"),
    ("en", "from midnight tonight until 6am on the 14th",
     datetime(2026, 11, 23), datetime(2026, 12, 14, 6, 1), ""),
    ("en", "from 8pm tonight to 4pm on december 14",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 14, 16, 1), ""),
    ("en", "from in 3 hours to 5pm on the 14th",
     datetime(2026, 11, 22, 12), datetime(2026, 12, 14, 17, 1), ""),
    ("nl", "van vanavond 20:00 tot 9:00 met Kerstmis",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 25, 9, 1), ""),
    ("nl", "van vanavond 20:00 tot 12 uur 's nachts met Kerstmis",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 26, 0, 1), ""),
    ("nl", "van vanmiddag tot 9:00 met Kerstmis",
     datetime(2026, 11, 22, 12), datetime(2026, 12, 25, 9, 1), ""),
    ("nl", "van 2 uur vannacht tot 9:00 met Kerstmis",
     datetime(2026, 11, 23, 2), datetime(2026, 12, 25, 9, 1), ""),
    ("it", "da stasera alle 9:00 a Natale",
     datetime(2026, 11, 22, 18), datetime(2026, 12, 25, 9, 1), ""),
    ("it", "da stamattina alle 18:00 a Natale",
     datetime(2026, 11, 22, 6), datetime(2026, 12, 25, 18, 1), ""),
    ("pt", "desde logo à noite até às 9:00 no Natal",
     datetime(2026, 11, 22, 19), datetime(2026, 12, 25, 9, 1), "logo"),
    ("da", "fra i aften 20:00 til 9:00 juleaften",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 24, 9, 1), "i"),
    ("no", "fra i kveld 20:00 til 9:00 på julaften",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 24, 9, 1), "i"),
    ("sv", "från ikväll 20:00 till 9:00 på julafton",
     datetime(2026, 11, 22, 20), datetime(2026, 12, 24, 9, 1), ""),
    # a day behind "and" is the second of a list
    ("es", "el lunes a las 5 y el día 14",
     datetime(2026, 11, 23, 5), datetime(2026, 11, 23, 5, 1),
     "y el día 14"),
    ("gl", "o luns ás 5 e o día 14",
     datetime(2026, 11, 23, 5), datetime(2026, 11, 23, 5, 1),
     "e o día 14"),
])
def test_a_day_that_dates_one_end(lang, text, start, end, rest):
    assert _read(text, lang) == (start, end, rest)


@pytest.mark.parametrize("lang,text,start,end,rest", [
    ("gl", "desde o día 3 ata o día 7", (12, 3), (12, 8), ""),
    ("gl", "desde o día 3 até o día 7", (12, 3), (12, 8), ""),
    ("gl", "desde o día 3 deica o día 7", (12, 3), (12, 8), ""),
    ("gl", "desde o día 3 a o día 7", (12, 3), (12, 8), ""),
    ("es", "desde el día 3 hasta el día 7", (12, 3), (12, 8), ""),
    ("es", "entre el día 3 y el día 7", (12, 3), (12, 8), ""),
    ("gl", "entre o día 3 e o día 7", (12, 3), (12, 8), ""),
    ("gl", "desde o día 25 ata o día 5", (11, 25), (12, 6), ""),
    ("gl", "desde o luns ata o día 14", (11, 23), (12, 15), ""),
    ("gl", "desde mañá ata o día 14", (11, 23), (12, 15), ""),
    ("gl", "desde o luns ata o venres", (11, 23), (11, 28), ""),
    ("gl", "estou de vacacións desde o día 3 ata o día 7",
     (12, 3), (12, 8), "estou de vacacións"),
])
def test_a_range_of_labelled_days(lang, text, start, end, rest):
    assert _read(text, lang) == (datetime(2026, *start),
                                 datetime(2026, *end), rest)


@pytest.mark.parametrize("text,end", [
    ("ata o día 14", datetime(2026, 12, 15)),
    ("ata a próxima semana", datetime(2026, 11, 30)),
    ("ata o venres", datetime(2026, 11, 28)),
])
def test_an_open_range_with_ata(text, end):
    assert _read(text, "gl") == (A, end, "")


def test_a_price_and_a_day_are_no_date():
    assert _read("la hora cuesta 5 y el día 30", "es") is None


@pytest.mark.parametrize("lang,text,want", [
    ("es", "precio: el día 30, la semana 150", None),
    ("gl", "custa o día 30", None),
    ("es", "desde ahora hasta el día 14",
     (A, datetime(2026, 12, 15), "")),
])
@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/1952")
def test_a_labelled_day_in_a_price_or_after_now(lang, text, want):
    assert _read(text, lang) == want


@pytest.mark.parametrize("lang,text,want", [
    ("en", "from 14:00 until the 14th at 16:00",
     (datetime(2026, 11, 22, 14), datetime(2026, 12, 14, 16, 1), "")),
    ("en", "from the 3rd at 14:00 to 16:00 on the 14th",
     (datetime(2026, 12, 3, 14), datetime(2026, 12, 14, 16, 1), "")),
    *[(lang, text,
       (datetime(2026, 12, 14, 14), datetime(2026, 12, 14, 16, 1), ""))
      for lang, text in [
          ("es", "de 14:00 a 16:00 del día 14"),
          ("ca", "de 14:00 a 16:00 el dia 14"),
          ("it", "dalle 14:00 alle 16:00 il giorno 14"),
          ("fr", "de 14:00 à 16:00 le 14"),
          ("de", "von 14:00 bis 16:00 am 14."),
          ("nl", "van 14:00 tot 16:00 op de 14e")]],
    *(pytest.param(*row, marks=pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/1962")) for row in [
    # a score is no clock
    ("gl", "gañaron 3 a 1 o día 14",
     (datetime(2026, 12, 14), datetime(2026, 12, 15), "gañaron 3 a 1")),
    ("gl", "de 9 a 5 o día 14",
     (datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 17, 1), "")),
    ("es", "de 9 a 5 el día 14",
     (datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 17, 1), "")),
    ("es", "la renta vence el día 8 y la luz el día 10",
     (datetime(2026, 12, 8), datetime(2026, 12, 9),
      "la renta vence y la luz el día 10")),
    ("en", "from 9 to 5 on the 14th",
     (datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 17, 1), "")),
    ("en", "from 9am to 5 on the 14th",
     (datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 17, 1), "")),
    ("en", "from dinner at 8 to 10pm on the 14th",
     (datetime(2026, 12, 14, 20), datetime(2026, 12, 14, 22, 1), "dinner")),
    # a night that starts on the named day
    ("en", "from 10 at night to 2 on the 14th",
     (datetime(2026, 12, 14, 22), datetime(2026, 12, 15, 2, 1), "")),
])])
def test_a_day_and_two_hours(lang, text, want):
    assert _read(text, lang) == want


def test_a_range_from_an_hour_to_a_labelled_day():
    assert _read("desde as 14:00 ata o día 14 ás 16:00", "gl") == (
        datetime(2026, 11, 22, 14), datetime(2026, 12, 14, 16, 1), "")


def test_the_day_of_the_start_and_the_day_of_the_end():
    assert _read("desde mañana a las 14:00 hasta las 16:00 el día 14", "es") == (
        datetime(2026, 11, 23, 14), datetime(2026, 12, 14, 16, 1), "")


@pytest.mark.parametrize("lang,text,want", [
    ("de", "von 9 uhr abends bis 23 uhr an weihnachten",
     (datetime(2026, 12, 25, 21), datetime(2026, 12, 25, 23, 1), "")),
    ("en", "from about 9am to 5pm on the 14th",
     (datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 17, 1), "about")),
    ("en", "from 10 to 2 at night on the 14th",
     (datetime(2026, 12, 14, 22), datetime(2026, 12, 15, 2, 1), "")),
    ("en", "from 8pm to 12 at night on friday",
     (datetime(2026, 11, 27, 20), datetime(2026, 11, 28, 0, 1), "")),
    ("de", "von 22 Uhr bis 2 Uhr nachts an Weihnachten",
     (datetime(2026, 12, 25, 22), datetime(2026, 12, 26, 2, 1), "")),
])
def test_a_day_after_a_band_word_or_a_title_dates_the_start(lang, text, want):
    assert _read(text, lang) == want
