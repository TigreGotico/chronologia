"""A clock beside a season is the first such time in it that is not past."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

JUNE = datetime(2017, 6, 27, 13, 4)     # a Tuesday
NEW_YEAR = datetime(2000, 1, 1)


@pytest.mark.parametrize("lang, text, now, start", [
    ("en", "in winter at 9", JUNE, datetime(2017, 12, 1, 9)),
    ("en", "at 9 in winter", JUNE, datetime(2017, 12, 1, 9)),
    ("en", "next winter at 9", JUNE, datetime(2017, 12, 1, 9)),
    ("en", "in winter at 9 pm", JUNE, datetime(2017, 12, 1, 21)),
    ("de", "im winter um 9", JUNE, datetime(2017, 12, 1, 9)),
    ("fr", "en hiver à 9h", JUNE, datetime(2017, 12, 1, 9)),
    ("es", "en invierno a las 9", JUNE, datetime(2017, 12, 1, 9)),
    ("pt", "no inverno às 9", JUNE, datetime(2017, 12, 1, 9)),
    ("it", "in inverno alle 9", JUNE, datetime(2017, 12, 1, 9)),
    ("ar", "الساعة 3 ربيع", NEW_YEAR, datetime(2000, 3, 1, 3)),
    ("ar", "الساعة 3 الربيع", NEW_YEAR, datetime(2000, 3, 1, 3)),
    ("ar", "الساعة 3 الصيف", NEW_YEAR, datetime(2000, 6, 1, 3)),
    ("ar", "الساعة 3 الخريف", NEW_YEAR, datetime(2000, 9, 1, 3)),
    # the season that runs
    ("en", "in summer at 9", JUNE, datetime(2017, 6, 27, 21)),
    ("en", "this summer at 9", JUNE, datetime(2017, 6, 27, 21)),
    ("ar", "الساعة 12 الشتاء", NEW_YEAR, NEW_YEAR),
])
def test_a_clock_and_a_season(lang, text, now, start):
    assert extract_timespan(text, lang, now).span.start == start


@pytest.mark.parametrize("lang, text", [
    ("en", "the winter concert at 6 pm"), ("en", "winter party at 6 pm"),
    ("de", "das winterkonzert um 18 uhr"), ("es", "el concierto de invierno a las 18:00"),
])
def test_the_season_of_a_thing_dates_no_clock(lang, text):
    assert extract_timespan(text, lang, JUNE).span.start != datetime(2017, 12, 1, 18)
