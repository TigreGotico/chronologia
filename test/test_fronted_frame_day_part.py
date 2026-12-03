"""A fronted clock joins only a one-day frame, and a small hour of the night stays apart from its part of day.

Gold is calendar arithmetic on the anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _span(lang, text):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    return got.span.start.datetime(), got.span.end.datetime()


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "in March we open at 9 am",
     datetime(2018, 3, 1), datetime(2018, 4, 1)),
    ("en", "in 2018 we start at 9 am",
     datetime(2018, 1, 1), datetime(2019, 1, 1)),
    ("en", "in summer the concert starts at 6 pm",
     datetime(2017, 6, 1), datetime(2017, 9, 1)),
    ("fr", "en été le concert commence à 18 h",
     datetime(2017, 6, 1), datetime(2017, 9, 1)),
    ("pt", "no verão o concerto começa às 18h00",
     datetime(2017, 6, 1), datetime(2017, 9, 1)),
])
def test_a_frame_longer_than_a_day_stays_the_frame(lang, text, start, end):
    assert _span(lang, text) == (start, end)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "the summer concert starts at 6 pm", datetime(2017, 6, 27, 18, 0)),
    ("fr", "le concert d été commence à 18 h", datetime(2017, 6, 27, 18, 0)),
    ("pt-PT", "A transmissão em direto do concerto de verão começa às 18h00 CET, "
              "por isso convém ligar a televisão uns minutos antes.",
     datetime(2017, 6, 27, 18, 0)),
    ("en", "tomorrow the shop opens at 9 am", datetime(2017, 6, 28, 9, 0)),
])
def test_a_season_modifier_or_a_day_keeps_the_clock(lang, text, start):
    assert _span(lang, text)[0] == start


@pytest.mark.parametrize("text, start, end", [
    ("tonight I sleep at 3",
     datetime(2017, 6, 27, 21, 0), datetime(2017, 6, 28, 6, 0)),
    ("tomorrow night we leave at 2",
     datetime(2017, 6, 28, 0, 0), datetime(2017, 6, 29, 0, 0)),
    ("this evening we eat at 5",
     datetime(2017, 6, 27, 17, 0), datetime(2017, 6, 27, 17, 1)),
    ("tomorrow morning I wake at 7",
     datetime(2017, 6, 28, 7, 0), datetime(2017, 6, 28, 7, 1)),
    ("tonight we sleep at 11",
     datetime(2017, 6, 27, 23, 0), datetime(2017, 6, 27, 23, 1)),
    ("this evening we eat at 8",
     datetime(2017, 6, 27, 20, 0), datetime(2017, 6, 27, 20, 1)),
    ("this morning I woke at 6",
     datetime(2017, 6, 27, 6, 0), datetime(2017, 6, 27, 6, 1)),
    ("this afternoon we met at 2",
     datetime(2017, 6, 27, 14, 0), datetime(2017, 6, 27, 14, 1)),
    ("tomorrow evening we eat at 8",
     datetime(2017, 6, 28, 20, 0), datetime(2017, 6, 28, 20, 1)),
])
def test_a_fronted_small_hour_does_not_join_a_night(text, start, end):
    assert _span("en", text) == (start, end)
