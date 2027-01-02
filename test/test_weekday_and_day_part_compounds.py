"""A weekday and a part of the day in one word.  The bands are those of CLDR 47.

The first tests are said on Tuesday 27 June 2017 at 13:04, and those with
``june`` on Wednesday 10 June 2026.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.groups import split_events
from chronologia.extract.constraints.values import Kind
from chronologia.extract.constraints.words import without_short_stops, words_of
from chronologia.extract.pipeline import prematch_tokens
from chronologia.extract.timespan import _compose_core, _timespan_engine

ANCHOR = datetime(2017, 6, 27, 13, 4)
HOURS = (9, 14, 22)


def at(day, hour, month=6, minute=0):
    return datetime(2017, month, day, hour, minute)


def read(lang, text):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "am Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "am Montagmorgen", at(3, 5, 7), at(3, 10, 7)),
    ("de", "Samstagnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "Sonntagnacht", at(2, 0, 7), at(2, 5, 7)),
    ("de", "Dienstagvormittag", at(4, 10, 7), at(4, 12, 7)),
    ("de", "Mittwochmittag", at(28, 12), at(28, 12, minute=1)),
    ("de", "Sonnabendabend", at(1, 18, 7), at(2, 0, 7)),
    ("de", "Sonnabendnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "letzten Freitagabend", at(23, 18), at(24, 0)),
    ("de", "nächsten Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "Freitagabend, 30. Juni", at(30, 18), at(1, 0, 7)),
    ("sv", "på lördagsmorgonen", at(1, 5, 7), at(1, 10, 7)),
    ("nb", "fredagskvelden", at(30, 18), at(1, 0, 7)),
    ("nb", "lørdagsmorgen", at(1, 6, 7), at(1, 10, 7)),
    ("nn", "laurdagskveld", at(1, 18, 7), at(2, 0, 7)),
])
def test_the_part_of_the_weekday(lang, text, start, end):
    assert read(lang, text)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("de", "am Freitagabend um 8", at(30, 20)),
    ("de", "am Freitagabend um 12", at(1, 0, 7)),
    ("de", "am Montagmorgen um 9", at(3, 9, 7)),
    ("de", "am Samstagabend um halb acht", at(1, 19, 7, 30)),
    ("nb", "fredagskveld klokken 8", at(30, 20)),
])
def test_the_clock_after_the_compound(lang, text, start):
    assert read(lang, text)[0] == start


@pytest.mark.parametrize("text,start,end", [
    ("Freitagabend von 7 bis 9", at(30, 19), at(30, 21, minute=1)),
    ("Montagmorgen von 9 bis 11", at(3, 9, 7), at(3, 11, 7, 1)),
    ("heute Morgen von 9 bis 11", at(27, 9), at(27, 11, minute=1)),
    ("heute Morgen zwischen 8 und 10", at(27, 8), at(27, 10, minute=1)),
])
def test_a_clock_range_in_the_part_of_the_day(text, start, end):
    assert read("de", text) == (start, end, "")


def test_a_range_of_compounds():
    assert read("de", "von Freitagabend bis Sonntagabend") == (
        at(30, 18), at(3, 0, 7), "")


def test_sonnabend_is_the_whole_saturday():
    assert read("de", "Sonnabend") == (at(1, 0, 7), at(2, 0, 7), "")


@pytest.mark.parametrize("text", ["der Montagabendfilm", "das Freitagabendspiel"])
def test_a_longer_compound_is_no_day(text):
    assert extract_timespan(text, "de", ANCHOR) is None


@pytest.mark.parametrize("text,weekday,hour", [
    ("jeden Freitagabend um 8", 4, 20), ("freitagabends um 8", 4, 20),
    ("samstagmorgens um 9", 5, 9),
])
def test_the_weekly_rule(text, weekday, hour):
    rule = extract_recurrence(text, "de", ANCHOR).recurrence
    assert (rule.freq, rule.byday, rule.byhour) == (
        "WEEKLY", ((None, weekday),), (hour,))


@pytest.mark.parametrize("text,start,end,left", [
    ("heute Morgen", at(27, 5), at(27, 10), ""),
    ("gestern Morgen", at(26, 5), at(26, 10), ""),
    ("heute Morgen um halb sechs", at(27, 5, minute=30), at(27, 5, minute=31), ""),
    ("gestern Morgen um 9", at(26, 9), at(26, 9, minute=1), ""),
    ("Notier bitte, dass der Rasensprenger heute Morgen um halb sieben gelaufen ist.",
     at(27, 6, minute=30), at(27, 6, minute=31),
     "Notier bitte, dass der Rasensprenger gelaufen ist"),
    ("vorgestern Morgen", at(25, 5), at(25, 10), ""),
    ("am Freitag Morgen", at(30, 5), at(30, 10), ""),
    ("morgen", at(28, 0), at(29, 0), ""),
    # a list of days keeps its first day
    ("heute morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
    ("heute, morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
])
def test_morgen_is_the_morning_after_a_day_and_tomorrow_alone(text, start, end, left):
    assert read("de", text) == (start, end, left)


def june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def span(got):
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("hour", HOURS)
def test_two_days_that_each_have_a_part(hour):
    text, anchor = "gestern abend und heute morgen", june(10, hour)
    got = extract_timespan(text, "de", anchor)
    assert (*span(got), got.remainder) == (june(9, 18), june(10),
                                           "und heute morgen")
    assert [span(m) for m in extract_timespans(text, "de", anchor)] == [
        (june(9, 18), june(10)), (june(10, 5), june(10, 10))]


@pytest.mark.parametrize("lang,text,start,end,left", [
    ("de", "nimm den Samstagabend-Film heute um 20:15 auf",
     june(10, 20, 15), june(10, 20, 16), "nimm den Samstagabend-Film auf"),
    ("de", "der Sonntagabend-Krimi läuft morgen", june(11), june(12),
     "der Sonntagabend-Krimi läuft"),
])
def test_a_compound_in_a_name_is_no_day(lang, text, start, end, left):
    got = extract_timespan(text, lang, june(10, 9))
    assert (*span(got), got.remainder) == (start, end, left)


@pytest.mark.parametrize("text", ["der Sonntagabend-Krimi",
                                  "jeden Montagabend-Kurs besuchen"])
def test_a_name_alone_has_no_reading(text):
    assert extract_timespan(text, "de", june(10, 9)) is None
    assert extract_recurrence(text, "de", june(10, 9)) is None


def test_a_hyphen_before_a_clock_is_no_name():
    assert span(extract_timespan("Freitagabend-20 Uhr", "de", june(10, 9))) == (
        june(12, 20), june(12, 20, 1))


def test_frueh_is_the_morning():
    assert read("de", "Freitagfrüh um 7")[0] == at(30, 7)


@pytest.mark.parametrize("hour", HOURS)
def test_a_late_hour_of_the_night_compound(hour):
    assert span(extract_timespan("Samstagnacht um 23 Uhr", "de", june(10, hour))) == (
        june(13, 23), june(13, 23, 1))


def kinds(lang, text):
    """The kinds of the facts of each event."""
    engine, anchor = _timespan_engine(lang), june(10, 9)
    tokens = prematch_tokens(text, engine.spec)
    resolved, _ = _compose_core(tokens, engine, anchor, text=text)
    facts, _ = facts_of(resolved, engine.spec, tokens, anchor, text)
    tokens = without_short_stops(tokens, facts, engine.spec, text)
    return [[fact.kind for fact in event]
            for event in split_events(facts, tokens, words_of(engine.spec), text)[0]]


DAY, CLOCK, PART = Kind.DAY, Kind.CLOCK, Kind.PART


@pytest.mark.parametrize("lang,text,events", [
    ("de", "Freitagabend", [[DAY, PART]]),
    ("de", "Samstagabend um 8", [[DAY, PART, CLOCK]]),
    ("de", "Freitagmorgen um 9", [[DAY, PART, CLOCK]]),
    ("de", "Freitag Morgen um 9", [[DAY, PART, CLOCK]]),
    ("sv", "på fredagskvällen klockan 8", [[DAY, PART, CLOCK]]),
    ("nb", "fredagskveld klokken 8", [[DAY, PART, CLOCK]]),
    ("nn", "laurdagskveld klokka 8", [[DAY, PART, CLOCK]]),
    # the comma and the full stop in front of the word stay
    ("de", "Zahnarzt morgen um 9, Freitagabend Party", [[DAY, CLOCK], [DAY, PART]]),
    ("de", "Zahnarzt am 12. Jun. um 9, Samstagabend Party", [[DAY, CLOCK], [DAY, PART]]),
    ("de", "Zahnarzt am 12. Jun. Samstagabend um 8 Party", [[DAY], [DAY, PART, CLOCK]]),
    ("de", "um 11 Uhr nachts, Freitagabend fahren wir", [[CLOCK], [DAY, PART]]),
    ("de", "Heiligabend um 18 Uhr, Freitagabend Party", [[DAY, CLOCK], [DAY, PART]]),
])
def test_the_facts_of_a_compound(lang, text, events):
    assert kinds(lang, text) == events


def test_a_short_weekday_with_no_marker_is_no_day():
    # "so" and nb "man" are common words
    assert kinds("de", "so um 9") == [[CLOCK]]
    assert kinds("de", "nächsten Fr. um 9") == [[DAY, CLOCK]]
