"""A range whose end stands beside two days keeps the first of them: "from 7 to
9 pm on friday and saturday".

Expected values are counted by hand from Tuesday 2 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


FRIDAY_EVENING = _june(5, 19), _june(5, 21, 1)
TO_WEDNESDAY_AT_9 = _june(8), _june(10, 9, 1)


def _spans(got):
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,span,rest", [
    ("en", "from 7 to 9 pm on friday and saturday", FRIDAY_EVENING, "and saturday"),
    ("en", "from 7 pm to 9 pm on friday or saturday", FRIDAY_EVENING, "or saturday"),
    ("en", "from 7 to 9 pm on friday june 5 and june 6", FRIDAY_EVENING, "and june 6"),
    ("en", "from 19:00 to 21:00 on friday, saturday and sunday", FRIDAY_EVENING,
     "saturday and sunday"),
    ("es", "entre las 19:00 y las 21:00 el viernes y el sábado", FRIDAY_EVENING,
     "y el sábado"),
    ("fr", "entre 19h et 21h vendredi et samedi", FRIDAY_EVENING, "et samedi"),
    ("pt", "das 19h às 21h na sexta e no sábado", FRIDAY_EVENING, "e no sábado"),
    ("de", "von 19 bis 21 uhr am freitag und samstag", FRIDAY_EVENING,
     "und samstag"),
    ("nl", "van 19 tot 21 uur op vrijdag en zaterdag", FRIDAY_EVENING,
     "en zaterdag"),
    ("it", "dalle 19:00 alle 21:00 venerdì e sabato", FRIDAY_EVENING, "e sabato"),
    # the end of a range of days has a clock
    ("en", "from monday to wednesday at 9 and friday at 10", TO_WEDNESDAY_AT_9,
     "and friday at 10"),
    ("es", "de lunes a miércoles a las 9 y el viernes a las 10", TO_WEDNESDAY_AT_9,
     "y el viernes a las 10"),
    ("fr", "du lundi au mercredi à 9h et vendredi à 10h", TO_WEDNESDAY_AT_9,
     "et vendredi à 10h"),
    ("pt", "de segunda a quarta às 9 e sexta às 10", TO_WEDNESDAY_AT_9,
     "e sexta às 10"),
    ("de", "von montag bis mittwoch um 9 uhr und freitag um 10 uhr",
     TO_WEDNESDAY_AT_9, "und freitag um 10 uhr"),
    ("nl", "van maandag tot woensdag om 9 uur en vrijdag om 10 uur",
     TO_WEDNESDAY_AT_9, "en vrijdag om 10 uur"),
    pytest.param("it", "da lunedì a mercoledì alle 9 e venerdì alle 10",
                 TO_WEDNESDAY_AT_9, "e venerdì alle 10",
                 marks=pytest.mark.xfail(strict=True, reason="#2147")),
])
def test_the_range_keeps_its_first_day(lang, text, span, rest, hour):
    got = extract_timespan(text, lang, _june(2, hour, 30))
    assert (_spans(got), got.remainder) == (span, rest)


@pytest.mark.parametrize("lang,to_sunday,to_saturday", [
    ("en", "from friday to sunday", "between friday and saturday"),
    ("es", "del viernes al domingo", "entre el viernes y el sábado"),
    ("fr", "de vendredi à dimanche", "entre vendredi et samedi"),
    ("pt", "de sexta a domingo", "entre sexta e sábado"),
    ("de", "von freitag bis sonntag", "zwischen freitag und samstag"),
    ("it", "da venerdì a domenica", "tra venerdì e sabato"),
    ("nl", "van vrijdag tot zondag", "tussen vrijdag en zaterdag"),
])
def test_a_range_of_two_days_keeps_both(lang, to_sunday, to_saturday):
    assert _spans(extract_timespan(to_sunday, lang, _june(2))) == (
        _june(5), _june(8))
    assert _spans(extract_timespan(to_saturday, lang, _june(2))) == (
        _june(5), _june(7))


def test_every_reading_of_a_range_and_a_day():
    got = extract_timespans("from 7 pm to 9 pm on friday and saturday", "en", _june(2))
    assert [_spans(m) for m in got] == [FRIDAY_EVENING, (_june(6), _june(7))]
