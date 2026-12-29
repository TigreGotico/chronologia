"""The part of the day at the end of a range holds for a start with minutes.

"between 6:30 and 7:15 pm" is 18:30 to 19:15, as "between 6 and 7 pm" is 18:00
to 19:00.  An end that is a minute lasts until the next minute."""
from datetime import datetime, timedelta

import pytest

from chronologia import (
    extract_candidates, extract_event, extract_timespan, extract_timespans)

# Wednesday
AT_NINE = datetime(2026, 3, 4, 9)
MINUTE = timedelta(minutes=1)


def ends(span):
    return span.start_datetime, span.end_datetime


SHARED = [
    ("en", "between 6:30 and 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "from 6:30 to 8 pm", (4, 18, 30), (4, 20, 0)),
    ("en", "between half past six and eight pm", (4, 18, 30), (4, 20, 0)),
    ("en", "from 6:30 to 8 in the evening", (4, 18, 30), (4, 20, 0)),
    ("en", "from 12:30 to 2:15 am", (5, 0, 30), (5, 2, 15)),
    ("en", "tomorrow between 6:30 and 7:15 pm", (5, 18, 30), (5, 19, 15)),
    ("en", "between 6:30 and 7:15 pm tomorrow", (5, 18, 30), (5, 19, 15)),
    ("en", "on friday from 6:30 to 7:15 pm", (6, 18, 30), (6, 19, 15)),
    ("en", "from 6:30 to 7:15 pm on friday", (6, 18, 30), (6, 19, 15)),
    ("da", "mellem halv syv og otte om aftenen", (4, 18, 30), (4, 20, 0)),
    ("sv", "mellan halv sju och åtta på kvällen", (4, 18, 30), (4, 20, 0)),
    ("nl", "tussen half zeven en acht uur 's avonds", (4, 18, 30), (4, 20, 0)),
    ("de", "zwischen halb sieben und acht Uhr abends", (4, 18, 30), (4, 20, 0)),
    ("de", "zwischen 6:30 und 8:15 Uhr abends", (4, 18, 30), (4, 20, 15)),
    ("pl", "między wpół do siódmej a ósmą wieczorem", (4, 18, 30), (4, 20, 0)),
    ("cs", "mezi půl sedmou a osmou večer", (4, 18, 30), (4, 20, 0)),
    # with a word or a day before a range that has no "from"
    ("en", "meeting 6:30 to 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "dinner 6:30 to 8 pm tomorrow", (5, 18, 30), (5, 20, 0)),
    ("en", "yoga class 6:30 to 7:30 pm", (4, 18, 30), (4, 19, 30)),
    ("en", "dentist 2:30 to 3:15 pm", (4, 14, 30), (4, 15, 15)),
    ("en", "dinner with 4 people 6:30 to 8 pm", (4, 18, 30), (4, 20, 0)),
    ("en", "friday 6:30 to 8 pm", (6, 18, 30), (6, 20, 0)),
    ("en", "tomorrow 6:30 to 8 pm", (5, 18, 30), (5, 20, 0)),
    ("en", "from friday 6:30 to 8 pm", (6, 18, 30), (6, 20, 0)),
    ("en", "from quarter past six to eight pm", (4, 18, 15), (4, 20, 0)),
    ("de", "morgen halb sieben bis acht Uhr abends", (5, 18, 30), (5, 20, 0)),
    ("nl", "vergadering half zeven tot acht uur 's avonds", (4, 18, 30), (4, 20, 0)),
    ("ru", "встреча с 6:30 до 8 вечера", (4, 18, 30), (4, 20, 0)),
    # "p.m." is one word
    ("en", "between 6 and 7 p.m.", (4, 18, 0), (4, 19, 0)),
    ("en", "between 6:30 and 7:15 p.m.", (4, 18, 30), (4, 19, 15)),
    ("en", "friday 6:30 to 8 p.m.", (6, 18, 30), (6, 20, 0)),
    ("es", "de las 6:30 a las 8 p. m.", (4, 18, 30), (4, 20, 0)),
    # the opening hours of a day read as an evening, as "from 9 to 10 pm" does
    ("en", "the shop is open from 9:30 to 10 pm", (4, 21, 30), (4, 22, 0)),
]
# the start keeps its own half of the day
KEPT = [
    # with the "pm" it would come after the end
    ("en", "between 11:30 and 1:15 pm", (4, 11, 30), (4, 13, 15)),
    ("en", "from 10:45 to 12:15 pm", (4, 10, 45), (4, 12, 15)),
    ("en", "from 10:30 to 11:15 am", (4, 10, 30), (4, 11, 15)),
    ("en", "from 6:30 am to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 6:30 in the morning to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 06:30 to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 18:30 to 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "friday 9:30 to 5 pm", (6, 9, 30), (6, 17, 0)),
    ("en", "work 8:30 to 5 pm", (5, 8, 30), (5, 17, 0)),
    ("en", "friday 06:30 to 8 pm", (6, 6, 30), (6, 20, 0)),
    ("en", "friday morning 6:30 to 8 pm", (6, 6, 30), (6, 20, 0)),
    ("en", "friday 6:30 to saturday 8 pm", (6, 6, 30), (7, 20, 0)),
    ("en", "between 11 and 1 p.m.", (4, 11, 0), (4, 13, 0)),
    ("en", "between 6 and 7 pm", (4, 18, 0), (4, 19, 0)),
    ("en", "between 11 and 1 pm", (4, 11, 0), (4, 13, 0)),
]


@pytest.mark.parametrize("lang, text, start, end", SHARED + KEPT)
def test_the_two_ends(lang, text, start, end):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE
    assert ends(extract_timespan(text, lang, AT_NINE).span) == expected
    assert [ends(m.span) for m in extract_timespans(text, lang, AT_NINE)] == [expected]
    assert ends(extract_event(text, lang, AT_NINE).span) == expected
    assert ends(extract_candidates(text, lang, AT_NINE)[0].span) == expected


@pytest.mark.parametrize("hour, day", [(9, 4), (14, 4), (22, 5)])
def test_the_next_evening(hour, day):
    got = extract_timespan("between 6:30 and 7:15 pm", "en", datetime(2026, 3, 4, hour))
    assert ends(got.span) == (datetime(2026, 3, day, 18, 30), datetime(2026, 3, day, 19, 16))


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2408: «halv sju» opens no range")
def test_a_norwegian_half_hour_opens_a_range():
    got = extract_timespan("mellom halv sju og åtte om kvelden", "nb", AT_NINE)
    assert ends(got.span) == (datetime(2026, 3, 4, 18, 30), datetime(2026, 3, 4, 20, 1))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2461: a range past midnight starts in the morning")
@pytest.mark.parametrize("text, start, end", [
    ("from 10:30 to 1:15 am", (4, 22, 30), (5, 1, 15)),
    ("from 10 to 1 am", (4, 22, 0), (5, 1, 0)),
    ("party from 9:30 to 2 am", (4, 21, 30), (5, 2, 0)),
])
def test_a_range_past_midnight(text, start, end):
    assert ends(extract_timespan(text, "en", AT_NINE).span) == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2462: extract_timespans ends a clause at \"p.m.\"")
@pytest.mark.parametrize("text, start, end", [
    ("from 9 a.m. to 5 p.m.", (4, 9, 0), (4, 17, 0)),
    ("from 6:30 to 8 p.m. on friday", (6, 18, 30), (6, 20, 0)),
    ("at 6 p.m. tomorrow", (5, 18, 0), (5, 18, 0)),
])
def test_all_readings_behind_a_dotted_pm(text, start, end):
    assert [ends(m.span) for m in extract_timespans(text, "en", AT_NINE)] == [
        (datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)]
