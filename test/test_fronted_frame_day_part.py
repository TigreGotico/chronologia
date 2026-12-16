"""A fronted clock joins only a one-day frame, and a small hour joins the night that its night word names (ruling 40).

Gold is calendar arithmetic on the anchor, Tuesday 2017-06-27 13:04.
"""
from datetime import datetime, timedelta, timezone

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
     datetime(2017, 6, 27, 18, 0, tzinfo=timezone(timedelta(hours=1)))),
    ("en", "tomorrow the shop opens at 9 am", datetime(2017, 6, 28, 9, 0)),
])
def test_a_season_modifier_or_a_day_keeps_the_clock(lang, text, start):
    assert _span(lang, text)[0] == start


@pytest.mark.parametrize("text, start, end", [
    ("tonight I sleep at 3",
     datetime(2017, 6, 28, 3, 0), datetime(2017, 6, 28, 3, 1)),
    ("tomorrow night we leave at 2",
     datetime(2017, 6, 29, 2, 0), datetime(2017, 6, 29, 2, 1)),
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
def test_a_fronted_clock_joins_its_part_of_day_by_ruling_40(text, start, end):
    assert _span("en", text) == (start, end)


@pytest.mark.parametrize("lang, text, start", [
    ("ms", "Kami akan mengadakan majlis makan malam sempena persaraan Encik Rahman "
           "dalam masa lima hari lagi, tepat pada pukul tujuh petang.",
     datetime(2017, 7, 2, 19, 0)),
    ("ms", "Jangan lupa bawa payung, kerana kita akan bertolak ke pasar malam "
           "dalam empat hari lagi pada pukul dua petang.",
     datetime(2017, 7, 1, 14, 0)),
    ("ms", "Jangan lupa bawa payung, kerana kita akan bertolak ke pasar malam "
           "dalam tiga hari lagi pada pukul tiga petang.",
     datetime(2017, 6, 30, 15, 0)),
    ("en", "in three days at three in the afternoon", datetime(2017, 6, 30, 15, 0)),
    ("en", "in five days, at seven in the evening", datetime(2017, 7, 2, 19, 0)),
    ("pt", "daqui a três dias às três da tarde", datetime(2017, 6, 30, 15, 0)),
    ("id", "dalam tiga hari pada pukul tiga sore", datetime(2017, 6, 30, 15, 0)),
    ("de", "in drei Tagen um drei Uhr nachmittags", datetime(2017, 6, 30, 15, 0)),
])
def test_an_offset_day_takes_its_clock_and_part_of_day(lang, text, start):
    assert _span(lang, text)[0] == start
