"""The end of a range that names a date and a clock ("from may 3 to june 5 at 18:00").

Expected values are counted by hand from the anchor of each test.
"""
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.schema import validate_reachability

INSIDE = datetime(2026, 6, 1)       # a Monday, between the two ends
BEFORE = datetime(2026, 4, 1)
AFTER = datetime(2026, 6, 10)


def _read(text, lang, anchor=INSIDE):
    got = extract_timespan(text, lang, anchor)
    assert got is not None, text
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("anchor,year", [
    (INSIDE, 2026), (BEFORE, 2026), (AFTER, 2027)])
@pytest.mark.parametrize("lang,text", [
    ("en", "from may 3 to june 5 at 18:00"),
    ("en", "from may 3 to june 5 at 6pm"),
    ("de", "vom 3. mai bis 5. juni um 18 uhr"),
    ("fr", "du 3 mai au 5 juin à 18h"),
    ("es", "del 3 de mayo al 5 de junio a las 18"),
    ("it", "iscrizioni aperte dal 3 maggio al 5 giugno alle ore 18"),
    ("pt", "de 3 de maio a 5 de junho às 18h"),
    ("gl", "do 3 de maio ao 5 de xuño ás 18"),
    ("ca", "del 3 de maig al 5 de juny a les 18"),
    ("nl", "van 3 mei tot 5 juni om 18 uur"),
    ("da", "fra 3. maj til 5. juni klokken 18"),
    ("sv", "från 3 maj till 5 juni klockan 18"),
    ("nb", "fra 3. mai til 5. juni klokken 18"),
    ("pl", "od 3 maja do 5 czerwca o 18:00"),
    ("cs", "od 3. května do 5. června v 18:00"),
    ("ru", "с 3 мая до 5 июня в 18:00"),
])
def test_a_clock_on_a_date_ends_the_range_on_that_date(lang, text, anchor, year):
    assert _read(text, lang, anchor) == (
        datetime(year, 5, 3), datetime(year, 6, 5, 18, 1))


@pytest.mark.parametrize("anchor,text,start,end", [
    (INSIDE, "from may 3 at 9am to june 5 at 6pm",
     datetime(2026, 5, 3, 9), datetime(2026, 6, 5, 18, 1)),
    (INSIDE, "from may 3 to friday june 5 at 18:00",
     datetime(2026, 5, 3), datetime(2026, 6, 5, 18, 1)),
    (INSIDE, "from may 3 to june 5, at 18:00",
     datetime(2026, 5, 3), datetime(2026, 6, 5, 18, 1)),
    (INSIDE, "from december 1 to january 10 at 18:00",
     datetime(2026, 12, 1), datetime(2027, 1, 10, 18, 1)),
    # read forward from the anchor, both ends are in 2027
    (datetime(2026, 12, 20), "from december 1 to january 10 at 18:00",
     datetime(2026, 12, 1), datetime(2027, 1, 10, 18, 1)),
    (INSIDE, "from january 5 to christmas at 16:00",
     datetime(2026, 1, 5), datetime(2026, 12, 25, 16, 1)),
    pytest.param(datetime(2026, 12, 20), "from june 11 at 9:00 to january 5 at 18:00",
                 datetime(2026, 6, 11, 9), datetime(2027, 1, 5, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
])
def test_the_year_of_a_dated_end_with_a_clock(anchor, text, start, end):
    assert _read(text, "en", anchor) == (start, end)


@pytest.mark.parametrize("text,start,end", [
    # a clock with no date of its own still ends on the next day
    ("from 10pm on june 5 to 6am",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 6, 1)),
    # a day after a comma is of another clause
    ("from june 5 10pm to 2am, christmas off",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 2, 1)),
    # the date after the pair is the day of the start
    ("from 10pm to 2am on june 5",
     datetime(2026, 6, 5, 22), datetime(2026, 6, 6, 2, 1)),
])
def test_a_clock_with_no_date_rolls_by_days(text, start, end):
    assert _read(text, "en") == (start, end)


def test_an_end_before_the_start_makes_no_range():
    # the start is read alone, as in "from june 12 to june 5"
    assert _read("from june 12 to june 5 at 18:00", "en") == (
        datetime(2026, 6, 12), datetime(2026, 6, 13))


