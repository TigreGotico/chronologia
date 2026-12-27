"""A clock range with its day behind it, where the last word of the day also
names a part of the day: da "i morgen" is tomorrow and "morgen" the morning.

The day is said, so the reading is the same at each hour of Tuesday 27 June
2017.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

HOURS = (9, 14, 22)

# (lang, text, (day, hour) of the start, (day, hour, minute) of the end, rest)
ROWS = [
    ("da", "mellem klokken 8 og klokken 17 i morgen", (28, 8), (28, 17, 1),
     ""),
    ("da", "fra 8 til 17 i morgen", (28, 8), (28, 17, 1), ""),
    ("da", "fra 9 til 11 i morgen", (28, 9), (28, 11, 1), ""),
    ("da", "møde fra 9 til 11 i morgen", (28, 9), (28, 11, 1), "møde"),
    ("sv", "från klockan 8 till klockan 17 i morgon", (28, 8), (28, 17, 1),
     ""),
    ("sv", "mellan klockan 8 och klockan 17 i morgon", (28, 8), (28, 17, 1),
     ""),
    ("sv", "från 9 till 11 i morgon", (28, 9), (28, 11, 1), ""),
    ("ro", "între opt dimineața și cinci după amiaza azi", (27, 8),
     (27, 17, 1), ""),
    ("ro", "evenimente care au loc între opt dimineața și cinci după amiază"
     " azi", (27, 8), (27, 17, 1), "evenimente care au loc"),
    ("ro", "între 8 dimineața și 5 după-amiaza azi", (27, 8), (27, 17, 1),
     ""),
    ("ro", "de la 9 dimineața până la 5 după-amiaza mâine", (28, 9),
     (28, 17, 1), ""),
    # the same readings as before the rule
    ("da", "i morgen fra 8 til 17", (28, 8), (28, 17, 1), ""),
    ("da", "fra 2 til 4 i morgen eftermiddag", (28, 14), (28, 16, 1), ""),
    ("sv", "från 2 till 4 i morgon eftermiddag", (28, 14), (28, 16, 1), ""),
    ("nb", "fra 8 til 17 i morgen", (28, 8), (28, 17, 1), ""),
    ("de", "von 8 bis 17 Uhr morgen", (28, 8), (28, 17, 1), ""),
    ("es", "de 8 a 10 mañana", (28, 8), (28, 10, 1), ""),
    ("en", "from 2 to 4 tomorrow afternoon", (28, 14), (28, 16, 1), ""),
    ("ro", "mâine după-amiaza de la 2 la 4", (28, 14), (28, 16, 1), ""),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end,rest", ROWS)
def test_the_day_behind_the_range(lang, text, start, end, rest, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 0))
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end), rest)


@pytest.mark.parametrize("text,start,end,rest", [
    ("mâine la cinci după amiaza", (28, 17), (28, 17, 1), ""),
    # a count is no clock
    ("cinci zile după-amiaza", (27, 12), (27, 18), "cinci zile"),
    ("mâine după-amiaza", (28, 12), (28, 18), ""),
])
def test_ro_afternoon(text, start, end, rest):
    got = extract_timespan(text, "ro", datetime(2017, 6, 27, 9, 0))
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end), rest)
