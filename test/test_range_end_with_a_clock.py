"""The end of a range that names a date and a clock ("from may 3 to june 5 at 18:00").

Expected values are counted by hand from the anchor of each test.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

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
    # the article is a word of its own, or the hour has its own word
    ("es", "de las 9 del 5 de junio a las 11", _june(5, 9), _june(5, 11, 1)),
    ("ca", "de les 9 del 5 de juny a les 11", _june(5, 9), _june(5, 11, 1)),
    ("de", "von 9 uhr am 5. juni bis 11 uhr", _june(5, 9), _june(5, 11, 1)),
    ("nl", "van 9 uur op 5 juni tot 11 uur", _june(5, 9), _june(5, 11, 1)),
    ("en", "from 9am on june 5 to 11am", _june(5, 9), _june(5, 11, 1)),
    ("fr", "de 9h le 5 juin à 11h", _june(5, 9), _june(5, 11, 1)),
    ("fr", "de 9h à 11h le 5 juin", _june(5, 9), _june(5, 11, 1)),
    ("fr", "de 9h30 à 11h30 le 5 juin", _june(5, 9, 30), _june(5, 11, 31)),
])
def test_a_date_beside_either_clock_of_a_range(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("lang,text,hour,minute", [
    ("fr", "à 11h le 5 juin", 11, 0),
    ("fr", "réunion à 11h30 le 5 juin", 11, 30),
    ("fr", "à 9 heures et quart le 5 juin", 9, 15),
    ("it", "alle 9 e mezza il 5 giugno", 9, 30),
])
def test_the_article_after_a_clock_opens_the_date(lang, text, hour, minute):
    assert _read(text, lang) == (_june(5, hour, minute), _june(5, hour, minute + 1))


def test_the_short_form_before_a_day_is_no_hour():
    assert _read("consegna dall'8 giugno", "it") == (_june(8, 0), _june(9, 0))


@pytest.mark.parametrize("lang,text,remainder", [
    ("it", "visite dalle 10 alle 12 e concerto il 5 giugno alle 9:30",
     "visite e concerto il 5 giugno alle 9:30"),
    ("it", "visite dalle 10 alle 12 e concerto il 5 giugno alle 21",
     "visite e concerto il 5 giugno alle 21"),
    ("it", "visite dalle dieci alle dodici e concerto venerdì",
     "visite e concerto venerdì"),
    ("en", "visits from 10am to 12pm and a concert on june 5 at 9pm",
     "visits and a concert on june 5 at 9pm"),
    ("en", "between 10 and 12 and a concert on june 5 at 9pm",
     "and a concert on june 5 at 9pm"),
    ("es", "visitas de las 10 a las 12 y concierto el 5 de junio a las 21",
     "visitas y concierto el 5 de junio a las 21"),
    ("ca", "visites de les 10 a les 12 i concert el 5 de juny a les 21",
     "visites i concert el 5 de juny a les 21"),
    ("fr", "de 10h à 12h et concert le 5 juin à 21h", "et concert le 5 juin à 21h"),
    ("de", "führungen von 10 bis 12 uhr und konzert am 5. juni um 21 uhr",
     "führungen und konzert am 5. juni um 21 uhr"),
    ("pt", "visitas das 10 às 12 e concerto a 5 de junho às 21",
     "visitas e concerto a 5 de junho às 21"),
])
def test_a_clock_range_ends_before_an_event_with_its_own_day(lang, text, remainder):
    got = extract_timespan(text, lang, INSIDE)
    assert (got.span.start_datetime, got.span.end_datetime) == (
        _june(1, 10), _june(1, 12, 1))
    assert got.remainder == remainder


@pytest.mark.parametrize("lang,text,end", [
    ("it", "visite dalle 10 alle 12 e mezza del 5 giugno", _june(5, 12, 31)),
    ("it", "visite dalle 10 alle 12 del 5 giugno", _june(5, 12, 1)),
])
def test_the_rest_of_a_clock_after_a_conjunction_stays_in_the_range(lang, text, end):
    assert _read(text, lang) == (_june(5, 10), end)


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
