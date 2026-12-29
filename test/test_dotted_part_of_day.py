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
    # between two days the dot ends the clause
    ("en", "monday at 9 a.m. tuesday at 10 a.m.", [(9, 9), (10, 10)]),
    ("en", "Monday at 9 a.m. Tuesday at 10 a.m.", [(9, 9), (10, 10)]),
    ("en", "monday at 9 a.m. on tuesday at 10 a.m.", [(9, 9), (10, 10)]),
    ("en", "today at 1 p.m. tomorrow at 2 p.m.", [(4, 13), (5, 14)]),
    ("es", "el lunes a las 9 a. m. el martes a las 10 a. m.", [(9, 9), (10, 10)]),
    ("en", "call at 3 p.m. and 5 p.m.", [(4, 15), (4, 17)]),
])
def test_two_readings(lang, text, starts):
    assert [m.span.start_datetime for m in extract_timespans(text, lang, AT_NINE)] == [
        march(*start) for start in starts]


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "monday at 9 a.m. tuesday at 10 a.m.", (9, 9)),
    ("en", "monday 9 a.m. tuesday 10 a.m. wednesday 11 a.m.", (9, 9)),
    ("en", "today at 1 p.m. tomorrow at 2 p.m.", (4, 13)),
    ("es", "el lunes a las 9 a. m. el martes a las 10 a. m.", (9, 9)),
])
def test_the_first_of_two_days_keeps_its_hour(lang, text, hour):
    expected = march(*hour), march(*hour) + MINUTE
    assert ends(extract_timespan(text, lang, AT_NINE).span) == expected
    assert ends(extract_event(text, lang, AT_NINE).span) == expected


def test_a_month_word_with_no_number_opens_a_sentence():
    mentions = extract_timespans("call at 5 p.m. May I bring a friend?", "en", AT_NINE)
    assert mentions[0].span.start_datetime == march(4, 17)
    assert extract_timespans("call at 5 p.m. May 6", "en", AT_NINE)[0].span.start_datetime \
        == datetime(2026, 5, 6, 17)


def test_two_days_with_opening_hours():
    text = "Monday 9 a.m. to 5 p.m. Tuesday 10 a.m. to 4 p.m."
    assert [ends(m.span) for m in extract_timespans(text, "en", AT_NINE)] == [
        (march(9, 9), march(9, 17) + MINUTE), (march(10, 10), march(10, 16) + MINUTE)]


def test_the_words_of_the_mention():
    text = "dinner at 6 p.m. tomorrow with ana"
    mention, = extract_timespans(text, "en", AT_NINE)
    assert mention.text == "at 6 p.m. tomorrow"
    assert extract_timespan(text, "en", AT_NINE).remainder == "dinner with ana"
