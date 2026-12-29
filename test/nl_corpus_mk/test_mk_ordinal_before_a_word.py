"""An ordinal after "во" is a clock only with the word for hour: "во вториот
петок" is a Friday and "во петтата минута" no time at all.  Said on Wednesday
10 June 2026."""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_duration, extract_event,
                         extract_recurrence, extract_timespan,
                         extract_timespans)

HOURS = (9, 14, 22)
MASCULINE = ("ден месец век квартал пат понеделник вторник четврток петок круг "
             "ред спрат натпревар").split()
FEMININE = ("недела седмица година минута секунда среда сабота половина "
            "деценија смена книга четвртина").split()
NEUTER = "полувреме тримесечје полугодие".split()
FRAMES = [f"во {rank} {word}" for ranks, words in (
    (("прв", "првиот", "вториот", "петтиот"), MASCULINE),
    (("првата", "втората", "петтата"), FEMININE),
    (("првото", "второто", "петтото"), NEUTER)) for word in words for rank in ranks]
EVERY = [f"{every} {rank} {word}" for every, ranks, words in (
    ("секој", ("прв", "втор", "петти"), MASCULINE + ["час"]),
    ("секоја", ("прва", "втора", "петта"), FEMININE),
    ("секое", ("прво", "второ", "петто"), NEUTER)) for word in words for rank in ranks]
#: The next of each weekday after the Wednesday.
WEEKDAYS = {"понеделник": 15, "вторник": 16, "среда": 10, "четврток": 11,
            "петок": 12, "сабота": 13, "недела": 14}


def at(hour):
    return datetime(2026, 6, 10, hour)


@pytest.mark.parametrize("text", FRAMES)
@pytest.mark.parametrize("hour", HOURS)
def test_the_ordinal_is_no_clock(text, hour):
    day = WEEKDAYS.get(text.split()[-1])
    want = [] if day is None else [(datetime(2026, 6, day), datetime(2026, 6, day + 1))]
    said = extract_timespan(text, "mk", at(hour))
    event = extract_event(text, "mk", at(hour))
    for spans in ([said.span] if said else [], [event.span] if event else [],
                  [m.span for m in extract_timespans(text, "mk", at(hour))],
                  [c.span for c in extract_candidates(text, "mk", at(hour))]):
        assert [(s.start, s.end) for s in spans] == want
    assert extract_recurrence(text, "mk", at(hour)) is None
    assert extract_duration(text, "mk", at(hour)) is None


@pytest.mark.parametrize("text", EVERY)
@pytest.mark.parametrize("hour", HOURS)
def test_the_ordinal_after_every_is_no_clock(text, hour):
    said = extract_timespan(text, "mk", at(hour))
    event = extract_event(text, "mk", at(hour))
    for span in ([said.span] if said else []) + ([event.span] if event else []) + [
            m.span for read in (extract_timespans, extract_candidates)
            for m in read(text, "mk", at(hour))]:
        assert span.end - span.start == timedelta(days=1)


@pytest.mark.parametrize("text", [
    "секој втор час", "потсети ме секој втор час", "секој втор час пиј вода",
    "секој трет час", "во вториот ден на натпреварот"])
@pytest.mark.parametrize("hour", HOURS)
def test_no_reader_finds_a_time(text, hour):
    for read in (extract_timespan, extract_timespans, extract_event,
                 extract_recurrence, extract_candidates, extract_duration):
        assert not read(text, "mk", at(hour))


@pytest.mark.parametrize("text,lo,hi", [
    ("гол во десеттата минута вчера", (2026, 6, 9), (2026, 6, 10)),
    ("во првиот петок од јуни", (2026, 6, 12), (2026, 6, 13)),
    ("во првиот понеделник од месецот", (2026, 6, 15), (2026, 6, 16)),
    # a rank in a month is a date
    ("вториот петок на мај", (2027, 5, 14), (2027, 5, 15)),
    ("првиот понеделник на септември 2027", (2027, 9, 6), (2027, 9, 7)),
    ("во вториот петок на следниот месец", (2026, 7, 10), (2026, 7, 11)),
    ("првиот петок на оваа недела", (2026, 6, 12), (2026, 6, 13)),
    ("првиот понеделник на годината", (2026, 1, 5), (2026, 1, 6)),
    ("вториот петок на 2027", (2027, 1, 8), (2027, 1, 9)),
    ("вториот ден на мај", (2027, 5, 2), (2027, 5, 3)),
    ("петти мај", (2027, 5, 5), (2027, 5, 6)),
])
def test_the_day(text, lo, hi):
    for hour in HOURS:
        span = extract_timespan(text, "mk", at(hour)).span
        assert (span.start, span.end) == (datetime(*lo), datetime(*hi))


@pytest.mark.parametrize("text,rule", [
    ("секој втор петок", ("WEEKLY", 2, ((None, 4),))),
    ("секоја втора недела", ("WEEKLY", 2, ((None, 6),))),
    ("секој трет ден", ("DAILY", 3, ())),
    ("секој втор понеделник", ("WEEKLY", 2, ((None, 0),))),
    ("секоја втора седмица", ("WEEKLY", 2, ())),
    ("секој втор месец", ("MONTHLY", 2, ())),
    ("секое второ тримесечје", ("MONTHLY", 6, ())),
    ("секоја втора година", ("YEARLY", 2, ())),
    ("вториот петок на секој месец", ("MONTHLY", 1, ((2, 4),))),
])
def test_the_interval_after_every(text, rule):
    got = extract_recurrence(text, "mk", at(9)).recurrence
    assert (got.freq, got.interval, got.byday) == rule
