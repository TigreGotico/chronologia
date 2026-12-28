"""A length of hours or minutes counts from the whole date behind it: the day,
its part of the day and its clock ("two hours before monday evening at 8").

The anchor is Tuesday 27 June 2017, so the next Monday is 3 July and the next
Friday is 30 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)


def _starts(lang, text, hour):
    """The minutes that extract_timespan and extract_timespans give."""
    anchor = datetime(2017, 6, 27, hour)
    one = extract_timespan(text, lang, anchor)
    mentions = extract_timespans(text, lang, anchor)
    for span in [one.span] + [m.span for m in mentions]:
        assert (span.end - span.start).total_seconds() == 60, span
    assert one.remainder == ""
    return [one.span.start_datetime], [m.span.start_datetime for m in mentions]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,month,day,hh,mm", [
    ("en", "two hours before monday evening at 8", 7, 3, 18, 0),
    ("en", "an hour before friday evening at 8", 6, 30, 19, 0),
    ("en", "half an hour before tomorrow evening at 7", 6, 28, 18, 30),
    ("en", "an hour before monday afternoon at 3", 7, 3, 14, 0),
    ("en", "30 minutes before friday morning at 9", 6, 30, 8, 30),
    ("en", "two hours before the 3rd of july in the evening at 8", 7, 3, 18, 0),
    ("en", "two hours before monday at 8 pm", 7, 3, 18, 0),
    ("en", "an hour after monday evening at 8", 7, 3, 21, 0),
    ("en", "an hour before monday night at 2", 7, 4, 1, 0),
    ("de", "zwei Stunden vor Montag Abend um 8", 7, 3, 18, 0),
    ("de", "eine Stunde vor morgen Nachmittag um 3", 6, 28, 14, 0),
    ("nl", "twee uur voor maandagavond om 8 uur", 7, 3, 18, 0),
    ("fr", "deux heures avant lundi soir à 8 heures", 7, 3, 18, 0),
    ("es", "dos horas antes del lunes por la noche a las 8", 7, 3, 18, 0),
    ("es", "una hora antes del lunes por la tarde a las 3", 7, 3, 14, 0),
    ("es", "una hora antes de mañana por la tarde a las 3", 6, 28, 14, 0),
    ("pt", "duas horas antes de segunda-feira à noite às 8", 7, 3, 18, 0),
    ("pt", "uma hora antes de amanhã à tarde às 3", 6, 28, 14, 0),
    ("it", "due ore prima di lunedì sera alle 8", 7, 3, 18, 0),
    ("it", "un'ora prima di domani pomeriggio alle 3", 6, 28, 14, 0),
    ("sv", "två timmar före måndag kväll klockan 8", 7, 3, 18, 0),
])
def test_length_from_the_clock_in_a_part_of_the_day(lang, text, month, day, hh,
                                                    mm, hour):
    expected = [datetime(2017, month, day, hh, mm)]
    assert _starts(lang, text, hour) == (expected, expected)


@pytest.mark.parametrize("hour", (9, 14))
@pytest.mark.parametrize("lang,text,hh,mm", [
    ("en", "an hour before tonight at 8", 19, 0),
    ("en", "30 minutes after tonight at 8", 20, 30),
    ("en", "an hour before this evening at 8", 19, 0),
    ("en", "an hour before 8 tonight", 19, 0),
    ("de", "eine Stunde vor heute Abend um 8", 19, 0),
    ("nl", "een uur voor vanavond om 8 uur", 19, 0),
    ("fr", "une heure avant ce soir à 8 heures", 19, 0),
    ("es", "una hora antes de esta noche a las 8", 19, 0),
    ("pt", "uma hora antes de hoje à noite às 8", 19, 0),
    ("it", "un'ora prima di stasera alle 8", 19, 0),
])
def test_length_from_a_clock_tonight(lang, text, hh, mm, hour):
    expected = [datetime(2017, 6, 27, hh, mm)]
    assert _starts(lang, text, hour) == (expected, expected)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,month,day,hh", [
    # the bands of docs/languages: the evening begins at 18:00, the Spanish
    # noche at 20:00 and the English morning at 06:00
    ("en", "two hours before monday evening", 7, 3, 16),
    ("en", "an hour before tomorrow morning", 6, 28, 5),
    ("en", "an hour before christmas evening", 12, 25, 17),
    ("de", "zwei Stunden vor Montag Abend", 7, 3, 16),
    ("nl", "twee uur voor maandagavond", 7, 3, 16),
    ("fr", "deux heures avant lundi soir", 7, 3, 16),
    ("es", "dos horas antes del lunes por la noche", 7, 3, 18),
    ("sv", "två timmar före måndag kväll", 7, 3, 16),
])
def test_length_before_a_part_of_the_day_with_no_clock(lang, text, month, day,
                                                       hh, hour):
    expected = [datetime(2017, month, day, hh)]
    assert _starts(lang, text, hour) == (expected, expected)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,start,end", [
    ("two days before friday evening at 8", (6, 28, 20, 0), (6, 28, 20, 1)),
    ("two days before friday evening", (6, 28, 18, 0), (6, 28, 21, 0)),
    ("monday evening at 8", (7, 3, 20, 0), (7, 3, 20, 1)),
])
def test_a_length_of_days_keeps_the_part_of_the_day(text, start, end, hour):
    anchor = datetime(2017, 6, 27, hour)
    expected = datetime(2017, *start), datetime(2017, *end)
    spans = [extract_timespan(text, "en", anchor).span] + [
        m.span for m in extract_timespans(text, "en", anchor)]
    assert [(s.start_datetime, s.end_datetime) for s in spans] == [expected] * 2


def test_the_next_date_keeps_its_own_clock():
    text = "remind me an hour before monday evening at 8 and on friday at 10"
    assert [m.span.start_datetime for m in extract_timespans(
        text, "en", datetime(2017, 6, 27, 9))] == [
            datetime(2017, 7, 3, 19), datetime(2017, 6, 30, 10)]


def test_the_part_of_the_day_behind_a_comma_is_another_one():
    text = "the store opens an hour before monday, evening shows start at 8"
    got = extract_timespans(text, "en", datetime(2017, 6, 27, 9))
    assert got[0].span.start_datetime.date() == datetime(2017, 7, 2).date()
