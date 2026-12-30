"""The last dot of "p.m." belongs to the word and ends no sentence.

An end that is a minute lasts until the next minute."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

# Wednesday
AT_NINE = datetime(2026, 3, 4, 9)
MINUTE = timedelta(minutes=1)


def march(*start):
    return datetime(2026, 3, *start)


def ends(span):
    return span.start_datetime, span.end_datetime


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "from 9 a.m. to 5 p.m.", (4, 9), (4, 17)),
    ("en", "between 11 a.m. and 1 p.m.", (4, 11), (4, 13)),
    ("en", "from 10 p.m. to 2 a.m.", (4, 22), (5, 2)),
    ("en", "6 p.m. - 8 p.m.", (4, 18), (4, 20)),
    ("en", "friday from 9 a.m. to 5 p.m.", (6, 9), (6, 17)),
    ("en", "from 9 a.m. to 5 p.m. on friday", (6, 9), (6, 17)),
    ("en", "9 a.m. to 5 p.m. tomorrow", (5, 9), (5, 17)),
    ("en", "from 6:30 to 8 p.m. on friday", (6, 18, 30), (6, 20)),
    ("en", "at 6 p.m. tomorrow", (5, 18), (5, 18)),
    ("en", "at 6 P.M. tomorrow", (5, 18), (5, 18)),
    ("en", "at 6 p.m. Friday", (6, 18), (6, 18)),
    ("en", "at 6 p.m. in two days", (6, 18), (6, 18)),
    ("en", "i left at 6 p.m. yesterday", (3, 18), (3, 18)),
    ("es", "de 9 a. m. a 5 p. m.", (4, 9), (4, 17)),
    ("es", "el viernes de 9 a. m. a 5 p. m.", (6, 9), (6, 17)),
    ("es", "a las 6 p.m. mañana", (5, 18), (5, 18)),
    ("en", "from monday at 9 a.m. to friday at 5 p.m.", (9, 9), (13, 17)),
    ("en", "from 6 p.m. friday to 9 a.m. monday", (6, 18), (9, 9)),
    ("en", "from 9 a.m. monday until 5 p.m. friday", (9, 9), (13, 17)),
    ("en", "friday 6 p.m. - 8 p.m.", (6, 18), (6, 20)),
    ("en", "from tonight at 10 p.m. to tomorrow at 6 a.m.", (4, 22), (5, 6)),
    ("es", "de 6 p. m. el viernes a 9 a. m. el lunes", (6, 18), (9, 9)),
    ("es", "del lunes a las 9 a. m. al viernes a las 5 p. m.", (9, 9), (13, 17)),
    ("el", "από τις 6 μ.μ. την παρασκευή έως τις 9 π.μ. τη δευτέρα", (6, 18), (9, 9)),
    ("el", "από τις 9 π.μ. έως τις 5 μ.μ.", (4, 9), (4, 17)),
    ("el", "στις 6 μ.μ. αύριο", (5, 18), (5, 18)),
    ("ga", "ag a 6 i.n. amárach", (5, 18), (5, 18)),
    ("et", "kell 6 p.l. homme", (5, 18), (5, 18)),
    ("is", "klukkan 6 e.h. á morgun", (5, 18), (5, 18)),
])
def test_one_reading(lang, text, start, end):
    expected = march(*start), march(*end) + MINUTE
    assert [ends(m.span) for m in extract_timespans(text, lang, AT_NINE)] == [expected]
    assert ends(extract_timespan(text, lang, AT_NINE).span) == expected
    assert ends(extract_event(text, lang, AT_NINE).span) == expected


@pytest.mark.parametrize("lang, text, starts", [
    # a capital letter behind the dot opens a sentence
    ("en", "meet me at 6 p.m. Tomorrow we leave", [(4, 18), (5, 0)]),
    ("en", "we meet at 6 p.m. Then on friday we leave", [(4, 18), (6, 0)]),
    ("es", "cierra a las 5 p. m. El viernes abre a las 9 a. m.", [(4, 17), (6, 9)]),
    ("en", "monday at 9 a.m., tuesday at 10 a.m.", [(9, 9), (10, 10)]),
    ("en", "call at 3 p.m. and 5 p.m.", [(4, 15), (4, 17)]),
    # each clock has its day behind it
    ("en", "set an alarm for 6 a.m. tomorrow and 7 a.m. friday", [(5, 6), (6, 7)]),
    ("en", "wake me at 7 a.m. monday and at 8 a.m. tuesday", [(9, 7), (10, 8)]),
    ("en", "6 a.m. tomorrow 7 a.m. friday 8 a.m. sunday", [(5, 6), (6, 7), (8, 8)]),
    ("es", "pon una alarma a las 7 a. m. mañana y a las 8 a. m. el viernes",
     [(5, 7), (6, 8)]),
    ("el", "στις 6 π.μ. αύριο και στις 7 π.μ. την παρασκευή", [(5, 6), (6, 7)]),
    ("et", "kell 6 e.l. homme ja kell 7 e.l. reedel", [(5, 6), (6, 7)]),
    ("is", "klukkan 6 f.h. á morgun og klukkan 7 f.h. á föstudag", [(5, 6), (6, 7)]),
    ("ga", "ag a 6 r.n. amárach agus ag a 7 r.n. dé haoine", [(5, 6), (6, 7)]),
    # the first of two days keeps its hour
    ("en", "on monday, at 9 a.m. tuesday at 10 a.m.", [(9, 9), (10, 10)]),
    ("en", "tonight at 9 p.m. tomorrow at 8 a.m.", [(4, 21), (5, 8)]),
    ("en", "tonight at 9 p.m. friday at 8 a.m.", [(4, 21), (6, 8)]),
    ("en", "this evening at 9 p.m. tomorrow at 8 a.m.", [(4, 21), (5, 8)]),
    ("es", "esta noche a las 9 p. m. mañana a las 8 a. m.", [(4, 21), (5, 8)]),
    ("es", "esta tarde a las 5 p. m. mañana a las 8 a. m.", [(4, 17), (5, 8)]),
    ("is", "í kvöld klukkan 9 e.h. á morgun klukkan 8 f.h.", [(4, 21), (5, 8)]),
    ("ga", "dé luain ag a 9 r.n. dé máirt ag a 10 r.n.", [(9, 9), (10, 10)]),
    # one day in front, one behind
    ("en", "wake me tomorrow at 6 a.m. and at 7 a.m. friday", [(5, 6), (6, 7)]),
    ("en", "on the 5th at 9 a.m. and on the 6th at 10 a.m.", [(5, 9), (6, 10)]),
    ("en", "today at 6 p.m. and at 9 a.m. tomorrow", [(4, 18), (5, 9)]),
    ("en", "on friday, dinner at 6 p.m. and gym at 7 p.m. saturday", [(6, 18), (7, 19)]),
    ("ga", "dé luain ag a 9 r.n. agus dé máirt ag a 10 r.n.", [(9, 9), (10, 10)]),
])
def test_two_readings(lang, text, starts):
    assert [m.span.start_datetime for m in extract_timespans(text, lang, AT_NINE)] == [
        march(*start) for start in starts]


JUNE_7, JUNE_8 = datetime(2026, 6, 7, 9), datetime(2026, 6, 8, 10)


@pytest.mark.parametrize("lang, text, first, second", [
    ("en", "monday at 9 a.m. tuesday at 10 a.m.", march(9, 9), march(10, 10)),
    ("en", "Monday at 9 a.m. Tuesday at 10 a.m.", march(9, 9), march(10, 10)),
    ("en", "monday at 9 a.m. on tuesday at 10 a.m.", march(9, 9), march(10, 10)),
    ("en", "monday at 9 a.m. june 8 at 10 a.m.", march(9, 9), JUNE_8),
    ("en", "june 7 at 9 a.m. june 8 at 10 a.m.", JUNE_7, JUNE_8),
    ("en", "June 7 at 9 a.m. June 8 at 10 a.m.", JUNE_7, JUNE_8),
    ("en", "7 june at 9 a.m. 8 june at 10 a.m.", JUNE_7, JUNE_8),
    ("en", "june 7th at 9 a.m. june 8th at 10 a.m.", JUNE_7, JUNE_8),
    ("en", "june 7 2026 at 9 a.m. june 8 2026 at 10 a.m.", JUNE_7, JUNE_8),
    ("en", "tomorrow at 9 a.m. june 8 at 10 a.m.", march(5, 9), JUNE_8),
    ("en", "friday at 9 a.m. next monday at 10 a.m.", march(6, 9), march(9, 10)),
    ("en", "this friday at 9 a.m. next monday at 10 a.m.", march(6, 9), march(9, 10)),
    ("en", "today at 1 p.m. tomorrow at 2 p.m.", march(4, 13), march(5, 14)),
    ("en", "today at 1 p.m. the day after tomorrow at 2 p.m.", march(4, 13), march(6, 14)),
    ("en", "christmas at 9 a.m. new year's day at 10 a.m.",
     datetime(2026, 12, 25, 9), datetime(2027, 1, 1, 10)),
    ("es", "el lunes a las 9 a. m. el martes a las 10 a. m.", march(9, 9), march(10, 10)),
    ("es", "el lunes a las 9 a. m. el próximo martes a las 10 a. m.",
     march(9, 9), march(10, 10)),
    ("es", "el 5 de marzo a las 9 a. m. el 6 de marzo a las 10 a. m.",
     march(5, 9), march(6, 10)),
    ("el", "τη δευτέρα στις 9 π.μ. την τρίτη στις 10 π.μ.", march(9, 9), march(10, 10)),
    ("el", "στις 5 μαρτίου στις 9 π.μ. στις 6 μαρτίου στις 10 π.μ.",
     march(5, 9), march(6, 10)),
    ("et", "esmaspäeval kell 9 e.l. järgmisel reedel kell 10 e.l.",
     march(9, 9), march(6, 10)),
    ("et", "7. juunil kell 9 e.l. 8. juunil kell 10 e.l.", JUNE_7, JUNE_8),
    ("is", "á mánudag klukkan 9 f.h. á þriðjudag klukkan 10 f.h.", march(9, 9), march(10, 10)),
    ("is", "í dag klukkan 1 e.h. á morgun klukkan 2 e.h.", march(4, 13), march(5, 14)),
])
def test_the_first_of_two_days_keeps_its_hour(lang, text, first, second):
    assert [m.span.start_datetime for m in extract_timespans(text, lang, AT_NINE)] == [
        first, second]
    assert ends(extract_timespan(text, lang, AT_NINE).span) == (first, first + MINUTE)
    assert ends(extract_event(text, lang, AT_NINE).span) == (first, first + MINUTE)


def test_a_month_word_with_no_number_opens_a_sentence():
    mentions = extract_timespans("call at 5 p.m. May I bring a friend?", "en", AT_NINE)
    assert mentions[0].span.start_datetime == march(4, 17)
    assert extract_timespans("call at 5 p.m. May 6", "en", AT_NINE)[0].span.start_datetime \
        == datetime(2026, 5, 6, 17)


@pytest.mark.parametrize("text", [
    "Monday 9 a.m. to 5 p.m. Tuesday 10 a.m. to 4 p.m.",
    "monday 9 a.m. - 5 p.m. tuesday 10 a.m. - 4 p.m.",
    "monday 9 a.m. to 5 p.m. and tuesday 10 a.m. to 4 p.m.",
])
def test_two_days_with_opening_hours(text):
    assert [ends(m.span) for m in extract_timespans(text, "en", AT_NINE)] == [
        (march(9, 9), march(9, 17) + MINUTE), (march(10, 10), march(10, 16) + MINUTE)]


def test_an_unspaced_dash_keeps_the_days_apart():
    text = "monday 9 a.m.-5 p.m. tuesday 10 a.m.-4 p.m."
    starts = [m.span.start_datetime for m in extract_timespans(text, "en", AT_NINE)]
    assert march(9, 9) in starts and march(10, 10) in starts
    assert extract_timespan(text, "en", AT_NINE).span.start_datetime == march(9, 9)


def test_the_words_of_the_mention():
    text = "dinner at 6 p.m. tomorrow with ana"
    mention, = extract_timespans(text, "en", AT_NINE)
    assert mention.text == "at 6 p.m. tomorrow"
    assert extract_timespan(text, "en", AT_NINE).remainder == "dinner with ana"
