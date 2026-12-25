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
