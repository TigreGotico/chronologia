"""extract_timespans reads a count of named days, as extract_timespan does.

The days are counted from Monday 2026-06-01: the Fridays after it are 5, 12 and
19 June, its own weekend is 6 and 7 June, and the Mondays before it are 25 and
18 May.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans


def d(month, day, hour=0, minute=0):
    return datetime(2026, month, day, hour, minute)


def spans(found):
    return [(m.span.start.datetime(), m.span.end.datetime()) for m in found]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,first,last", [
    ("en", "3 fridays from now", d(6, 19), d(6, 20)),
    ("en", "we leave three fridays from now", d(6, 19), d(6, 20)),
    ("en", "2 mondays ago", d(5, 18), d(5, 19)),
    ("en", "the friday after next", d(6, 12), d(6, 13)),
    ("en", "the weekend after next", d(6, 20), d(6, 22)),
    ("en", "two weekends ago we met", d(5, 23), d(5, 25)),
    ("es", "3 viernes a partir de ahora", d(6, 19), d(6, 20)),
    ("es", "el fin de semana después del próximo", d(6, 20), d(6, 22)),
    ("en", "3 fridays from now at 5 pm", d(6, 19, 17), d(6, 19, 17, 1)),
])
def test_a_count_of_days_is_one_mention(lang, text, first, last, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert spans(extract_timespans(text, lang, anchor)) == [(first, last)]
    assert spans([extract_timespan(text, lang, anchor)]) == [(first, last)]


@pytest.mark.parametrize("text,days", [
    ("3 fridays from now and 2 mondays ago", [d(6, 19), d(5, 18)]),
    ("the weekend after next or 3 fridays from now", [d(6, 20), d(6, 19)]),
    ("tomorrow, 3 fridays from now and at christmas",
     [d(6, 2), d(6, 19), d(12, 25)]),
])
def test_each_count_of_a_list(text, days):
    found = extract_timespans(text, "en", datetime(2026, 6, 1, 9))
    assert [first for first, _last in spans(found)] == days


def test_the_mention_holds_the_words_of_the_count():
    found, = extract_timespans("we leave 3 fridays from now, early", "en",
                               datetime(2026, 6, 1, 9))
    assert found.text == "3 fridays from now"


@pytest.mark.parametrize("text", [
    "2 fridays", "not 3 fridays from now", "999999 fridays from now"])
def test_no_count_from_now(text):
    assert d(6, 19) not in [first for first, _last in spans(
        extract_timespans(text, "en", datetime(2026, 6, 1, 9)))]


def test_a_long_list_of_counts():
    found = extract_timespans("3 fridays from now, 2 mondays from now, " * 150,
                              "en", datetime(2026, 6, 1, 9))
    assert spans(found) == [(d(6, 19), d(6, 20)), (d(6, 15), d(6, 16))] * 150


@pytest.mark.parametrize("text, day", [
    ("tomorrow, tomorrow", 2),
    ("tomorrow, tomorrow, tomorrow", 2),
    ("friday, friday, friday, friday", 5),
])
def test_one_day_said_many_times_is_one_mention(text, day):
    now = datetime(2026, 6, 1, 9)
    assert spans(extract_timespans(text, "en", now)) == [(d(6, day), d(6, day + 1))]
    one = extract_timespan(text, "en", now)
    assert (one.span.start_datetime, one.remainder) == (datetime(2026, 6, day), "")


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,day", [
    ("en", "see you friday after 5", 5),
    ("en", "dinner on saturday after 8", 6),
    ("en", "friday after 10 minutes", 5),
    ("pt", "sexta-feira depois das 18 horas", 5),
    ("it", "venerdì dopo le 17", 5),
    ("fr", "vendredi après 5", 5),
    ("ro", "vineri după 17", 5),
    ("pl", "w piątek po 18 zadzwoń", 5),
])
def test_an_hour_behind_after_moves_no_day(lang, text, day, hour):
    """A bare 5 behind "after" is an hour, in both functions."""
    anchor, span = datetime(2026, 6, 1, hour), (d(6, day), d(6, day + 1))
    assert span in spans(extract_timespans(text, lang, anchor))
    assert spans([extract_timespan(text, lang, anchor)]) == [span]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,end_of_phrase,skipped", [
    ("en", "the weekend after next monday", d(6, 8), d(6, 20)),
    ("en", "the weekend after next week", d(6, 8), d(6, 20)),
    ("en", "the weekend after next month", d(7, 1), d(6, 20)),
    ("en", "the weekend after next friday we travel", d(6, 5), d(6, 20)),
    ("en", "friday after next month", d(7, 1), d(6, 12)),
    ("en", "the friday after next week", d(6, 8), d(6, 12)),
    ("en", "june 3, fridays from now on", d(6, 3), d(6, 19)),
    ("en", "the weekend after next june 5", d(6, 5), d(6, 20)),
    ("en", "the weekend after next june we travel", datetime(2027, 6, 1), d(6, 20)),
    ("en", "the weekend before last week", d(5, 25), d(5, 23)),
    ("en", "the weekend before last june", datetime(2025, 6, 1), d(5, 23)),
    ("de", "das wochenende nach dem nächsten montag", d(6, 8), d(6, 20)),
    ("fr", "le week-end après le prochain lundi", d(6, 8), d(6, 20)),
    ("es", "el fin de semana después del próximo lunes", d(6, 8), d(6, 20)),
    ("es", "el viernes después de la próxima semana", d(6, 8), d(6, 12)),
])
def test_next_belongs_to_the_word_behind_it(
        lang, text, end_of_phrase, skipped, hour):
    anchor = datetime(2026, 6, 1, hour)
    starts = [first for first, _last in
              spans(extract_timespans(text, lang, anchor))]
    assert end_of_phrase in starts
    assert skipped not in starts


@pytest.mark.parametrize("hour", [9, 14, 22])
def test_a_count_stops_at_a_comma(hour):
    one = extract_timespan("june 3, fridays from now on", "en",
                           datetime(2026, 6, 1, hour))
    assert spans([one]) == [(d(6, 3), d(6, 4))]


@pytest.mark.parametrize("hour", [9, 14, 22])
def test_a_match_does_not_cross_the_end_of_a_count(hour):
    """No "next monday" over the comma."""
    mentions = extract_timespans("the friday after next, monday is off", "en",
                                 datetime(2026, 6, 1, hour))
    assert [first for first, _last in spans(mentions)] == [d(6, 12), d(6, 1)]


@pytest.mark.parametrize("hour", [9, 14, 22])
def test_next_in_front_of_a_verb_that_is_a_month(hour):
    text, anchor = "friday after next may work for me", datetime(2026, 6, 1, hour)
    assert spans([extract_timespan(text, "en", anchor)]) \
        == spans(extract_timespans(text, "en", anchor)) \
        == [(d(6, 12), d(6, 13))]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,day", [
    ("en", "the weekend after next week", d(6, 20)),
    ("en", "the weekend after next weekend", d(6, 20)),
    ("en", "the weekend before last week", d(5, 23)),
    ("en", "the weekend before last weekend", d(5, 23)),
    ("en", "the weekend before last monday", d(5, 23)),
    ("en", "the weekend before last friday", d(5, 23)),
    ("de", "das wochenende nach der nächsten woche", d(6, 20)),
    ("de", "das wochenende vor letzter woche", d(5, 23)),
    ("es", "el fin de semana después de la próxima semana", d(6, 20)),
    ("pt", "o fim de semana depois da próxima semana", d(6, 20)),
    ("it", "il weekend dopo la prossima settimana", d(6, 20)),
])
def test_the_single_reading_counts_from_the_week(lang, text, day, hour):
    one = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert spans([one]) == [(day, day + timedelta(days=2))]


@pytest.mark.parametrize("anchor", [datetime(2026, 6, 6, 9), datetime(2026, 6, 7, 9)])
def test_the_friday_after_next_week_said_on_a_weekend(anchor):
    one = extract_timespan("the friday after next week", "en", anchor)
    assert spans([one]) == [(d(6, 19), d(6, 20))]
