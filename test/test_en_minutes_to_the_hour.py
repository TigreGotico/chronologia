"""English clock times with the word "minutes": "ten minutes to six"."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_event, extract_timespans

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
    # a length before a clock time
    ("the game was delayed 30 minutes to 8 pm", 4, 20, 0),
    ("kickoff was pushed back 30 minutes to 6 pm", 4, 18, 0),
    ("move my dentist appointment up 30 minutes to 3 pm", 4, 15, 0),
    ("add 15 minutes to 5 pm meeting", 4, 17, 0),
    ("snooze 10 minutes to 7 am", 5, 7, 0),
    ("delayed 10 minutes to midnight", 5, 0, 0),
    ("2 hours 10 minutes to 6 pm", 4, 18, 0),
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
