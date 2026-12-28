"""Behind a range word "9 to 11" is a range, and no nine minutes to eleven.

Expected values are counted by hand from Monday 1 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("text,start,end,remainder", [
    ("from 9 to 11 on june 5", _june(5), _june(6), "from 9 to 11"),
    ("from 9 to 11 on june 5 and june 6", _june(5), _june(6),
     "from 9 to 11 and june 6"),
    ("from 9 to 5 on the 14th", _june(14), _june(15), "from 9 to 5"),
    ("from monday to friday from 9 to 18", _june(1), _june(6), "from 9 to 18"),
    ("from monday to friday from 9 to 5", _june(1), _june(6), "from 9 to 5"),
])
def test_a_range_beside_its_day_is_no_clock(text, start, end, remainder):
    # the hours on that day are #1962
    assert _read(text, "en") == (start, end, remainder)


@pytest.mark.parametrize("lang,text", [
    ("en", "open from ten to nine every day"),
    ("ga", "ó 9 go dtí 5"),
])
def test_a_range_with_no_reading_is_no_clock(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,day", [
    ("cs", "od 9 do 11 5. června", _june(5)),
    ("hr", "od 9 do 11 5. lipnja", _june(5)),
])
@pytest.mark.xfail(strict=True, reason="#2157")
def test_a_range_before_its_date_starts_at_its_first_hour(lang, text, day):
    assert _read(text, lang)[0] in (day, day + timedelta(hours=9))


@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "friday from 9 to 5", _june(5, 9), _june(5, 17, 1)),
    ("en", "from 9 to 5 on friday", _june(5, 9), _june(5, 17, 1)),
    ("en", "open from 9 to 18", _june(1, 9), _june(1, 18, 1)),
    ("en", "from 1 to 5 december", datetime(2026, 12, 1), datetime(2026, 12, 6)),
    ("cs", "od 9 do 5", _june(1, 9), _june(1, 17, 1)),
    ("hr", "u petak od 9 do 5", _june(5, 9), _june(5, 17, 1)),
    ("sr", "отворено од 9 до 18", _june(1, 9), _june(1, 18, 1)),
])
def test_a_range_of_hours_stays(lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("en", "ten to nine", _june(1, 8, 50)),
    ("en", "it is 10 to 9", _june(1, 8, 50)),
    ("en", "the train from london at 5 to 9", _june(1, 8, 55)),
    ("en", "quarter to 5", _june(1, 4, 45)),
    ("en", "meeting from quarter to 9", _june(1, 8, 45)),
    ("en", "open from twenty to nine", _june(1, 8, 40)),
    ("en", "breakfast from twenty-five to eight", _june(1, 7, 35)),
    ("en", "meeting from twenty-five to nine tomorrow", _june(2, 8, 35)),
    ("ga", "deich go dtí a naoi", _june(1, 8, 50)),
    ("hr", "deset do devet", _june(1, 8, 50)),
])
def test_a_clock_with_no_range_word_before_its_minutes_stays(lang, text, start):
    assert _read(text, lang)[:2] == (start, start + timedelta(minutes=1))


@pytest.mark.parametrize("lang,text,start,end,remainder", [
    ("en", "friday from 9 to 18 and saturday from 10 to 13",
     _june(5, 9), _june(5, 18, 1), "and saturday from 10 to 13"),
    ("en", "tomorrow from 14:00 to 16:00 friday from 9 to 11",
     _june(2, 14), _june(2, 16, 1), "friday from 9 to 11"),
    ("en", "tomorrow from two to four friday from nine to eleven",
     _june(2, 2), _june(2, 4, 1), "friday from nine to eleven"),
    ("en", "monday from 9 to 11, tuesday from 2 to 4",
     _june(1, 9), _june(1, 11, 1), "tuesday from 2 to 4"),
    ("en", "monday from 9 to 11. tuesday from 2 to 4",
     _june(1, 9), _june(1, 11, 1), "tuesday from 2 to 4"),
    ("es", "de 9 a 11 de la mañana. mañana de 3 a 5",
     _june(1, 9), _june(1, 11, 1), "mañana de 3 a 5"),
    ("hr", "sutra od 14:00 do 16:00 petak od 9 do 11",
     _june(2, 14), _june(2, 16, 1), "petak od 9 do 11"),
    ("de", "morgen von 14:00 bis 16:00 freitag von 9 bis 11",
     _june(2, 14), _june(2, 16, 1), "freitag von 9 bis 11"),
    ("nl", "morgen van 14:00 tot 16:00 vrijdag van 9 tot 11",
     _june(2, 14), _june(2, 16, 1), "vrijdag van 9 tot 11"),
    ("es", "mañana de 14:00 a 16:00 viernes de 9 a 11",
     _june(2, 14), _june(2, 16, 1), "viernes de 9 a 11"),
    ("en", "monday from 14:00 to 16:00, tuesday, from 9 to 11",
     _june(1, 14), _june(1, 16, 1), "tuesday, from 9 to 11"),
])
def test_a_day_before_a_second_range_belongs_to_that_range(
        lang, text, start, end, remainder):
    assert _read(text, lang) == (start, end, remainder)


@pytest.mark.parametrize("lang,text,start,end,remainder", [
    ("en", "from 14:00 to 16:00 tomorrow from 9 to 11",
     _june(2, 14), _june(2, 16, 1), "from 9 to 11"),
    ("de", "von 14:00 bis 16:00 morgen von 9 bis 11",
     _june(2, 14), _june(2, 16, 1), "von 9 bis 11"),
    ("en", "from 9 to 5 on friday, from 10 to 4 on saturday",
     _june(5), _june(6), "from 9 to 5 from 10 to 4 on saturday"),
    ("es", "de 9 a 11 el lunes, de 2 a 4 el martes",
     _june(1), _june(2), "de 9 a 11 de 2 a 4 el martes"),
    ("pt", "de 9 a 11 na segunda, de 2 a 4 na terça",
     _june(1), _june(2), "de 9 a 11 de 2 a 4 na terça"),
    ("es", "reserva de 9 a 11 el viernes de 2 a 4 personas",
     _june(5), _june(6), "reserva de 9 a 11 de 2 a 4 personas"),
])
def test_a_day_between_two_ranges_dates_the_first(
        lang, text, start, end, remainder):
    # it can belong to either range when the first has no day of its own
    assert _read(text, lang) == (start, end, remainder)


@pytest.mark.parametrize("lang,text,start,end,remainder", [
    ("es", "de 9 a 11 de la mañana, de 3 a 5 de la tarde",
     _june(1, 9), _june(1, 11, 1), "de 3 a 5 de la tarde"),
    ("es", "el martes de 9 a 11 de la mañana, de 3 a 5 de la tarde",
     _june(2, 9), _june(2, 11, 1), "de 3 a 5 de la tarde"),
    ("gl", "de 9 a 11 da mañá, de 3 a 5 da tarde",
     _june(1, 9), _june(1, 11, 1), "de 3 a 5 da tarde"),
    ("es", "de 9 a 11 de la mañana de 2 a 4 personas",
     _june(1, 9), _june(1, 11, 1), "de 2 a 4 personas"),
])
def test_the_morning_of_a_range_is_no_tomorrow(lang, text, start, end, remainder):
    assert _read(text, lang) == (start, end, remainder)


@pytest.mark.parametrize("lang,text,start,end", [
    # the day is the end of a range of days
    ("en", "from june 5 to june 6 from 9 to 5", _june(5), _june(7)),
    # no second range follows
    ("en", "from 14:00 to 16:00 on friday from the office",
     _june(5, 14), _june(5, 16, 1)),
    ("es", "de 9:00 a 11:00 el viernes de Madrid a Lisboa",
     _june(5, 9), _june(5, 11, 1)),
    ("es", "de 9:00 a 11:00 el viernes de 2 personas",
     _june(5, 9), _june(5, 11, 1)),
])
def test_a_day_with_no_second_range_dates_the_first(lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    # a date before the first range, but not directly before it
    ("en", "friday the meeting is from 9 to 11, saturday from 2 to 4",
     _june(5), _june(6)),
    ("en", "friday with ana from 9 to 11, saturday from 2 to 4",
     _june(5), _june(6)),
    ("en", "tuesday and wednesday from 9 to 11, friday from 2 to 4",
     _june(2), _june(3)),
    ("en", "tuesday to friday from 9 to 5, saturday from 10 to 2",
     _june(2), _june(6)),
    ("it", "martedì a venerdì dalle 9 alle 17, sabato dalle 10 alle 14",
     _june(2), _june(3)),
    # a clause mark on both sides of the day
    ("es", "reunión de 9 a 11, el viernes, de 2 a 4 personas",
     _june(5), _june(6)),
    ("pt", "reunião de 9 a 11, na sexta, de 2 a 4 pessoas",
     _june(5), _june(6)),
    ("de", "reservierung von 9 bis 11, am freitag, von 2 bis 4 personen",
     _june(5), _june(6)),
])
def test_a_clause_mark_does_not_drop_the_day_of_the_first_range(
        lang, text, start, end):
    assert _read(text, lang)[:2] == (start, end)


@pytest.mark.parametrize("text,start,end", [
    ("from 14:00 to 16:00, friday from 9 to 11", _june(1, 14), _june(1, 16, 1)),
    ("from 14:00 to 16:00. friday from 9 to 11", _june(1, 14), _june(1, 16, 1)),
])
def test_a_clause_mark_gives_the_day_to_the_second_range(text, start, end):
    assert _read(text, "en")[:2] == (start, end)
