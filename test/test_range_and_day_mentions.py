"""extract_timespans reads a clock range together with its day.

The hours come from the words of each sentence: "from 8 to 10" starts at 08:00,
and a bare end hour reads as the clock time 10:00, one minute long.  The day is
counted from Monday 2026-06-01.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans


def clock(day, first, last):
    return datetime(2026, 6, day, first), datetime(2026, 6, day, last, 1)


def day(n):
    return datetime(2026, 6, n), datetime(2026, 6, n + 1)


def mentions(text, lang, hour):
    return [(m.span.start.datetime(), m.span.end.datetime()) for m in
            extract_timespans(text, lang, datetime(2026, 6, 1, hour))]


ONE_RANGE = [
    ("en", "book a room for 10 to 12 people from 2 to 4 pm tomorrow",
     clock(2, 14, 16)),
    ("en", "table for 4 to 6 people from 8 to 10 tomorrow", clock(2, 8, 10)),
    ("it", "tavolo per 4 a 6 persone da 8 a 10 domani", clock(2, 8, 10)),
    ("en", "lunch from 8 to 10 tomorrow", clock(2, 8, 10)),
    ("en", "lunch tomorrow from 8 to 10", clock(2, 8, 10)),
    ("en", "tomorrow, from 8 to 10", clock(2, 8, 10)),
    ("en", "lunch from 8 to 10 on friday", clock(5, 8, 10)),
    ("en", "move it to friday from 8 to 10", clock(5, 8, 10)),
    ("en", "on 5 june from 8 to 10", clock(5, 8, 10)),
    ("en", "from 10 to 12 next monday", clock(8, 10, 12)),
    ("en", "between 8 and 10 tomorrow", clock(2, 8, 10)),
    ("en", "tomorrow afternoon from 2 to 4", clock(2, 14, 16)),
    ("en", "from 8 to 10 in the evening tomorrow", clock(2, 20, 22)),
    ("en", "table for 4 people from 8 to 10 tomorrow", clock(2, 8, 10)),
    ("es", "mañana por la tarde del 2 al 4", clock(2, 14, 16)),
    ("es", "reunión de 8 a 10 mañana", clock(2, 8, 10)),
    ("es", "mañana de 8 a 10", clock(2, 8, 10)),
    ("it", "tavolo dalle 8 alle 10 domani", clock(2, 8, 10)),
    ("de", "Treffen von 8 bis 10 Uhr morgen", clock(2, 8, 10)),
    ("pt", "almoço das 8 às 10 da manhã amanhã", clock(2, 8, 10)),
    ("cs", "zítra od 8 do 11", clock(2, 8, 11)),
    ("cs", "zítra od 8 ráno do 11 ráno", clock(2, 8, 11)),
    ("pl", "jutro od 8 rano do 11 rano", clock(2, 8, 11)),
    ("sv", "i morgon från 8 på morgonen till 11 på morgonen",
     clock(2, 8, 11)),
    ("sv", "från 8 till 10 imorgon", clock(2, 8, 10)),
    ("da", "i morgen fra 8 til 10", clock(2, 8, 10)),
    ("es", "la jornada de vacunación va de una a cinco de la tarde mañana",
     clock(2, 13, 17)),
    ("en", "tomorrow evening from 8 to 10", clock(2, 20, 22)),
    ("en", "from 8 to 10 tomorrow evening", clock(2, 20, 22)),
    ("en", "from 7 to 9 pm on friday", clock(5, 19, 21)),
    ("it", "dalle 7 alle 9 di sera venerdì", clock(5, 19, 21)),
    ("sv", "från 7 till 9 på kvällen på fredag", clock(5, 19, 21)),
    ("pl", "od 7 do 9 wieczorem w piątek", clock(5, 19, 21)),
    ("el", "αύριο το απόγευμα από τις δύο έως τις πέντε", clock(2, 14, 17)),
    ("sq", "nesër pasdite nga ora dy deri në orën gjashtë", clock(2, 14, 18)),
]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,span", ONE_RANGE)
def test_the_range_is_one_mention_on_its_day(lang, text, span, hour):
    assert mentions(text, lang, hour) == [span]
    one = extract_timespan(text, lang, datetime(2026, 6, 1, hour)).span
    assert (one.start.datetime(), one.end.datetime()) == span


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "from 8 to 10 tomorrow and from 2 to 4 on friday",
     [clock(2, 8, 10), clock(5, 2, 4)]),
    ("en", "from 8 to 10 on friday and from 8 to 10 on saturday and "
           "from 1 to 2 on sunday",
     [clock(5, 8, 10), clock(6, 8, 10), clock(7, 1, 2)]),
    ("en", "call me at 3 pm tomorrow, lunch from 10 to 12 on friday",
     [clock(2, 15, 15), clock(5, 10, 12)]),
    ("en", "tomorrow and friday from 8 to 10", [day(2), clock(5, 8, 10)]),
    ("cs", "zítra od 8 do 11 a v pátek od 14 do 16",
     [clock(2, 8, 11), clock(5, 14, 16)]),
    ("de", "am Freitag von 14 bis 16 Uhr und am Samstag von 9 bis 11 Uhr",
     [clock(5, 14, 16), clock(6, 9, 11)]),
    ("es", "de 8 a 10 mañana y de 2 a 4 el viernes",
     [clock(2, 8, 10), clock(5, 2, 4)]),
    # a comma, a semicolon or no mark between the ranges
    ("en", "from 9 to 12 on thursday, from 2 to 5 on friday",
     [clock(4, 9, 12), clock(5, 2, 5)]),
    ("en", "from 9 to 12 on thursday; from 2 to 5 on friday",
     [clock(4, 9, 12), clock(5, 2, 5)]),
    ("en", "from 9 to 12 on thursday from 2 to 5 on friday",
     [clock(4, 9, 12), clock(5, 2, 5)]),
    ("en", "from 9 to 12 on thursday, from 2 to 5 pm on friday",
     [clock(4, 9, 12), clock(5, 14, 17)]),
    ("en", "from 7 to 9 pm on friday, from 8 to 10 am on saturday",
     [clock(5, 19, 21), clock(6, 8, 10)]),
    ("en", "from 8 to 10 tomorrow, from 2 to 4 on friday and from 1 to 3 on "
           "sunday", [clock(2, 8, 10), clock(5, 2, 4), clock(7, 1, 3)]),
    ("en", "from 9 am to 12 pm on wednesday, from 2 to 5 pm on thursday, "
           "from 1 to 2 pm on friday",
     [clock(3, 9, 12), clock(4, 14, 17), clock(5, 13, 14)]),
    ("en", "tomorrow from 8 to 10, friday from 2 to 4, sunday from 1 to 3",
     [clock(2, 8, 10), clock(5, 2, 4), clock(7, 1, 3)]),
    ("en", "monday from 9 to 12, tuesday from 2 to 5",
     [clock(1, 9, 12), clock(2, 2, 5)]),
    ("en", "monday from 9 to 12 tuesday from 2 to 5",
     [clock(1, 9, 12), clock(2, 2, 5)]),
    ("fr", "ouvert de 9h à 12h mercredi, de 14h à 17h jeudi",
     [clock(3, 9, 12), clock(4, 14, 17)]),
    ("fr", "demain de 8h à 10h et vendredi de 14h à 16h",
     [clock(2, 8, 10), clock(5, 14, 16)]),
    # the day behind the comma is not the day of the range before it
    ("en", "closed from 9 to 12, tomorrow from 2 to 4", [clock(2, 2, 4)]),
])
def test_each_range_of_a_list_keeps_its_own_day(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


def test_the_range_takes_one_of_two_days():
    """The day that extract_timespan takes; the other stays a mention."""
    assert mentions("monday from 8 to 10 tuesday", "en", 9) == [
        day(1), clock(2, 8, 10)]


@pytest.mark.parametrize("text", [
    "from 9 to 12 on thursday, from 2 to 5 pm",
    "from 9 to 12 on thursday i work, from 2 pm to 5 pm",
    "from 9 to 12 on thursday i work, from 2 pm to 5 pm i rest",
])
def test_a_range_without_a_day_leaves_the_dated_range_before_it(text):
    assert mentions(text, "en", 9) == [clock(4, 9, 12), clock(1, 14, 17)]


def test_the_mention_holds_the_words_of_the_range_and_the_day():
    text = "lunch from 8 to 10 on friday with Ana"
    found, = extract_timespans(text, "en", datetime(2026, 6, 1, 9))
    assert found.text == "from 8 to 10 on friday"
    assert text[slice(*found.char_span)] == found.text


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "from 10 to 12 people tomorrow", [day(2)]),
    ("en", "tomorrow from 10 to 12 people", [day(2)]),
    ("en", "tomorrow between 8 and 10 people", [day(2)]),
    ("en", "prices from 10 to 20 dollars tomorrow", [day(2)]),
    ("en", "tomorrow from 10 to 12, 14 or 16", [day(2)]),
    ("en", "tomorrow scores from 3 to 1", [day(2)]),
    ("en", "version from 1.2 to 1.4 on friday", [day(5)]),
    ("en", "from 3 to 5 days on friday", [day(5)]),
    ("en", "10, 12 and 14 june", [day(10), day(12), day(14)]),
    ("en", "from monday to friday from 9 to 5",
     [(datetime(2026, 6, 1), datetime(2026, 6, 6))]),
    ("en", "between monday and friday from 8 to 10",
     [(datetime(2026, 6, 1), datetime(2026, 6, 6))]),
    ("en", "from june 5 to june 12",
     [(datetime(2026, 6, 5), datetime(2026, 6, 13))]),
    ("es", "mañana de 3 a 5 personas", [day(2)]),
    ("es", "de 3 a 5 personas mañana", [day(2)]),
    ("it", "da 10 a 12 persone domani", [day(2)]),
    ("fr", "demain de 8 à 10 personnes", [day(2)]),
    ("pl", "jutro od 10 do 12 stron", [day(2)]),
    ("pl", "od 10 do 12 osób jutro", [day(2)]),
])
def test_numbers_that_are_no_clock_leave_the_day(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.parametrize("hour", [9, 14])
def test_words_before_the_range_give_the_half_of_the_day(hour):
    """No span of the whole range, but no range in the night either."""
    text = "esta tarde de les cuatro a les siete"
    assert mentions(text, "ast", hour) == [clock(1, 19, 19)]


#: a word in front of the range says what is counted, or the part of the day is
#: no day of the range
ONE_DATE = [
    ("en", "kids from 3 to 6 on saturday"),
    ("en", "we won from 3 to 1 on friday"),
    ("en", "tonight from 7 to 9 pm"),
    ("en", "tonight between 7 and 9 pm"),
    ("en", "tonight, from 7 to 9 pm"),
    ("en", "chapters 3 to 5 from 8 to 10 tomorrow"),
    ("es", "niños de 3 a 6 el sábado"),
    ("es", "clase de yoga de 3 a 6 el sábado"),
    ("es", "de 3 a 6 el sábado"),
    ("es", "abierto mañana de 9 a 14"),
    ("es", "mesa para 4 personas de 8 a 10 mañana"),
    ("pt", "o preço subiu de 10 a 20 ontem"),
    ("pt", "a loja abre de 9 a 18 amanhã"),
    ("pt", "consulta das 8 às 10 amanhã"),
    ("de", "Kinder von 3 bis 6 am Samstag"),
    ("de", "geöffnet von 9 bis 12 am Samstag"),
    ("it", "pranzo da 12 a 14 domani"),
    ("it", "bambini dai 3 ai 6 anni sabato"),
    ("nl", "open van 9 tot 12 op maandag"),
    ("fr", "ouvert demain de 9h à 12h"),
] + [(lang, text) for lang, text, _span in ONE_RANGE]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", ONE_DATE)
def test_a_text_with_one_date_reads_as_in_extract_timespan(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    found, = extract_timespans(text, lang, anchor)
    assert found.span == extract_timespan(text, lang, anchor).span


def _two(first, last):
    """Monday 9 to ``first``, Tuesday 14 to ``last``."""
    return [clock(1, 9, first), clock(2, 14, last)]


@pytest.mark.parametrize("hour", [8, 7])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "monday from 9 am to 11 am, tuesday from 2 pm to 4 pm", _two(11, 16)),
    ("en", "monday from 9 am to 11 am; tuesday from 2 pm to 4 pm", _two(11, 16)),
    ("en", "monday from 9 am to 11 am, on tuesday from 2 pm to 4 pm",
     _two(11, 16)),
    ("en", "monday from 9:00 to 11:00, tuesday from 14:00 to 16:00",
     _two(11, 16)),
    ("en", "monday from 9 am to 5 pm, tuesday from 2 pm to 4 pm", _two(17, 16)),
    ("en", "monday from 9 am to 5 pm, tuesday between 2 pm and 4 pm",
     _two(17, 16)),
    ("en", "from 9 am to 11 am on monday, tuesday from 2 pm to 4 pm",
     _two(11, 16)),
    ("en", "monday from 9 am to 11 am, tuesday from 2 pm to 4 pm, "
           "friday from 10 am to 1 pm", _two(11, 16) + [clock(5, 10, 13)]),
    ("de", "Montag von 9:00 bis 11:00 Uhr, Dienstag von 14:00 bis 16:00 Uhr",
     _two(11, 16)),
    ("nl", "maandag van 9:00 tot 11:00, dinsdag van 14:00 tot 16:00",
     _two(11, 16)),
    ("it", "lunedì dalle 9:00 alle 11:00, martedì dalle 14:00 alle 16:00",
     _two(11, 16)),
    ("sv", "måndag från 9:00 till 11:00, tisdag från 14:00 till 16:00",
     _two(11, 16)),
    ("da", "mandag fra 9:00 til 11:00, tirsdag fra 14:00 til 16:00",
     _two(11, 16)),
    ("pl", "poniedziałek od 9:00 do 11:00, wtorek od 14:00 do 16:00",
     _two(11, 16)),
    ("cs", "pondělí od 9:00 do 11:00, úterý od 14:00 do 16:00", _two(11, 16)),
    ("ru", "понедельник с 9:00 до 11:00, вторник с 14:00 до 16:00",
     _two(11, 16)),
    ("uk", "понеділок з 9:00 до 11:00, вівторок з 14:00 до 16:00",
     _two(11, 16)),
    ("fr", "lundi de 9h à 11h et mardi de 14h à 16h", _two(11, 16)),
    ("fr", "lundi de 9h à 11h, mardi de 14h à 16h", _two(11, 16)),
])
def test_a_day_behind_a_break_goes_with_its_own_range(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text", [
    "at 9 am, tuesday", "we meet at 9 am, tuesday, in the office",
    "at 9 am, tuesday from the station"])
def test_a_day_behind_a_break_with_no_clock_of_its_own(text, hour):
    start = datetime(2026, 6, 2, 9)
    assert mentions(text, "en", hour) == [(start, start + timedelta(minutes=1))]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "monday from 9 am to 11 am, tuesday 2 june from 2 pm to 4 pm",
     _two(11, 16)),
    ("en", "monday, 1 june, from 9 am to 11 am, tuesday, 2 june, "
           "from 2 pm to 4 pm", _two(11, 16)),
    ("de", "Montag von 9:00 bis 11:00 Uhr, Dienstag, 2. Juni, "
           "von 14:00 bis 16:00 Uhr", _two(11, 16)),
    ("nl", "maandag van 9:00 tot 11:00, dinsdag 2 juni van 14:00 tot 16:00",
     _two(11, 16)),
    ("fr", "lundi de 9h à 11h, mardi 2 juin de 14h à 16h", _two(11, 16)),
    ("es", "lunes de 9:00 a 11:00, martes 2 de junio de 14:00 a 16:00",
     _two(11, 16)),
    ("pt", "segunda-feira das 9h às 11h, terça-feira 2 de junho "
           "das 14h às 16h", _two(11, 16)),
    ("it", "lunedì dalle 9:00 alle 11:00, martedì 2 giugno "
           "dalle 14:00 alle 16:00", _two(11, 16)),
    ("sv", "måndag från 9:00 till 11:00, tisdag 2 juni från 14:00 till 16:00",
     _two(11, 16)),
    ("da", "mandag fra 9:00 til 11:00, tirsdag den 2. juni "
           "fra 14:00 til 16:00", _two(11, 16)),
    ("pl", "poniedziałek od 9:00 do 11:00, wtorek 2 czerwca "
           "od 14:00 do 16:00", _two(11, 16)),
    ("cs", "pondělí od 9:00 do 11:00, úterý 2. června od 14:00 do 16:00",
     _two(11, 16)),
    ("ru", "понедельник с 9:00 до 11:00, вторник 2 июня с 14:00 до 16:00",
     _two(11, 16)),
    ("uk", "понеділок з 9:00 до 11:00, вівторок 2 червня з 14:00 до 16:00",
     _two(11, 16)),
])
def test_a_weekday_with_its_date_goes_with_its_own_range(
        lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "monday from 9 am to 11 am tuesday from 2 pm to 4 pm", _two(11, 16)),
    ("en", "today from 9 am to 11 am tomorrow from 2 pm to 4 pm", _two(11, 16)),
    ("en", "tomorrow from 9 am to 11 am friday from 2 pm to 4 pm",
     [clock(2, 9, 11), clock(5, 14, 16)]),
    ("en", "monday from 9 am to 11 am friday from 2 pm to 4 pm "
           "saturday from 10 am to 11 am",
     [clock(1, 9, 11), clock(5, 14, 16), clock(6, 10, 11)]),
    ("en", "from 9 am to 11 am tuesday from 2 pm to 4 pm friday",
     [clock(2, 9, 11), clock(5, 14, 16)]),
    ("de", "Montag von 9:00 bis 11:00 Uhr Dienstag von 14:00 bis 16:00 Uhr",
     _two(11, 16)),
    ("nl", "maandag van 9:00 tot 11:00 dinsdag van 14:00 tot 16:00",
     _two(11, 16)),
    ("fr", "lundi de 9h à 11h mardi de 14h à 16h", _two(11, 16)),
    ("es", "lunes de 9:00 a 11:00 martes de 14:00 a 16:00", _two(11, 16)),
    ("pt", "segunda das 9 às 11 terça das 14 às 16", _two(11, 16)),
    ("pt", "segunda das 9 às 11, terça das 14 às 16", _two(11, 16)),
    ("pt", "amanhã das 8 às 10 e sexta das 14 às 16",
     [clock(2, 8, 10), clock(5, 14, 16)]),
    ("it", "lunedì dalle 9:00 alle 11:00 martedì dalle 14:00 alle 16:00",
     _two(11, 16)),
    ("pl", "poniedziałek od 9:00 do 11:00 wtorek od 14:00 do 16:00",
     _two(11, 16)),
    ("cs", "pondělí od 9:00 do 11:00 úterý od 14:00 do 16:00", _two(11, 16)),
    ("ru", "понедельник с 9:00 до 11:00 вторник с 14:00 до 16:00",
     _two(11, 16)),
])
def test_days_with_no_break_go_with_their_own_ranges(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,date", [
    ("en", "at 9 am, tuesday from 2 offices", (6, 2)),
    ("en", "the call is at 9 am, tuesday between 2 meetings", (6, 2)),
    ("en", "we open at 9 am, friday from 1 july", (7, 3)),
    ("en", "swimming at 9 am, saturday from 10 october", (10, 17)),
    ("de", "um 9:00 Uhr, Dienstag von 2 Kollegen", (6, 2)),
    ("es", "reunión a las 9:00, martes de 2 horas", (6, 2)),
    ("es", "a las 9:00, el martes de 3 niños", (6, 2)),
    ("pt", "reunião às 9:00, terça-feira de 2 horas", (6, 2)),
    ("fr", "à 9h, mardi de 3 personnes", (6, 2)),
    ("nl", "om 9:00, dinsdag van 3 mensen", (6, 2)),
    ("ru", "встреча в 9:00, вторник с 3 коллегами", (6, 2)),
    ("uk", "об 9:00, вівторок з 2 друзями", (6, 2)),
])
def test_a_count_or_a_date_behind_the_day_is_no_clock(lang, text, date, hour):
    start = datetime(2026, *date, 9)
    assert mentions(text, lang, hour) == [(start, start + timedelta(minutes=1))]


def _at(day, hour):
    """The clock time ``hour`` of a June day, one minute long."""
    return clock(day, hour, hour)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("en", "dentist at 9 am, friday, tomorrow at 5 pm gym",
     [_at(5, 9), _at(2, 17)]),
    ("en", "dentist at 9 am, friday, today at 5 pm gym",
     [_at(5, 9), _at(1, 17)]),
    ("en", "dentist from 9 am to 10 am, friday, tomorrow at 5 pm gym",
     [clock(5, 9, 10), _at(2, 17)]),
    ("en", "dentist at 9 am, friday, tomorrow from 2 pm to 4 pm gym",
     [_at(5, 9), clock(2, 14, 16)]),
    ("en", "dentist at 9 am, friday, christmas at 5 pm gym",
     [_at(5, 9), (datetime(2026, 12, 25, 17), datetime(2026, 12, 25, 17, 1))]),
    ("de", "Zahnarzt um 9:00 Uhr, Freitag, morgen um 17:00 Uhr Sport",
     [_at(5, 9), _at(2, 17)]),
    ("es", "dentista a las 9:00, viernes, mañana a las 17:00 gimnasio",
     [_at(5, 9), _at(2, 17)]),
    ("fr", "dentiste à 9h, vendredi, demain à 17h sport",
     [_at(5, 9), _at(2, 17)]),
    ("it", "dentista alle 9:00, venerdì, domani alle 17:00 palestra",
     [_at(5, 9), _at(2, 17)]),
    ("pt", "dentista às 9:00, sexta, amanhã às 17:00 ginásio",
     [_at(5, 9), _at(2, 17)]),
    ("nl", "tandarts om 9:00, vrijdag, morgen om 17:00 sport",
     [_at(5, 9), _at(2, 17)]),
    ("ru", "стоматолог в 9:00, пятница, завтра в 17:00 спортзал",
     [_at(5, 9), _at(2, 17)]),
    ("pl", "dentysta o 9:00, piątek, jutro o 17:00 siłownia",
     [_at(5, 9), _at(2, 17)]),
])
def test_another_day_behind_a_weekday_is_not_its_date(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,spans", [
    ("pt", "dentista às 9:00, quarta e às 17:00, sexta",
     [_at(3, 9), _at(5, 17)]),
    ("pt", "reunião às 14:00, amanhã e às 9:00 quinta",
     [_at(2, 14), _at(4, 9)]),
    ("pt", "dentista às 9:00, quarta e das 14:00 às 16:00, sexta",
     [_at(3, 9), clock(5, 14, 16)]),
    ("it", "dentista alle 9:00, mercoledì e alle 17:00, venerdì",
     [_at(3, 9), _at(5, 17)]),
    ("it", "riunione alle 14:00, domani e alle 9:00 giovedì",
     [_at(2, 14), _at(4, 9)]),
])
def test_an_and_behind_the_day_ends_its_clause(lang, text, spans, hour):
    assert mentions(text, lang, hour) == spans


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a verb stands between the day and its clock: "
    "https://github.com/TigreGotico/chronologia/issues/2293"))
@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("en", "tomorrow from 9 am to 11 am, friday i work from 2 pm to 4 pm"),
    ("de", "morgen von 9:00 bis 11:00 Uhr, Freitag arbeite ich "
           "von 14:00 bis 16:00 Uhr"),
    ("nl", "morgen van 9:00 tot 11:00, vrijdag werk ik "
           "van 14:00 tot 16:00"),
])
def test_a_verb_between_the_second_day_and_its_range(lang, text, hour):
    assert mentions(text, lang, hour) == [clock(2, 9, 11), clock(5, 14, 16)]
