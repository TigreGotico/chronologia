"""English clock times with the word "minutes": "ten minutes to six"."""
from datetime import datetime, timedelta

import pytest

from chronologia import (
    extract_candidates, extract_event, extract_recurrence, extract_timespan,
    extract_timespans)

# Wednesday
AFTERNOON = datetime(2026, 3, 4, 14, 7)


def starts(text):
    return [mention.span.start_datetime for mention in extract_timespans(text, "en", AFTERNOON)]


@pytest.mark.parametrize("text, day, hour, minute", [
    ("ten minutes to six in the evening", 4, 17, 50),
    ("five minutes past six in the evening", 4, 18, 5),
    ("fourteen minutes to six in the afternoon", 4, 17, 46),
    ("twenty-one minutes past five in the afternoon", 4, 17, 21),
    ("14 minutes to 6 pm", 4, 17, 46),
    ("one minute to six pm", 4, 17, 59),
    ("ten minutes to midnight", 4, 23, 50),
    ("at ten minutes to midnight", 4, 23, 50),
    ("one minute past midnight", 5, 0, 1),
    ("30 minutes past 8 am", 5, 8, 30),
    ("at ten minutes to six this evening", 4, 17, 50),
    ("the train leaves 12 minutes past 8", 4, 20, 12),
    ("tomorrow at 20 minutes past 9 in the morning", 5, 9, 20),
    ("it's ten minutes to six", 4, 17, 50),
    ("it is ten minutes to six pm", 4, 17, 50),
    ("move the meeting to ten minutes to six", 4, 17, 50),
    ("postpone the call until ten minutes to six pm", 4, 17, 50),
    ("wait till ten minutes to six pm", 4, 17, 50),
    ("set the alarm for ten minutes to six am", 5, 5, 50),
    ("set an alarm for twenty-five minutes to six am", 5, 5, 35),
    ("tomorrow ten minutes to six pm", 5, 17, 50),
    ("on friday ten minutes to six pm", 6, 17, 50),
    ("dinner, ten minutes to six pm", 4, 17, 50),
    ("it's 10 minutes till 6 pm", 4, 17, 50),
    # a length before a clock time
    ("the game was delayed 30 minutes to 8 pm", 4, 20, 0),
    ("kickoff was pushed back 30 minutes to 6 pm", 4, 18, 0),
    ("move my dentist appointment up 30 minutes to 3 pm", 4, 15, 0),
    ("add 15 minutes to 5 pm meeting", 4, 17, 0),
    ("snooze 10 minutes to 7 am", 5, 7, 0),
    ("delayed 10 minutes to midnight", 5, 0, 0),
    ("2 hours 10 minutes to 6 pm", 4, 18, 0),
    ("the game was delayed 30 minutes till 8 pm", 4, 20, 0),
    ("we still have 30 minutes till 8 pm", 4, 20, 0),
    ("snooze 30 minutes 'til 8 pm", 4, 20, 0),
    ("i have less than 30 minutes till 8 pm", 4, 20, 0),
    ("extend the meeting by 10 minutes to 6 pm", 4, 18, 0),
    ("every 5 minutes to 6 pm", 4, 18, 0),
    ("an hour and 10 minutes to 6 pm", 4, 18, 0),
    ("set a timer for 20 minutes at 5 pm", 4, 17, 0),
])
def test_the_time(text, day, hour, minute):
    assert starts(text) == [datetime(2026, 3, day, hour, minute)]


@pytest.mark.parametrize("text", [
    "dinner at ten minutes to six in the evening",
    "dinner at ten minutes to six this evening",
    "ten minutes to six pm dinner",
    "book a table for ten minutes to six pm",
    "set an alarm for ten minutes to six",
])
def test_an_event(text):
    event = extract_event(text, "en", AFTERNOON)
    assert event.span.start_datetime == datetime(2026, 3, 4, 17, 50)


def test_the_length_before_till():
    event = extract_event("play music 30 minutes till 8 pm", "en", AFTERNOON)
    assert (event.span.start_datetime, event.duration) == (
        datetime(2026, 3, 4, 20), timedelta(minutes=30))


def test_a_reminder_after_a_length():
    event = extract_event("remind me in 10 minutes to call at 6 pm", "en", AFTERNOON)
    assert event.span.start_datetime == datetime(2026, 3, 4, 14, 17)


def test_an_alarm_after_the_hour():
    event = extract_event("set the alarm for ten minutes past six am", "en", AFTERNOON)
    assert (event.span.start_datetime, event.duration) == (datetime(2026, 3, 5, 6, 10), None)


def test_the_length_of_an_event():
    event = extract_event("a call for 20 minutes at 5 pm", "en", AFTERNOON)
    assert (event.span.start_datetime, event.duration) == (
        datetime(2026, 3, 4, 17), timedelta(minutes=20))


def test_the_end_of_a_range():
    mention, = extract_timespans("from five pm to ten minutes to six pm", "en", AFTERNOON)
    assert mention.span.start_datetime == datetime(2026, 3, 4, 17)
    assert mention.span.end_datetime == datetime(2026, 3, 4, 17, 51)


@pytest.mark.parametrize("text", [
    "it takes 5 minutes to 6 hours",
    "from 5 minutes to 6 hours",
    "reduce from 30 minutes to 5",
    "cook for 10 minutes to 12 minutes",
    "i have 10 minutes to 3 different meetings",
    "ten minutes past the hour",
])
def test_a_length_is_no_time(text):
    assert starts(text) == []


