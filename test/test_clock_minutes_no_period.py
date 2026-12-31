"""A spoken clock time with minutes and no day period in es, ca, gl and an.

The texts of the grid come from ``spoken_time``, and each expected value is
the hour and the minute that the writer got.  Every other expected value is
clock arithmetic on the words.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_duration, extract_recurrence,
                         extract_timespan)
from chronologia.spoken import spoken_time

ANCHOR = datetime(2026, 6, 1)
AFTERNOON = datetime(2017, 6, 27, 13, 4)
MINUTES = (0, 1, 5, 15, 16, 20, 30, 45, 50)
# The article of the hour 1, the article of the other hours, the hour 1.
ARTICLES = {"ca": ("la", "les", "una"), "gl": ("a", "as", "unha")}
FORMS = [
    ("es", "digits", "24h", False), ("es", "digits", "12h", False),
    ("gl", "digits", "24h", False), ("gl", "digits", "12h", False),
    ("gl", "phrase", "12h", False),
    ("ca", "digits", "24h", False), ("ca", "digits", "12h", False),
    ("ca", "units", "24h", False), ("ca", "units", "12h", False),
    ("ca", "units", "12h", True), ("ca", "phrase", "12h", False),
]


def said(lang, hour, minute, style, clock, period):
    """The writer's text as a statement of the hour says it: with the
    article, unless the phrase holds its own ("un quart de nou")."""
    form = dict(style=style, clock=clock, period=period)
    if lang == "es":
        return spoken_time(lang, hour, minute, standalone=True, **form)
    text = spoken_time(lang, hour, minute, **form)
    if any(word.startswith("quart") for word in text.split()):
        return text
    one, many, first = ARTICLES[lang]
    return f"{one if text.split()[0] == first else many} {text}"


def read(text, lang, anchor=ANCHOR):
    found = extract_timespan(text, lang, anchor)
    return None if found is None else (found.span.start_datetime,
                                       found.remainder)


@pytest.mark.parametrize("lang,style,clock,period", FORMS)
def test_writer_text_reads_back(lang, style, clock, period):
    wrong = []
    for hour in range(24):
        for minute in MINUTES:
            # Ruling 17: a twelve with minutes and no day period is the next
            # of noon and midnight, so its 24-hour text has two readings.
            # The Catalan text has the clock word, so it has one reading.
            if clock == "24h" and hour == 12 and minute and lang != "ca":
                continue
            text = said(lang, hour, minute, style, clock, period)
            got = read(text, lang)
            # With no day period the 12-hour text names two times.
            half = 24 if clock == "24h" or period else 12
            if got is None or got[0].minute != minute \
                    or got[0].hour % half != hour % half:
                wrong.append((text, got and got[0].strftime("%H:%M")))
    assert not wrong, f"{len(wrong)} texts, first {wrong[:5]}"


@pytest.mark.parametrize("lang,text,want", [
    ("an", "las vintitrés trenta", (23, 30)),
    ("an", "las catorce zero cinco", (14, 5)),
    ("an", "son as catorce trenta", (14, 30)),
    ("an", "son as dos trenta", (2, 30)),
    ("an", "maitín as cinco trenta", (5, 30)),
    ("an", "la una quince", (1, 15)),
    ("an", "a las cinco cuaranta y cinco", (5, 45)),
    ("ca", "les vint-i-tres hores i quaranta-cinc", (23, 45)),
    ("ca", "són les vint hores i cinc minuts", (20, 5)),
    ("ca", "a les vint hores i cinc minuts", (20, 5)),
    ("ca", "les dotze hores", (12, 0)),
    ("ca", "les vuit i cinc", (8, 5)),
    ("ca", "són les vuit i cinc minuts", (8, 5)),
    # IEC, Criteris lingüístics 5.1.2, taula 2: 20.20, 20.40 and 20.55
    ("ca", "és un quart de nou del vespre i cinc minuts", (20, 20)),
    ("ca", "són dos quarts de nou del vespre i deu minuts", (20, 40)),
    ("ca", "tres quarts de nou i deu minuts", (8, 55)),
    ("gl", "as vinte e tres trinta", (23, 30)),
    ("gl", "son as vinte e tres trinta", (23, 30)),
    ("gl", "ás oito corenta e cinco", (8, 45)),
    ("gl", "a sesión abriuse ás dezaoito horas", (18, 0)),
    ("es", "las veintitrés treinta", (23, 30)),
    ("es", "son las veintitrés treinta", (23, 30)),
    ("es", "son las doce horas", (12, 0)),
    ("es", "es la una treinta", (1, 30)),
    ("es", "nos vemos a las nueve treinta en el bar", (9, 30)),
    ("es", "a las ocho treinta del lunes", (8, 30)),
    ("es", "las veinte horas del lunes", (20, 0)),
    ("es", "a las tres treinta y pico", (3, 30)),
    ("es", "a las tres treinta exactas", (3, 30)),
    ("es", "a las tres treinta aproximadamente", (3, 30)),
    ("es", "pon una alarma para las siete treinta", (7, 30)),
    ("es", "el lunes a las veinte treinta", (20, 30)),
    ("es", "a las ocho cuarenta y cinco", (8, 45)),
    # DPD, "hora", 5.4: "a las 11:30 horas (leído las once treinta horas)"
    ("es", "a las once treinta horas", (11, 30)),
    ("es", "a las 8 horas de la tarde", (20, 0)),
])
def test_clock_reading(lang, text, want):
    got = read(text, lang)
    assert got is not None, text
    assert (got[0].day, got[0].hour, got[0].minute) == (1, *want)


@pytest.mark.parametrize("lang,text,want", [
    ("es", "a las ocho horas", datetime(2017, 6, 28, 8)),
    ("es", "a las veinte horas", datetime(2017, 6, 27, 20)),
    ("es", "a las doce horas", datetime(2017, 6, 28, 12)),
    ("gl", "ás nove horas", datetime(2017, 6, 28, 9)),
    ("gl", "ás dezaoito horas", datetime(2017, 6, 27, 18)),
    ("ca", "a les set hores", datetime(2017, 6, 28, 7)),
    ("ca", "a les 21 hores", datetime(2017, 6, 27, 21)),
    ("es", "a las once treinta horas", datetime(2017, 6, 28, 11, 30)),
    ("ca", "les vuit hores i cinc minuts", datetime(2017, 6, 28, 8, 5)),
    # a fraction and a "to" offset keep the twelve-hour count
    ("ca", "les vuit hores i mitja", datetime(2017, 6, 27, 20, 30)),
    ("ca", "les vuit menys cinc", datetime(2017, 6, 27, 19, 55)),
    # with no hour word the hour takes the next of its two readings
    ("es", "a las ocho", datetime(2017, 6, 27, 20)),
    ("gl", "ás nove", datetime(2017, 6, 27, 21)),
    ("ca", "a les set", datetime(2017, 6, 27, 19)),
])
def test_hour_word_is_the_24_hour_clock(lang, text, want):
    assert read(text, lang, AFTERNOON) == (want, "")


@pytest.mark.parametrize("lang,text,want,left", [
    ("es", "las tres y diez", (1, 3, 10), ""),
    ("es", "a las 20 y 30", (1, 20, 30), ""),
    ("es", "las doce menos cuarto", (1, 11, 45), ""),
    ("es", "de 3 a 5", (1, 3, 0), ""),
    ("es", "a las ocho treinta de la mañana", (1, 8, 30), ""),
    ("gl", "as tres e dez", (1, 3, 10), ""),
    ("ca", "les vuit i mitja", (1, 8, 30), ""),
    ("ca", "les vuit i cinc del vespre", (1, 20, 5), ""),
    # the number counts the noun after it
    ("es", "a las tres treinta personas", (1, 3, 0), "treinta personas"),
    ("es", "a las 3 20 personas", (1, 3, 0), "20 personas"),
    # the number counts the unit after it
    ("es", "a las tres veinte años después", (1, 3, 0), "veinte años después"),
    ("gl", "ás tres trinta persoas", (1, 3, 0), "trinta persoas"),
    ("ca", "les vuit i cinc persones", (1, 8, 0), "i cinc persones"),
    ("ca", "a les vuit i deu nens", (1, 8, 0), "i deu nens"),
    # the number is the day of the date
    ("es", "a las 5 15 de mayo", (15, 5, 0), ""),
    ("es", "a las tres veinte estudiantes salieron", (1, 3, 0),
     "veinte estudiantes salieron"),
    ("es", "a las 8 30 dólares", (1, 8, 0), "30 dólares"),
    ("es", "a las cinco 30%", (1, 5, 0), "30"),
    ("es", "a las tres treinta o cuarenta personas", (1, 3, 0),
     "treinta o cuarenta personas"),
    ("es", "a las 8 15 al 20 de mayo", (1, 8, 0), "15 al 20 de mayo"),
    ("es", "a las 5 20 por ciento de descuento", (1, 5, 0),
     "20 por ciento de descuento"),
    ("es", "a las 9 treinta y pico invitados", (1, 9, 0),
     "treinta y pico invitados"),
    ("es", "a las 8 20 o más personas llegaron", (1, 8, 0),
     "20 o más personas llegaron"),
    ("ca", "a les vuit i vint per cent", (1, 8, 0), "i vint per cent"),
    ("gl", "ás oito vinte por cento", (1, 8, 0), "vinte por cento"),
    # "hores" after the minutes has the number, not the clock
    ("ca", "a les vuit i cinc hores després", (1, 8, 0),
     "i cinc hores després"),
    ("ca", "a les vuit i vint estudiants", (1, 8, 0), "i vint estudiants"),
    ("ca", "les quatre i cinc estrelles", (1, 4, 0), "i cinc estrelles"),
    ("ca", "a les 5 i 15 de maig", (1, 5, 0), "i 15 de maig"),
    ("gl", "ás tres vinte estudantes", (1, 3, 0), "vinte estudantes"),
    ("es", "a las ocho treinta minutos", (1, 8, 0), "treinta minutos"),
    # no clock lead before the article: the hours stay in the remainder
    ("es", "trabajé las ocho horas", (1, 8, 0), "trabajé horas"),
    # a minute under ten has its zero
    ("es", "las tres cinco", (1, 3, 0), "cinco"),
    ("es", "a las tres cinco", (1, 3, 0), "cinco"),
    ("es", "las tres cero cinco", (1, 3, 5), ""),
    # two hours, not an hour and its minutes
    ("ca", "entre les dues i tres", (1, 2, 0), "entre i tres"),
    # other locales keep the bare hour
    ("it", "alle tre cinque", (1, 3, 0), "cinque"),
    # punctuation ends the clock
    ("es", "a las tres, veinte personas", (1, 3, 0), "veinte personas"),
])
def test_near_sentence_keeps_its_reading(lang, text, want, left):
    got = read(text, lang)
    assert got is not None, text
    assert (got[0].day, got[0].hour, got[0].minute) == want
    assert got[1] == left


@pytest.mark.parametrize("lang,text,want", [
    ("es", "el 5 de mayo de 2027 a las 10 30", datetime(2027, 5, 5, 10, 30)),
    ("es", "el lunes 7 de junio de 2027 a las 18 45",
     datetime(2027, 6, 7, 18, 45)),
    ("ca", "el 5 de maig de 2027 a les 10 i 30",
     datetime(2027, 5, 5, 10, 30)),
    ("gl", "o 5 de maio de 2027 ás 10 30", datetime(2027, 5, 5, 10, 30)),
])
def test_year_before_the_clock(lang, text, want):
    assert read(text, lang) == (want, "")


@pytest.mark.parametrize("text,start,end", [
    ("de 9 a las 10 30", (1, 9, 0), (1, 10, 31)),
    ("de las 8 horas del lunes a las 17 horas del martes",
     (1, 8, 0), (2, 17, 1)),
])
def test_range_of_clocks(text, start, end):
    span = extract_timespan(text, "es", ANCHOR).span
    assert [(t.day, t.hour, t.minute)
            for t in (span.start_datetime, span.end_datetime)] == [start, end]


@pytest.mark.parametrize("lang,text", [
    ("es", "23 30 personas"),
    ("es", "a las 20 personas"),
    ("es", "tres treinta"),
    ("gl", "23 30 persoas"),
    # a length of time
    ("ca", "vuit hores i cinc minuts"),
    ("ca", "durant les dues hores"),
    ("es", "durante las dos horas"),
    ("gl", "durante as dúas horas"),
    ("es", "las ocho horas treinta minutos"),
    # no word before the article opens a clock: the minutes are not dropped
    ("es", "vinieron las tres treinta"),
    ("gl", "vin as tres trinta"),
    ("es", "las 24 horas"),
    ("es", "trabajé las ocho horas del lunes"),
    # the article alone, not as the whole text
    ("es", "las tres horas y veinte minutos"),
    # another word that the number counts, or a day of the month
    ("es", "las veintitrés treinta y dos páginas"),
    ("es", "a las 5 15 de este mes"),
    # a range
    ("es", "de tres a cinco treinta"),
    ("es", "de 9 a 10 30"),
    ("gl", "as vinte e catro horas"),
    # a quarter and a number of minutes that reaches the next quarter
    ("ca", "un quart de nou i vint minuts"),
])
def test_no_reading(lang, text):
    assert read(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("es", "las dos horas", timedelta(hours=2)),
    ("es", "las 9 horas", timedelta(hours=9)),
    ("es", "las dos horas de clase", timedelta(hours=2)),
    ("es", "las dos horas y media de clase", timedelta(hours=2, minutes=30)),
    ("es", "las tres horas y veinte minutos", timedelta(hours=3, minutes=20)),
    ("es", "las ocho horas de sueño", timedelta(hours=8)),
    ("es", "la jornada de las 8 horas", timedelta(hours=8)),
    ("es", "ponme un temporizador de las dos horas", timedelta(hours=2)),
    ("es", "a las dos horas de empezar", timedelta(hours=2)),
    ("gl", "as dúas horas de clase", timedelta(hours=2)),
    ("gl", "as oito horas de sono", timedelta(hours=8)),
])
def test_article_alone_keeps_the_length(lang, text, want):
    assert extract_duration(text, lang).duration == want


@pytest.mark.parametrize("lang,text", [
    ("es", "a las ocho horas"), ("es", "son las doce horas"),
    ("gl", "ás dezaoito horas"),
    ("es", "de las 8 horas a las 17 horas"),
    ("gl", "das nove horas ás catorce horas"),
    ("es", "de las 8 horas del lunes a las 17 horas del martes"),
    ("gl", "das 8 horas do luns ás 17 horas do martes"),
])
def test_clock_is_no_length(lang, text):
    assert extract_duration(text, lang) is None


@pytest.mark.xfail(strict=True, reason="#1993: ast reads no clock after the "
                                       "article alone")
def test_ast_article_opens_a_clock():
    got = read("les ventitrés trenta", "ast")
    assert got is not None and (got[0].hour, got[0].minute) == (23, 30)


@pytest.mark.parametrize("lang,text,june,july", [
    # DPD, "hora", 2.2: "24:00 h (como final del día presente)".  The Mondays
    # are 2026-06-01 and 2017-07-03.
    ("es", "a las 24 horas del lunes", (6, 2), (7, 4)),
    ("es", "a las veinticuatro horas del lunes", (6, 2), (7, 4)),
    ("es", "el lunes a las 24:00", (6, 2), (7, 4)),
    ("ca", "a les 24 hores de dilluns", (6, 2), (7, 4)),
    ("ca", "dilluns a les 24:00", (6, 2), (7, 4)),
    ("gl", "ás 24 horas do luns", (6, 2), (7, 4)),
    ("gl", "luns ás 24:00", (6, 2), (7, 4)),
    ("en", "monday at 24:00", (6, 2), (7, 4)),
    ("de", "am Montag um 24 Uhr", (6, 2), (7, 4)),
    ("es", "hoy a las 24 horas", (6, 2), (6, 28)),
    ("es", "a las 24 horas", (6, 2), (6, 28)),
    ("es", "mañana a las 24:00", (6, 3), (6, 29)),
    ("es", "a las 24 horas del 31 de diciembre", (1, 1), (1, 1)),
    # the hour 0 starts the day
    ("es", "a las 0 horas del lunes", (6, 1), (7, 3)),
    ("en", "monday at 00:00", (6, 1), (7, 3)),
])
def test_hour_24_ends_the_day(lang, text, june, july):
    for anchor, want in ((ANCHOR, june), (AFTERNOON, july)):
        start, left = read(text, lang, anchor)
        assert (start.month, start.day, start.hour, start.minute, left) == (
            *want, 0, 0, "")


@pytest.mark.xfail(strict=True, reason="#2057: a rule keeps the named day "
                                       "with the hour 24")
def test_hour_24_of_a_rule_ends_the_day_2057():
    rule = extract_recurrence("todos los lunes a las 24 horas", "es",
                              ANCHOR).recurrence
    # Tuesday at 00:00
    assert (rule.byday, rule.byhour) == (((None, 1),), (0,))


@pytest.mark.parametrize("lang,text,start,end", [
    # said on Tuesday 2017-06-27 at 13:04; 24:00 is the end of the named day
    ("en", "saturday from 24:00 to 2:00", (2017, 7, 2, 0), (2017, 7, 2, 2, 1)),
    ("en", "june 5 from 24:00 to 6:00", (2018, 6, 6, 0), (2018, 6, 6, 6, 1)),
    ("en", "friday between 24:00 and 2:00",
     (2017, 7, 1, 0), (2017, 7, 1, 2, 1)),
    ("de", "Freitag zwischen 24 und 2 Uhr",
     (2017, 7, 1, 0), (2017, 7, 1, 2, 1)),
    ("en", "monday from 24:00 to 6:00", (2017, 7, 4, 0), (2017, 7, 4, 6, 1)),
    # the day after the two clocks dates the first one, as in "from 22:00 to
    # 06:00 on monday"
    ("en", "from 24:00 to 06:00 on monday",
     (2017, 7, 4, 0), (2017, 7, 4, 6, 1)),
    ("de", "von 24 bis 2 Uhr am Freitag",
     (2017, 7, 1, 0), (2017, 7, 1, 2, 1)),
    # an end at 24:00 is on the 24-hour clock, so the start is too
    ("en", "today from 9 to 24:00", (2017, 6, 27, 9), (2017, 6, 28, 0, 1)),
    ("en", "friday from 8 to 24:00", (2017, 6, 30, 8), (2017, 7, 1, 0, 1)),
    ("en", "from 9 to 24:00", (2017, 6, 27, 9), (2017, 6, 28, 0, 1)),
    ("en", "from 9 to 24:00 on friday", (2017, 6, 30, 9), (2017, 7, 1, 0, 1)),
    ("en", "from 10 to 24:00", (2017, 6, 27, 10), (2017, 6, 28, 0, 1)),
    ("en", "between 9 and 24:00", (2017, 6, 27, 9), (2017, 6, 28, 0, 1)),
    ("en", "from 6 to 24:00 on june 5", (2018, 6, 5, 6), (2018, 6, 6, 0, 1)),
    ("es", "de 9 a 24:00", (2017, 6, 27, 9), (2017, 6, 28, 0, 1)),
    ("de", "von 12 bis 24 Uhr", (2017, 6, 27, 12), (2017, 6, 28, 0, 1)),
    ("de", "Montag von 9 bis 24 Uhr", (2017, 7, 3, 9), (2017, 7, 4, 0, 1)),
    ("en", "from 10 to 12 in the evening",
     (2017, 6, 27, 22), (2017, 6, 28, 0, 1)),
    # a day until its own end
    ("de", "morgen bis 24 Uhr", (2017, 6, 28, 0), (2017, 6, 29, 0, 1)),
    ("nl", "maandag tot 24:00", (2017, 7, 3, 0), (2017, 7, 4, 0, 1)),
    ("fr", "lundi jusqu'à 24h", (2017, 7, 3, 0), (2017, 7, 4, 0, 1)),
    ("es", "de 00:00 a 24:00", (2017, 6, 28, 0), (2017, 6, 29, 0, 1)),
    ("en", "from monday 24:00 to friday 6:00",
     (2017, 7, 4, 0), (2017, 7, 7, 6, 1)),
])
def test_hour_24_in_a_range(lang, text, start, end):
    got = extract_timespan(text, lang, AFTERNOON)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        datetime(*start), datetime(*end), "")


@pytest.mark.parametrize("lang,text,start,left", [
    # night is 21:00 to 06:00 in the CLDR bands of en, so 8 is not in it, and
    # the unread range is left over
    ("en", "tonight from 8 to 24:00", (2017, 6, 27, 21), "from 8 to 24:00"),
])
def test_range_to_24_after_a_part_of_the_day_keeps_the_day(lang, text, start,
                                                           left):
    assert read(text, lang, AFTERNOON) == (datetime(*start), left)


@pytest.mark.parametrize("lang,text,day,hour", [
    ("en", "friday evening from 8 to 24:00", 30, 20),
    ("en", "friday evening between 8 and 24:00", 30, 20),
    ("en", "tomorrow night from 9 to 24:00", 28, 21),
    ("it", "venerdì sera dalle 8 alle 24:00", 30, 20),
])
def test_range_to_24_in_a_part_of_a_day(lang, text, day, hour):
    got = extract_timespan(text, lang, AFTERNOON)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        datetime(2017, 6, day, hour),
        datetime(2017, 6, day) + timedelta(days=1, minutes=1), "")


def test_a_count_of_24_is_no_hour():
    got = extract_timespan("monday until midnight for 24 guests", "en",
                           AFTERNOON)
    assert got.span.end_datetime == datetime(2017, 7, 3, 0, 1)


def test_hour_24_before_a_range_end_on_the_next_day():
    got = extract_timespan("Sperrung ab Montag, 24 Uhr, bis Dienstag, 6 Uhr",
                           "de", AFTERNOON)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        datetime(2017, 7, 4), datetime(2017, 7, 4, 6, 1), "Sperrung")


@pytest.mark.parametrize("anchor", [ANCHOR, AFTERNOON])
@pytest.mark.parametrize("lang,text", [
    ("da", "i aften klokken 24"), ("sv", "i kväll klockan 24"),
    ("nb", "i kveld klokken 24"), ("nn", "i kveld klokka 24"),
])
def test_hour_24_after_this_evening(lang, text, anchor):
    midnight = anchor.replace(hour=0, minute=0) + timedelta(days=1)
    assert read(text, lang, anchor)[0] == midnight


def test_hours_after_the_end_of_a_day():
    # Monday 2017-07-03 at 24:00 and two hours
    assert read("2 hours after monday at 24:00", "en", AFTERNOON) == (
        datetime(2017, 7, 4, 2), "")


OPEN_2057 = pytest.mark.xfail(strict=True, reason="#2057: a part of the day before "
                                                  "a range does not reach its hours")


@pytest.mark.parametrize("text,day,hour", [
    pytest.param("tonight", 27, 23, marks=OPEN_2057),
    pytest.param("tonight", 27, 24, marks=OPEN_2057),
    ("friday evening", 30, 23)])
def test_part_of_the_day_before_a_range_2057(text, day, hour):
    span = extract_timespan(f"{text} from 8 to {hour}:00", "en",
                            AFTERNOON).span
    evening = datetime(2017, 6, day)
    assert (span.start_datetime, span.end_datetime) == (
        evening + timedelta(hours=20),
        evening + timedelta(hours=hour, minutes=1))


@pytest.mark.xfail(strict=True, reason="#2057: the day after two clocks does "
                                       "not reach the first one")
@pytest.mark.parametrize("text,end", [
    ("das 20 às 23 horas de segunda-feira", datetime(2017, 7, 3, 23, 1)),
    ("das 20 às 24 horas de segunda-feira", datetime(2017, 7, 4, 0, 1)),
])
def test_portuguese_range_with_the_day_after_it_2057(text, end):
    span = extract_timespan(text, "pt", AFTERNOON).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2017, 7, 3, 20), end)


@pytest.mark.xfail(strict=True, reason="#2057")
@pytest.mark.parametrize("anchor,half", [(ANCHOR, 0), (AFTERNOON, 12)])
@pytest.mark.parametrize("lang,text,hour,left", [
    # two hours, and the writer gives the first text for 02:03 too
    ("ca", "les dues i tres", 2, "i tres"),
    ("ca", "a les 9 i 11", 9, "i 11"),
    # the minutes are masculine: "dos"
    ("ca", "les vuit i dues", 8, "i dues"),
    ("es", "a las ocho veinte por persona", 8, "veinte por persona"),
    ("es", "a las ocho veinte en total", 8, "veinte en total"),
])
def test_number_after_the_hour_is_no_minutes_2057(lang, text, hour, left,
                                                  anchor, half):
    start, rest = read(text, lang, anchor)
    assert (start.hour, start.minute, rest) == (hour + half, 0, left)


@pytest.mark.xfail(strict=True, reason="#2057")
@pytest.mark.parametrize("anchor,half", [(ANCHOR, 0), (AFTERNOON, 12)])
@pytest.mark.parametrize("text,hour", [
    ("hacia las tres treinta", 3),
    ("recuérdame para las siete treinta", 7),
])
def test_minutes_after_another_lead_2057(text, hour, anchor, half):
    got = read(text, "es", anchor)
    assert got is not None and (got[0].hour, got[0].minute) == (
        hour + half, 30)


@pytest.mark.xfail(strict=True, reason="#2057")
@pytest.mark.parametrize("anchor,monday", [
    (ANCHOR, datetime(2026, 6, 1)), (AFTERNOON, datetime(2017, 7, 3))])
def test_galician_range_of_hours_with_weekdays_2057(anchor, monday):
    got = extract_timespan("das 8 horas do luns ás 17 horas do martes", "gl",
                           anchor)
    assert got is not None
    assert got.span.start_datetime == monday + timedelta(hours=8)
    assert got.span.end_datetime == monday + timedelta(days=1, hours=17,
                                                       minutes=1)