def _june(day, hour, minute=0):
    return datetime(2026, 6, day, hour, minute)


@pytest.mark.parametrize("lang,text,start,end", [
    # the lead or the joint holds the article of the hour
    ("it", "dalle 9 del 5 giugno alle 11", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle ore 9 del 5 giugno alle 11", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle ore 9 alle ore 11 del 5 giugno", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle 9 di venerdì 5 giugno alle 11", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle nove del cinque giugno alle undici", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle 22 del 5 giugno alle 6", _june(5, 22), _june(6, 6, 1)),
    ("it", "dalle 9 alle 11 del 5 giugno", _june(5, 9), _june(5, 11, 1)),
    ("it", "dalle 9 alle 11 e 30 del 5 giugno", _june(5, 9), _june(5, 11, 31)),
    ("it", "dalle 22 del 5 giugno alle 6 del 6 giugno", _june(5, 22), _june(6, 6, 1)),
    ("it", "strada chiusa dall'una del 5 giugno alle 6", _june(5, 1), _june(5, 6, 1)),
    ("it", "dalle 9 del 5 giugno all'una del 6 giugno", _june(5, 9), _june(6, 1, 1)),
    ("it", "dalla mezzanotte del 5 giugno alle 6", _june(5, 0), _june(5, 6, 1)),
    ("it", "negozio aperto dalle 9 del 5 giugno alle 18 del 7 giugno",
     _june(5, 9), _june(7, 18, 1)),
    ("pt", "das 9 de 5 de junho às 11", _june(5, 9), _june(5, 11, 1)),
    ("pt", "das 9 às 11 de 5 de junho", _june(5, 9), _june(5, 11, 1)),
    ("pt", "das nove às onze de 5 de junho", _june(5, 9), _june(5, 11, 1)),
    ("gl", "das 9 do 5 de xuño ás 11", _june(5, 9), _june(5, 11, 1)),
    # one end has a day word and no date, or both ends have a day
    ("it", "dalle 9 di oggi alle 18 del 5 giugno", _june(1, 9), _june(5, 18, 1)),
    ("it", "dalle 9 di domani alle 18 del 5 giugno", _june(2, 9), _june(5, 18, 1)),
    ("pt", "das 9 de hoje às 18 de 5 de junho", _june(1, 9), _june(5, 18, 1)),
    ("gl", "das 9 de hoxe ás 18 do 5 de xuño", _june(1, 9), _june(5, 18, 1)),
    # the article is a word of its own, or the hour has its own word
    ("es", "de las 9 del 5 de junio a las 11", _june(5, 9), _june(5, 11, 1)),
    ("ca", "de les 9 del 5 de juny a les 11", _june(5, 9), _june(5, 11, 1)),
    ("de", "von 9 uhr am 5. juni bis 11 uhr", _june(5, 9), _june(5, 11, 1)),
    ("nl", "van 9 uur op 5 juni tot 11 uur", _june(5, 9), _june(5, 11, 1)),
    ("en", "from 9am on june 5 to 11am", _june(5, 9), _june(5, 11, 1)),
])
def test_a_date_beside_either_clock_of_a_range(lang, text, start, end):
    assert _read(text, lang) == (start, end)


def test_the_short_form_before_a_day_is_no_hour():
    assert _read("consegna dall'8 giugno", "it") == (_june(8, 0), _june(9, 0))


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("en", "from 3 to 5 june at 18:00", _june(3, 0), _june(5, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2111")),
    pytest.param("es", "del 5 de junio a las 9 al 6 de junio a las 12",
                 _june(5, 9), _june(6, 12, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2112")),
    ("de", "vom 5. juni um 9 uhr bis 6. juni um 12 uhr",
     _june(5, 9), _june(6, 12, 1)),
])
def test_a_date_at_both_ends_with_a_clock(lang, text, start, end):
    assert _read(text, lang) == (start, end)


def test_a_clock_that_leaves_the_next_date_unread_keeps_its_day():
    # the whole range is #2112; the end 9:30 names no date
    got = extract_timespan("dal 5 giugno alle 9:30 al 6 giugno alle 12:30", "it", INSIDE)
    assert got.span.start_datetime == _june(5, 0)
    assert got.span.end_datetime == _june(5, 9, 31)


@pytest.mark.parametrize("lang, text, day", [
    ("cs", "Letos na Štědrý den chceme s celou rodinou vyrazit na chalupu do Krkonoš, "
           "kde budeme péct vánočku a večer zdobit stromek.", datetime(2017, 12, 24)),
    ("nn", "Vi har tenkt å feire nyttårsaftan på hytta til besteforeldra mine i år, "
           "med raketter over fjorden og fiskesuppe til middag.", datetime(2017, 12, 31)),
    ("uk", "На Великдень ми всією родиною поїдемо до бабусі в село, щоб зранку разом "
           "посвятити паску в старенькій церкві.", datetime(2018, 4, 8)),
])
def test_a_place_before_a_comma_is_no_date_of_the_end(lang, text, day):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 13, 4))
    assert got.span.start_datetime == day


@pytest.mark.parametrize("text,first,last", [
    ("il negozio è chiuso dal 5 giugno alle 9 al 6 giugno alle 18", (6, 5), _june(6, 18, 1)),
    ("dal 5 giugno alle 18 al 7 giugno alle 10", (6, 5), _june(7, 10, 1)),
    ("dal 20 dicembre alle 9 al 7 gennaio alle 12", (12, 20), datetime(2027, 1, 7, 12, 1)),
    ("da venerdì 5 giugno alle 9 a domenica 7 giugno alle 18", (6, 5), _june(7, 18, 1)),
    ("da oggi alle 9 al 5 giugno alle 18", (6, 1), _june(5, 18, 1)),
    ("da domani alle 9 al 5 giugno alle 18", (6, 2), _june(5, 18, 1)),
    ("da venerdì alle 9 al 7 giugno alle 18", (6, 5), _june(7, 18, 1)),
    ("da stasera alle 10 al 2 giugno alle 2", (6, 1), datetime(2026, 6, 3)),
    ("da stasera alle 10 al 1 giugno alle 2", (6, 1), datetime(2026, 6, 2)),
    ("dal 5 giugno alle 9 al 7 giugno", (6, 5), datetime(2026, 6, 8)),
])
def test_the_end_never_takes_the_clock_of_the_start(text, first, last):
    # the clock of the start is #2112, and an hour behind "stasera" keeps the
    # end on its whole day
    start, end = _read(text, "it")
    assert (start.year, start.month, start.day) == (2026, *first)
    assert end == last


@pytest.mark.parametrize("lang,text", [
    ("fr", "train à 9h le 5 juin, retour le 7 juin"),
    ("fr", "concert à 21h le 5 juin et le 6 juin"),
    ("fr", "rendez-vous à 9h le 5 juin ou lundi"),
    ("fr", "rappelle-moi à 9h le 5 juin que marie arrive demain"),
    ("fr", "rappelle-moi à 9h le 5 juin d'acheter du pain pour le 6 juin"),
])
def test_a_second_date_does_not_move_the_clock_to_today(lang, text):
    assert _read(text, lang)[0].date() == _june(5, 0).date()


@pytest.mark.parametrize("lang,text", [
    ("pt", "de segunda a sexta das 9 às 18 e sábado das 10 às 13"),
    ("gl", "de luns a venres das 9 ás 18 e sábado das 10 ás 13"),
    ("ca", "de dilluns a divendres de les 9 a les 18 i dissabte de les 10 a les 13"),
    ("es", "de lunes a viernes de 9 a 18 y sábado de 10 a 13"),
    ("it", "dal lunedì al venerdì dalle 9 alle 18 e sabato dalle 10 alle 13"),
    ("en", "from monday to friday from 9 to 18 and saturday from 10 to 13"),
])
def test_opening_hours_with_a_second_day_keep_the_days_and_the_hours(lang, text):
    got = extract_timespan(text, lang, INSIDE)
    assert (got.span.start_datetime, got.span.end_datetime) == (_june(1, 0), _june(6, 0))
    assert "9" in got.remainder and "18" in got.remainder


@pytest.mark.parametrize("lang,text", [
    ("it", "dalle 9 alle 11 del 5 giugno e dalle 14 alle 16 del 6 giugno"),
    ("pt", "das 9 às 11 de 5 de junho e das 14 às 16 de 6 de junho"),
    ("gl", "das 9 ás 11 do 5 de xuño e das 14 ás 16 do 6 de xuño"),
])
def test_two_dated_ranges_are_not_read_as_today(lang, text):
    got = extract_timespan(text, lang, INSIDE)
    assert got is None or got.span.start_datetime.date() != INSIDE.date()


@pytest.mark.parametrize("lang,text", [
    ("de", "von heute um 9 uhr bis 5. juni um 18 uhr"),
    ("es", "de las 9 de hoy a las 18 del 5 de junio"),
    ("ca", "de les 9 d'avui a les 18 del 5 de juny"),
    ("pt", "de hoje às 9 a 5 de junho às 18"),
    ("gl", "de hoxe ás 9 ao 5 de xuño ás 18"),
    ("en", "from today at 9 to june 5 at 18:00"),
])
def test_a_dated_end_stays_on_its_date_after_a_named_day(lang, text):
    assert _read(text, lang) == (_june(1, 9), _june(5, 18, 1))


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("en", "concert at 9pm on june 5 and june 6",
                 _june(5, 21), _june(5, 21, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
    pytest.param("fr", "concert à 21h le 5 juin et le 6 juin",
                 _june(5, 21), _june(5, 21, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
    pytest.param("fr", "de 9h à 11h le 5 juin", _june(5, 9), _june(5, 11, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
    pytest.param("en", "from june 5 at 9am to 11am for the july 4 party",
                 _june(5, 9), _june(5, 11, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2148")),
    pytest.param("es", "de 9 a 12 y el sábado de 10 a 14",
                 _june(1, 9), _june(1, 12, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2148")),
    pytest.param("pt", "visitas das 10 às 12", _june(1, 10), _june(1, 12, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2148")),
])
def test_a_clock_before_a_second_date(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "book the room from tomorrow 9am to 11am for the june meeting",
     _june(2, 9), _june(2, 11, 1)),
    ("en", "block my calendar from friday 2pm to 4pm for the june review",
     _june(5, 14), _june(5, 16, 1)),
    ("en", "from june 5 at 9am to 11am for the june meeting",
     _june(5, 9), _june(5, 11, 1)),
    ("en", "i am busy from tomorrow 9am to 5pm in june", _june(2, 9), _june(2, 17, 1)),
    ("en", "from today at 9 to 5pm may i come", _june(1, 9), _june(1, 17, 1)),
    ("de", "raum von morgen 9 uhr bis 11 uhr für das juni treffen",
     _june(2, 9), _june(2, 11, 1)),
    ("de", "vom 5. juni um 9 uhr bis 11 uhr für den juli plan",
     _june(5, 9), _june(5, 11, 1)),
    ("de", "von heute 9 uhr bis 18 uhr mai ausverkauf", _june(1, 9), _june(1, 18, 1)),
    ("it", "prenota la sala dalle 9 di domani alle 11 per la riunione di giugno",
     _june(2, 9), _june(2, 11, 1)),
    ("it", "dalle 9 di oggi alle 11 riunione di maggio", _june(1, 9), _june(1, 11, 1)),
    ("it", "aperti dalle 9 di sabato alle 18 fino a giugno",
     _june(6, 9), _june(6, 18, 1)),
    ("pt", "das 9 de amanhã às 11 reunião de junho", _june(2, 9), _june(2, 11, 1)),
])
def test_a_month_with_no_day_is_no_date_of_the_end(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("text,day", [
    ("sono occupato dalle 9 di oggi alle 18 e il 5 giugno alle 10 parto", 1),
    ("dalle 9 di domani alle 18 e il 5 giugno sono libero", 2),
])
def test_a_date_of_the_next_clause_does_not_lose_the_range(text, day):
    start, end = _read(text, "it")
    assert start == _june(day, 9)
    assert (end.day, end.hour) == (day, 18)


def test_hour_leads_without_an_at_word_are_a_locale_error():
    spec = load_lang_spec("it")
    broken = replace(spec, hour_leads=frozenset({"dalle"}))
    assert any("clause_hour_lead.voc" in e
               for e in validate_reachability(broken, {}, "it"))


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from friday 10pm to 2am june 5", _june(5, 22), _june(6, 2, 1)),
    ("en", "from friday at 10pm to 2am on friday june 5",
     _june(5, 22), _june(6, 2, 1)),
    ("en", "from today 9pm to 1am june 1", _june(1, 21), _june(2, 1, 1)),
    ("en", "from tomorrow at 10pm to june 2 at 2am",
     _june(2, 22), _june(3, 2, 1)),
    ("en", "from june 5 at 10pm to 2am on june 5", _june(5, 22), _june(6, 2, 1)),
    ("en", "from tonight at 10 to june 1 at 2am", _june(1, 22), _june(2, 2, 1)),
    ("de", "von freitag 22 uhr bis 2 uhr am 5. juni",
     _june(5, 22), _june(6, 2, 1)),
    ("de", "von heute 22 uhr bis 2 uhr am 1. juni", _june(1, 22), _june(2, 2, 1)),
    ("es", "de las 22 del viernes a las 2 del 5 de junio",
     _june(5, 22), _june(6, 2, 1)),
    ("es", "de las 22 de hoy a las 2 del 1 de junio",
     _june(1, 22), _june(2, 2, 1)),
    ("pt", "de sexta às 22 até às 2 de 5 de junho", _june(5, 22), _june(6, 2, 1)),
    ("pt", "das 22 de sexta às 2 de 5 de junho", _june(5, 22), _june(6, 2, 1)),
    ("nl", "van vrijdag 22 uur tot 2 uur op 5 juni",
     _june(5, 22), _june(6, 2, 1)),
    ("it", "dalle 22 di venerdì alle 2 del 5 giugno",
     _june(5, 22), _june(6, 2, 1)),
    ("it", "dalle 22 di stasera alle 2 del 1 giugno",
     _june(1, 22), _june(2, 2, 1)),
    ("it", "dalle 9 di venerdì alle 18 del 5 giugno",
     _june(5, 9), _june(5, 18, 1)),
    pytest.param("en", "from yesterday 9 to 11am on june 9",
                 datetime(2026, 5, 31, 9), _june(9, 11, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
    pytest.param("it", "dalle 9 del 5/6/2026 alle 18 del 7/6/2026",
                 _june(5, 9), _june(7, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
])
def test_a_night_can_have_the_date_of_its_first_day(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from yesterday at 9 to june 9 at 18:00", _june(9, 9), _june(9, 18, 1)),
    ("en", "from yesterday at 9 to 18:00 on june 9", _june(9, 9), _june(9, 18, 1)),
    ("en", "from yesterday 9 to 11am on june 9", _june(9, 9), _june(9, 11, 1)),
    ("en", "from last friday at 9 to june 5 at 18:00",
     _june(5, 9), _june(5, 18, 1)),
    ("de", "von gestern 9 uhr bis 17 uhr am 9. juni",
     _june(9, 9), _june(9, 17, 1)),
    ("es", "de las 9 de ayer a las 17 del 9 de junio",
     _june(9, 9), _june(9, 17, 1)),
    ("ca", "de les 9 d'ahir a les 17 del 9 de juny", _june(9, 9), _june(9, 17, 1)),
    ("pt", "das 9 de ontem às 17 de 9 de junho", _june(9, 9), _june(9, 17, 1)),
    ("it", "dalle 9 di ieri alle 17 del 9 giugno", _june(9, 9), _june(9, 17, 1)),
    # the date of the end is after the anchor
    ("en", "from yesterday at 9 to june 10 at 18:00",
     _june(9, 9), _june(10, 18, 1)),
    pytest.param("it", "dalle 22 di ieri alle 2 del 9 giugno",
                 _june(9, 22), _june(10, 2, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
    pytest.param("pt", "das 22 de ontem às 2 de 9 de junho",
                 _june(9, 22), _june(10, 2, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
    pytest.param("en", "from today at 9 to june 10 2027 at 18:00",
                 _june(10, 9), datetime(2027, 6, 10, 18, 1),
                 marks=pytest.mark.xfail(strict=True, reason="#2163")),
])
def test_a_date_that_has_passed_ends_the_range_on_that_day(
        lang, text, start, end):
    assert _read(text, lang, AFTER) == (start, end)