@pytest.mark.parametrize("text, start, end", [
    ("5 pm until friday", (4, 17, 0), (7, 0, 0)),
    ("at 6 pm until friday", (4, 18, 0), (7, 0, 0)),
    ("9 am till monday", (5, 9, 0), (10, 0, 0)),
    ("6 pm to monday", (4, 18, 0), (10, 0, 0)),
    ("noon to monday", (5, 12, 0), (10, 0, 0)),
    ("tonight until midnight", (4, 21, 0), (5, 0, 1)),
    ("tonight to midnight", (4, 21, 0), (5, 0, 1)),
    ("march 5 to 24:00", (5, 0, 0), (6, 0, 1)),
    ("between ten minutes to six and seven pm", (4, 17, 50), (4, 19, 1)),
    ("between five minutes past six and seven pm", (4, 18, 5), (4, 19, 1)),
])
def test_a_range(text, start, end):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    spans = [extract_timespan(text, "en", AFTERNOON).span,
             *(m.span for m in extract_timespans(text, "en", AFTERNOON)),
             extract_event(text, "en", AFTERNOON).span,
             extract_candidates(text, "en", AFTERNOON)[0].span]
    assert [(s.start_datetime, s.end_datetime) for s in spans] == [expected] * 4


@pytest.mark.parametrize("anchor", [datetime(2026, 3, 4, 9), AFTERNOON])
@pytest.mark.parametrize("text, start, end", [
    ("from 6:30 to 10 minutes to 8 pm", (4, 18, 30), (4, 19, 51)),
    ("from 5:30 till 10 minutes to 6 pm", (4, 17, 30), (4, 17, 51)),
    ("from 6:30 until 10 minutes past 8 pm", (4, 18, 30), (4, 20, 11)),
    ("tomorrow from 6:30 to 10 minutes to 8 pm", (5, 18, 30), (5, 19, 51)),
    ("friday from 6:30 to 10 minutes to 8 pm", (6, 18, 30), (6, 19, 51)),
])
def test_the_start_shares_the_pm_of_the_end(text, start, end, anchor):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end)
    spans = [extract_timespan(text, "en", anchor).span,
             *(m.span for m in extract_timespans(text, "en", anchor))]
    assert [(s.start_datetime, s.end_datetime) for s in spans] == [expected] * 2
    # the event is ten minutes long, which is wrong; its start is right
    assert extract_event(text, "en", anchor).span.start_datetime == expected[0]


@pytest.mark.parametrize("text", [
    "from 6:30 to 5 minutes to 8 people at 9 pm",
    "from 6:30 to 10 minutes of yoga at 8 pm",
])
def test_a_length_lends_no_pm(text):
    span = extract_timespan(text, "en", AFTERNOON).span
    assert span.start_datetime == datetime(2026, 3, 5, 6, 30)


@pytest.mark.parametrize("text, hour, minute, rest", [
    ("every day at ten minutes to six pm", 17, 50, ""),
    ("every friday ten minutes to six pm", 17, 50, ""),
    ("every day at ten minutes past six pm", 18, 10, ""),
    # a length before a clock time
    ("every day ten minutes to six pm", 18, None, "ten minutes to"),
    ("train every day 30 minutes to 6 pm", 18, None, "train 30 minutes to"),
    ("every day 30 minutes till 8 pm", 20, None, "30 minutes till"),
    ("every weekday 10 minutes to 6 am", 6, None, "10 minutes to"),
    ("every 2 weeks 10 minutes to 6 pm", 18, None, "10 minutes to"),
])
def test_a_rule(text, hour, minute, rest):
    got = extract_recurrence(text, "en", AFTERNOON)
    assert (got.recurrence.byhour, got.recurrence.byminute, got.remainder) == (
        (hour,), () if minute is None else (minute,), rest)
    start = extract_event(text, "en", AFTERNOON).span.start_datetime
    assert (start.hour, start.minute) == (hour, minute or 0)


@pytest.mark.parametrize("text, day, hour", [
    ("the class is every week but it's on friday", 6, 0),
    ("we train every day but it's at 6 pm on friday", 6, 18),
    ("i waited all day but it's 6 pm now", 4, 18),
])
def test_a_time_behind_but_its(text, day, hour):
    start = datetime(2026, 3, day, hour)
    assert extract_timespan(text, "en", AFTERNOON).span.start_datetime == start
    assert starts(text) == [start]


@pytest.mark.parametrize("text, end", [
    ("morgen tien minuten tot zes uur", (5, 6, 1)),
    ("vrijdag 10 minuten tot 5 uur 's middags", (6, 17, 1)),
])
def test_dutch_tot_ends_a_range(text, end):
    mention, = extract_timespans(text, "nl", AFTERNOON)
    assert mention.span.end_datetime == datetime(2026, 3, *end)


@pytest.mark.xfail(strict=True, reason="#2482: the exclusion rule reads \"minute\" as a function word")
@pytest.mark.parametrize("text", [
    "i counted every minute but friday was fine",
    "there are no minutes for the friday meeting",
    "not a minute on friday",
])
def test_a_day_behind_the_word_minute(text):
    assert starts(text) == [datetime(2026, 3, 6)]
