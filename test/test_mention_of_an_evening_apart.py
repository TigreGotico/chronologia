"""``extract_timespans`` gives one mention for a clock and the part of the day
further on in its clause, as ``extract_timespan`` does: "at 8 in the cinema
tonight".

Every expected instant is worked out by hand.  1 June 2026 is a Monday, and
Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = pytest.mark.parametrize("hour", [9, 14])
MINUTE = timedelta(minutes=1)


def _mentions(lang, text, hour):
    return [(m.span.start.datetime(), m.span.end.datetime())
            for m in extract_timespans(text, lang, datetime(2026, 6, 1, hour))]


def _clocks(*named):
    return [(datetime(2026, 6, day, hour), datetime(2026, 6, day, hour) + MINUTE)
            for day, hour in named]


@HOURS
@pytest.mark.parametrize("lang,text,day,clock", [
    ("en", "see you at 8 in the cinema tonight", 1, 20),
    ("en", "see you at 8 in the cinema tomorrow evening", 2, 20),
    ("en", "see you at 8 at my place friday night, bring wine", 5, 20),
    ("en", "at 20:00 in the cinema tonight", 1, 20),
    ("en", "wake me at 7 with the radio tomorrow morning", 2, 7),
    ("en", "remind me at 8 to call mum tonight", 1, 20),
    ("de", "um 9 uhr im kino heute abend", 1, 21),
    ("fr", "à 9 heures avec anna ce soir", 1, 21),
    ("es", "a las 9 en el cine esta noche", 1, 21),
    ("nl", "om 9 uur in de bioscoop vanavond", 1, 21),
    ("el", "στις 9 στο σινεμά το βράδυ", 1, 21),
    ("hr", "vidimo se u 8 na trgu navečer", 1, 20),
])
def test_one_mention(lang, text, day, clock, hour):
    assert _mentions(lang, text, hour) == _clocks((day, clock))
    one = extract_timespan(text, lang, datetime(2026, 6, 1, hour)).span
    assert [(one.start.datetime(), one.end.datetime())] == _clocks((day, clock))


@HOURS
@pytest.mark.parametrize("lang,text,named", [
    ("en", "at 8 in the cinema tonight and at 10 in the bar tomorrow night",
     [(1, 20), (2, 22)]),
    ("en", "lunch tomorrow at noon, see you at 8 in the cinema tonight",
     [(2, 12), (1, 20)]),
    ("en", "meet anna at 8 in the park tonight. call bob at 9 tomorrow",
     [(1, 20), (2, 9)]),
    ("de", "um 9 uhr im kino heute abend und morgen früh um 8 beim arzt",
     [(1, 21), (2, 8)]),
    ("es", "a las 9 en el cine esta noche y mañana a las 10 en el trabajo",
     [(1, 21), (2, 10)]),
    ("bg", "в 8 в киното тази вечер и утре в 10 в офиса", [(1, 20), (2, 10)]),
    # the "to" and the "à" of the second clock open no range
    ("en", "remind me at 8 to call mum tonight and at 9 tomorrow to call dad",
     [(1, 20), (2, 9)]),
    ("fr", "on se voit à 8 heures au cinéma ce soir et à 9 heures demain",
     [(1, 20), (2, 9)]),
])
def test_a_list_keeps_its_other_mentions(lang, text, named, hour):
    assert _mentions(lang, text, hour) == _clocks(*named)


@HOURS
@pytest.mark.parametrize("lang,text", [
    # the evening is excluded, or has a zone or a clock of its own
    ("en", "remind me at 8 to take the pill except tonight"),
    ("el", "στις 8 με εξαίρεση το βράδυ της παρασκευής"),
    ("en", "at 8 in the office, tonight we eat at 10"),
    ("en", "at 8 in the morning in the gym, tonight in the pub"),
])
def test_an_evening_that_is_not_of_the_clock(lang, text, hour):
    assert _clocks((1, 20))[0] not in _mentions(lang, text, hour)


@HOURS
def test_a_range_opens_at_its_clock(hour):
    assert _mentions("es", "nos vemos a las 8 en el cine esta noche hasta las 10",
                     hour) == [(datetime(2026, 6, 1, 20), datetime(2026, 6, 1, 22, 1))]
