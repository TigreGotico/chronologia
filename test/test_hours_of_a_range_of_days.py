"""A range of days with a range of hours: "monday to friday from 9 to 5".

The span is the whole days and the hours stay in the remainder.  The values are
worked out by hand from Sunday 22 November 2026: that Monday is the 23rd and
the Friday the 27th.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 11, 22, 9)
WEEK = (datetime(2026, 11, 23), datetime(2026, 11, 28))
JUNE = (datetime(2027, 6, 5), datetime(2027, 6, 10))


def _read(text, lang="en", anchor=ANCHOR):
    got = extract_timespan(text, lang, anchor)
    return (got.span.start_datetime, got.span.end_datetime), got.remainder


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,days,hours", [
    ("en", "monday to friday from 9 am to 5 pm", WEEK, "from 9 am to 5 pm"),
    ("en", "monday to friday from 9 to 5", WEEK, "from 9 to 5"),
    ("en", "monday to friday between 9 and 5", WEEK, "between 9 and 5"),
    ("en", "monday to friday, from 9 am to 5 pm", WEEK, "from 9 am to 5 pm"),
    ("en", "monday to friday from noon to 5 pm", WEEK, "from noon to 5 pm"),
    ("en", "open monday to friday from 9 to 5", WEEK, "open from 9 to 5"),
    ("en", "monday to friday next week from 9 to 5", WEEK, "from 9 to 5"),
    ("en", "monday to friday from 9 am to 5 pm, saturday from 10 am to 2 pm",
     WEEK, "from 9 am to 5 pm, saturday from 10 am to 2 pm"),
    ("en", "june 5 to june 9 from 9 am to 5 pm", JUNE, "from 9 am to 5 pm"),
    ("en", "from 5 to 9 june from 9 to 5", JUNE, "from 9 to 5"),
    ("en", "january to march from 9 am to 5 pm",
     (datetime(2027, 1, 1), datetime(2027, 4, 1)), "from 9 am to 5 pm"),
    ("es", "del 5 al 9 de junio de 9 a 17", JUNE, "de 9 a 17"),
    ("ca", "de dilluns a divendres de 9 a 17", WEEK, "de 9 a 17"),
    ("gl", "de luns a venres das 9 ás 17", WEEK, "das 9 ás 17"),
    ("pt", "de 5 a 9 de junho das 9 às 17", JUNE, "das 9 às 17"),
    ("it", "dal 5 al 9 giugno dalle 9 alle 17", JUNE, "dalle 9 alle 17"),
    ("de", "vom 5. bis 9. juni von 9 bis 17 uhr", JUNE, "von 9 bis 17 uhr"),
    ("de", "montag bis freitag zwischen 9 und 17 uhr", WEEK,
     "zwischen 9 und 17 uhr"),
    ("sv", "måndag till fredag från 9 till 17", WEEK, "från 9 till 17"),
    ("pl", "od poniedziałku do piątku od 9 do 17", WEEK, "od 9 do 17"),
    ("ru", "с понедельника по пятницу с 9 до 17", WEEK, "с 9 до 17"),
    ("ro", "luni până vineri de la 9 la 17", WEEK, "de la 9 la 17"),
])
def test_the_hours_stay_in_the_remainder(lang, text, days, hours, hour):
    assert _read(text, lang, ANCHOR.replace(hour=hour)) == (days, hours)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,days,count", [
    ("en", "monday to friday from 3 to 6 people", WEEK, "from 3 to 6 people"),
    ("en", "monday to friday between 3 and 6 people", WEEK,
     "between 3 and 6 people"),
    ("en", "monday to friday, from three to six people", WEEK,
     "from three to six people"),
    ("en", "monday to friday next week from 3 to 6 people", WEEK,
     "from 3 to 6 people"),
    ("en", "open monday to friday from 3 to 6 people, saturday closed", WEEK,
     "open from 3 to 6 people, saturday closed"),
    ("en", "june 5 to june 9 from 3 to 6 people", JUNE, "from 3 to 6 people"),
    ("en", "from 5 to 9 june from 10 to 12 people", JUNE,
     "from 10 to 12 people"),
    ("en", "january to march from 10 to 12 people",
     (datetime(2027, 1, 1), datetime(2027, 4, 1)), "from 10 to 12 people"),
    ("es", "de lunes a viernes de 2 a 4 personas", WEEK, "de 2 a 4 personas"),
    ("es", "del 5 al 9 de junio de 2 a 4 personas", JUNE,
     "de 2 a 4 personas"),
    ("pt", "de segunda a sexta de 2 a 4 pessoas", WEEK, "de 2 a 4 pessoas"),
    ("pt", "de 5 a 9 de junho de 2 a 4 pessoas", JUNE, "de 2 a 4 pessoas"),
    ("fr", "du lundi au vendredi de 2 à 4 personnes", WEEK,
     "de 2 à 4 personnes"),
    ("fr", "du 5 au 9 juin de 2 à 4 personnes", JUNE, "de 2 à 4 personnes"),
    ("de", "montag bis freitag zwischen 2 und 4 personen", WEEK,
     "zwischen 2 und 4 personen"),
    ("de", "vom 5. bis 9. juni von 2 bis 4 personen", JUNE,
     "von 2 bis 4 personen"),
    ("it", "dal lunedì al venerdì da 2 a 4 persone", WEEK, "da 2 a 4 persone"),
    ("it", "dal 5 al 9 giugno da 2 a 4 persone", JUNE, "da 2 a 4 persone"),
    ("sv", "måndag till fredag från 2 till 4 personer", WEEK,
     "från 2 till 4 personer"),
    ("oc", "del 5 al 9 de junh de 2 a 4 personas", JUNE, "de 2 a 4 personas"),
])
def test_a_count_behind_the_days_stays_in_the_remainder(lang, text, days, count,
                                                        hour):
    assert _read(text, lang, ANCHOR.replace(hour=hour)) == (days, count)


#: next week seen from Monday 1 June 2026
NEXT = (datetime(2026, 6, 8), datetime(2026, 6, 13))
JULY = (datetime(2026, 7, 1), datetime(2026, 8, 1))


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,days,rest", [
    ("en", "monday to friday from 3 to 6 people next week", NEXT,
     "from 3 to 6 people"),
    ("en", "open monday through friday between 3 and 6 people next week", NEXT,
     "open between 3 and 6 people"),
    ("es", "de lunes a viernes de 2 a 4 personas la próxima semana", NEXT,
     "de 2 a 4 personas"),
    ("fr", "du lundi au vendredi de 2 à 4 personnes la semaine prochaine",
     NEXT, "de 2 à 4 personnes"),
    ("de", "montag bis freitag von 2 bis 4 personen nächste woche", NEXT,
     "von 2 bis 4 personen"),
    ("sv", "måndag till fredag från 2 till 4 personer nästa vecka", NEXT,
     "från 2 till 4 personer"),
    # the days do not join these periods, so the period is the span
    ("en", "monday to friday from 3 to 6 people in may",
     (datetime(2027, 5, 1), datetime(2027, 6, 1)), "monday to friday 3 6 people"),
    ("en", "monday to friday from 3 to 6 people in july", JULY,
     "monday to friday 3 6 people"),
    ("sv", "måndag till fredag från 2 till 4 personer i juli", JULY,
     "måndag till fredag 2 4 personer i"),
    # the days before July stay as they are, with the month left over
    ("es", "de lunes a viernes de 2 a 4 personas en julio",
     (datetime(2026, 6, 1), datetime(2026, 6, 6)), "de 2 a 4 personas en julio"),
    ("en", "monday to friday from 3 to 6 people came last week",
     (datetime(2026, 5, 25), datetime(2026, 6, 1)),
     "monday to friday 3 6 people came"),
    ("en", "january to march from 10 to 12 people in 2028",
     (datetime(2028, 1, 1), datetime(2029, 1, 1)),
     "january to march 10 12 people"),
    ("en", "june 5 to june 9 from 3 to 6 people in 2028",
     (datetime(2028, 1, 1), datetime(2029, 1, 1)), "june 5 to june 9 3 6 people"),
    # another day or another range is no period of the days
    ("en", "monday to friday from 3 to 6 people, saturday from 9 to 11",
     (datetime(2026, 6, 1), datetime(2026, 6, 6)),
     "from 3 to 6 people, saturday from 9 to 11"),
    ("en", "monday to friday from 3 to 6 people and saturday",
     (datetime(2026, 6, 1), datetime(2026, 6, 6)),
     "from 3 to 6 people and saturday"),
])
def test_a_period_behind_the_count_is_kept(lang, text, days, rest, hour):
    assert _read(text, lang, datetime(2026, 6, 1, hour)) == (days, rest)


@pytest.mark.xfail(strict=True, reason="#2253")
def test_a_length_behind_the_count_is_the_week_of_the_days():
    assert _read("monday to friday from 3 to 6 people in two weeks", "en",
                 datetime(2026, 6, 1, 9))[0] == (
        datetime(2026, 6, 15), datetime(2026, 6, 20))


@pytest.mark.xfail(strict=True, reason="#2253")
def test_a_period_behind_a_comma_is_kept():
    assert _read("monday to friday, from 3 to 6 people, next week", "en",
                 datetime(2026, 6, 1, 9))[0] == NEXT


@pytest.mark.parametrize("text,start,end,rest", [
    # one clock ends the range
    ("from june 5 to june 9 at 9 am",
     datetime(2027, 6, 5), datetime(2027, 6, 9, 9, 1), ""),
    # one day has its hours
    ("monday from 9 to 5 and friday from 10 to 4",
     datetime(2026, 11, 23, 9), datetime(2026, 11, 23, 17, 1),
     "and friday from 10 to 4"),
    ("tuesday from 9 to 5",
     datetime(2026, 11, 24, 9), datetime(2026, 11, 24, 17, 1), ""),
])
def test_hours_of_one_day(text, start, end, rest):
    assert _read(text) == ((start, end), rest)


@pytest.mark.xfail(strict=True, reason="#2190")
@pytest.mark.parametrize("text,days,rest", [
    ("from 9 to 5 monday to friday", WEEK, "from 9 to 5"),
    ("this week from 9 to 5",
     (datetime(2026, 11, 16), datetime(2026, 11, 23)), "from 9 to 5"),
])
def test_days_that_are_no_range_before_the_hours(text, days, rest):
    assert _read(text) == (days, rest)


#: 5 to 30 June 2026, 1 to 30 June 2026
FIFTH = (datetime(2026, 6, 5), datetime(2026, 7, 1))
FIRST = (datetime(2026, 6, 1), datetime(2026, 7, 1))


@pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 2, 13, 4), datetime(2026, 6, 7, 13, 4)])
@pytest.mark.parametrize("lang,text,dates", [
    ("en", "monday to friday from 5 to 30 june", FIFTH),
    ("en", "monday to friday from 1 june to 30 june", FIRST),
    ("en", "monday to friday between 5 and 30 june", FIFTH),
    ("en", "monday to friday between 5 june and 30 june", FIFTH),
    ("en", "monday to friday from 2026-06-08 to 2026-07-10",
     (datetime(2026, 6, 8), datetime(2026, 7, 11))),
    ("en", "monday to friday from 6/8/2026 to 7/10/2026",
     (datetime(2026, 6, 8), datetime(2026, 7, 11))),
    ("en", "june to august from 2027 to 2030",
     (datetime(2027, 1, 1), datetime(2031, 1, 1))),
    ("da", "mandag til fredag fra 5. juni til 30. juni", FIFTH),
    ("sv", "måndag till fredag från 5 juni till 30 juni", FIFTH),
    ("nb", "mandag til fredag fra 5. juni til 30. juni", FIFTH),
    ("ro", "de luni până vineri de la 5 iunie la 30 iunie", FIFTH),
    ("pt", "aberto de segunda a sexta entre 1 e 30 de junho", FIRST),
])
def test_dates_behind_the_days_are_the_span(lang, text, dates, anchor):
    span = extract_timespan(text, lang, anchor).span
    assert (span.start_datetime, span.end_datetime) == dates


@pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 2, 13, 4), datetime(2026, 6, 7, 13, 4)])
@pytest.mark.parametrize("text,start,end", [
    ("the conference runs monday to friday from 9 am on june 15 to 5 pm on june 19",
     datetime(2026, 6, 15, 9), datetime(2026, 6, 19, 17, 1)),
    ("the fair is open monday to friday from 10 am june 22 to 6 pm june 26",
     datetime(2026, 6, 22, 10), datetime(2026, 6, 26, 18, 1)),
    ("closed monday to wednesday from 6 pm on june 15 to 8 am on june 17",
     datetime(2026, 6, 15, 18), datetime(2026, 6, 17, 8, 1)),
])
def test_clocks_with_their_own_dates_are_the_span(text, start, end, anchor):
    span = extract_timespan(text, "en", anchor).span
    assert (span.start_datetime, span.end_datetime) == (start, end)


def test_clocks_on_named_days_are_the_span():
    span = extract_timespan("monday to friday from 9 am tomorrow to 5 pm friday",
                            "en", datetime(2026, 6, 2, 13, 4)).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2026, 6, 3, 9), datetime(2026, 6, 5, 17, 1))
