"""compose() on real sentences: which event a text gives, and which words it takes."""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.extract import timespan
from chronologia.extract.constraints.compose import compose

TUESDAY = datetime(2017, 6, 27, 13, 4)


@pytest.fixture
def read(monkeypatch):
    def with_core(resolved, engine, tokens, anchor=None, text=None, *args, **kwargs):
        return compose(resolved, engine.spec, tokens, anchor, text)

    monkeypatch.setattr(timespan, "_compose", with_core)

    def read(text, lang, anchor=TUESDAY):
        got = extract_timespan(text, lang, anchor)
        return got and (f"{got.span.start.datetime():%Y-%m-%d %H:%M}", got.remainder)
    return read


@pytest.mark.parametrize("lang, text, start, remainder", [
    ("en", "tomorrow at 8 in the evening", "2017-06-28 20:00", ""),
    # ruling 40: the word belongs to the day, or to the clock
    ("en", "at 2 friday night", "2017-07-01 02:00", ""),
    ("en", "friday at 2 at night", "2017-06-30 02:00", ""),
    # the worked example of the design: two events, and the exam is the first
    ("en", "exam tomorrow at 9, in the evening we celebrate",
     "2017-06-28 09:00", "exam in the evening we celebrate"),
    # the ordinal that no match reads is taken with its weekday
    ("en", "lunch on the second monday in may", "2018-05-14 00:00", "lunch"),
    ("de", "im Mai am zweiten Montag", "2018-05-14 00:00", ""),
    ("en", "first monday in summer", "2017-06-01 00:00", "first monday"),
    # an event with a clock comes before one without
    ("en", "I am busy this evening, let's meet tomorrow at 9",
     "2017-06-28 09:00", "I am busy this evening, let's meet"),
    ("en", "remind me at 5, the exam is tomorrow at 9",
     "2017-06-27 17:00", "remind me the exam is tomorrow at 9"),
])
def test_the_main_event(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


def test_a_contradiction_refuses_the_text(read):
    # ruling 20
    assert read("tomorrow morning at 9 pm", "en") is None
