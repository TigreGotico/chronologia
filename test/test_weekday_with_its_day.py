"""A weekday with the number of its day and no month: "friday the 13th".

The date is the nearest one that is both, so the number is never dropped. The
dates come from a printed calendar of 2026.
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

NOW = datetime(2026, 3, 4, 10)              # a Wednesday
FRIDAY_13 = datetime(2026, 3, 13, 9)


def _read(text, lang="en", now=NOW):
    """The start, the end and the rest; both readers of dates must agree."""
    found = extract_timespan(text, lang, now)
    start, end = found.span.start_datetime, found.span.end_datetime
    mentions = extract_timespans(text, lang, now)
    assert mentions[0].span.start_datetime == start
    return start, end, found.remainder


@pytest.mark.parametrize("lang, text", [
    ("en", "friday the 13th"), ("en", "friday 13th"), ("en", "friday, 13th"),
    ("de", "am freitag dem 13."), ("de", "freitag, der 13."), ("de", "freitag den 13."),
    ("nl", "vrijdag de 13e"),
    ("da", "fredag den 13."), ("nb", "fredag den 13."), ("fi", "perjantaina 13."),
    ("hu", "pénteken, 13-án"),
    ("cs", "v pátek 13."), ("sk", "v piatok 13."), ("pl", "w piątek 13."),
    ("es", "el viernes día 13"), ("gl", "venres día 13"), ("ca", "divendres dia 13"),
    ("it", "venerdì giorno 13"), ("pt", "sexta-feira dia 13"),
    ("ru", "в пятницу 13 числа"), ("uk", "у п'ятницю 13 числа"),
])
def test_the_number_is_the_day(lang, text):
    start, end, _ = _read(text, lang)
    assert (start, end) == (datetime(2026, 3, 13), datetime(2026, 3, 14))


@pytest.mark.parametrize("lang, text, hour, minute", [
    ("en", "friday the 13th at half past six", 6, 30),
    ("en", "friday the 13th at 6:30 pm", 18, 30),
    ("en", "at 6:30 pm on friday the 13th", 18, 30),
    ("en", "friday the 13th, 6 pm", 18, 0),
    ("en", "friday the 13th at noon", 12, 0),
    ("de", "am freitag dem 13. um 18:30", 18, 30),
    ("de", "am freitag, dem 13. abends um 8", 20, 0),
    ("nl", "vrijdag de 13e om 18:30", 18, 30),
    ("da", "fredag den 13. klokken 18:30", 18, 30),
    ("nb", "fredag den 13. klokka 18", 18, 0),
    ("cs", "v pátek 13. v 18:30", 18, 30), ("pl", "w piątek 13. o 18:30", 18, 30),
    ("es", "viernes día 13 a las 18:30", 18, 30),
    ("ru", "в пятницу 13 числа в 18:30", 18, 30),
])
def test_the_clock_joins_the_day(lang, text, hour, minute):
    start, _, rest = _read(text, lang)
    assert start == datetime(2026, 3, 13, hour, minute)
    assert rest == ""


@pytest.mark.parametrize("text, now, day", [
    # 13 March is a Friday, so the Tuesday is in October
    ("tuesday the 13th", NOW, (2026, 10, 13)),
    ("friday the 31st", NOW, (2026, 7, 31)),
    ("monday the 31st", NOW, (2026, 8, 31)),
    ("wednesday the 4th", NOW, (2026, 3, 4)),
    # said on the day itself
    ("friday the 13th", FRIDAY_13, (2026, 3, 13)),
    ("friday the 13th", FRIDAY_13.replace(hour=23), (2026, 3, 13)),
    ("this friday the 13th", FRIDAY_13, (2026, 3, 13)),
    ("next friday the 13th", FRIDAY_13, (2026, 11, 13)),
    ("last friday the 13th", FRIDAY_13, (2026, 2, 13)),
    ("next friday the 13th", NOW, (2026, 3, 13)),
    ("last friday the 13th", NOW, (2026, 2, 13)),
    # February has no such day
    ("thursday the 29th", datetime(2026, 2, 1, 9), (2026, 10, 29)),
    ("friday the 30th", datetime(2026, 2, 1, 9), (2026, 10, 30)),
    ("saturday the 31st", datetime(2026, 2, 27, 9), (2026, 10, 31)),
    ("tuesday the 29th", datetime(2028, 2, 10, 9), (2028, 2, 29)),
    # over the end of the year
    ("friday the 1st", datetime(2026, 12, 30, 9), (2027, 1, 1)),
    ("last thursday the 31st", datetime(2027, 1, 2, 9), (2026, 12, 31)),
    # the longest wait for a Friday the 13th, from July 2001 to September 2002
    ("friday the 13th", datetime(2001, 7, 14, 9), (2002, 9, 13)),
])
def test_the_nearest_day_that_is_both(text, now, day):
    start, _, rest = _read(text, now=now)
    assert start == datetime(*day)
    assert rest == ""


def test_a_clock_that_is_over_does_not_move_the_day_by_a_week():
    start, _, _ = _read("friday the 13th at 6 pm", now=FRIDAY_13.replace(hour=23))
    assert start.day == 13 and start.weekday() == 4


@pytest.mark.parametrize("text, start, end", [
    ("friday the 13th from 2 to 4 pm", (2026, 3, 13, 14), (2026, 3, 13, 16, 1)),
    ("from friday the 13th to sunday the 15th", (2026, 3, 13), (2026, 3, 16)),
    ("friday the 13th until tuesday the 17th", (2026, 3, 13), (2026, 3, 18)),
    ("until friday the 13th", (2026, 3, 4, 10), (2026, 3, 14)),
    ("since friday the 13th", (2026, 2, 13), (2026, 3, 4, 10)),
    ("the monday after friday the 13th", (2026, 3, 16), (2026, 3, 17)),
])
def test_ranges_and_bounds(text, start, end):
    found = extract_timespan(text, "en", NOW)
    assert (found.span.start_datetime, found.span.end_datetime, found.remainder) == (
        datetime(*start), datetime(*end), "")


def _start(text, now):
    found = extract_timespan(text, "en", now)
    return found.span.start_datetime, found.remainder


MAY_2 = datetime(2026, 5, 2, 9)             # the last 13th was a Monday


@pytest.mark.parametrize("text, now, start", [
    ("since friday the 13th", FRIDAY_13, (2026, 3, 13)),
    ("since friday the 13th at 6 pm", FRIDAY_13, (2026, 2, 13, 18)),
    ("from friday the 13th to today", NOW, (2026, 2, 13)),
    # February has no 31st, so the last one is in January
    ("since saturday the 31st", datetime(2026, 3, 5, 9), (2026, 1, 31)),
    ("last saturday the 31st", datetime(2026, 3, 5, 9), (2026, 1, 31)),
])
def test_looking_back_the_last_such_number(text, now, start):
    assert _start(text, now) == (datetime(*start), "")


@pytest.mark.parametrize("text", [
    "since friday the 13th", "from friday the 13th to today"])
def test_looking_back_a_weekday_that_does_not_fit_starts_nothing(text):
    start, rest = _start(text, MAY_2)
    assert start > MAY_2
    assert rest


def test_last_with_a_weekday_that_does_not_fit_is_no_date():
    """13 February 2026 is a Friday."""
    assert extract_timespan("last tuesday the 13th", "en", NOW) is None


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2540")
def test_since_the_last_date_that_fits_both_words():
    assert _start("since friday the 13th", MAY_2)[0] == datetime(2026, 3, 13)


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2539")
@pytest.mark.parametrize("lang, text, hour, minute", [
    ("sv", "fredag den 13:e", 0, 0),
    ("sv", "fredag den 13:e klockan 18:30", 18, 30),
    ("ru", "в пятницу 13-го в 18:30", 18, 30),
    ("en", "friday the 13th 6 pm", 18, 0),
    ("en", "friday the 13th in the evening", 18, 0),
    ("en", "friday the 13th in march", 0, 0),
    ("en", "friday the 13th or monday the 16th", 0, 0),
    ("de", "freitag den 13. 18 uhr", 18, 0),
    ("de", "am freitag dem 13. am abend", 18, 0),
])
def test_forms_that_drop_the_number(lang, text, hour, minute):
    start = extract_timespan(text, lang, NOW).span.start_datetime
    assert start == datetime(2026, 3, 13, hour, minute)


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2539")
def test_a_rule_for_each_friday_the_13th():
    rule = extract_recurrence("every friday the 13th", "en", NOW).recurrence
    assert rule.bymonthday == (13,)


@pytest.mark.parametrize("lang, text", [
    ("en", "friday the 13th and monday the 16th"),
    ("en", "friday the 13th, monday the 16th"),
    ("de", "am freitag dem 13. und montag dem 16."),
    ("es", "viernes día 13 y lunes día 16"),
])
def test_a_list_of_days(lang, text):
    assert [m.span.start_datetime for m in extract_timespans(text, lang, NOW)] == [
        datetime(2026, 3, 13), datetime(2026, 3, 16)]


@pytest.mark.parametrize("lang, text", [
    ("en", "friday the 13th of march"), ("en", "friday, march 13th"),
    ("de", "freitag, den 13. märz"), ("nl", "vrijdag de 13e maart"),
    ("da", "fredag den 13. marts"),
])
def test_a_month_behind_the_number_keeps_the_date(lang, text):
    start, end, _ = _read(text, lang)
    assert (start, end) == (datetime(2026, 3, 13), datetime(2026, 3, 14))


@pytest.mark.parametrize("lang, text", [
    ("en", "friday 5th avenue is closed"), ("en", "friday 13th floor meeting"),
    ("en", "friday the 2nd team plays"), ("en", "friday the 3rd time"),
    ("en", "friday 1st half"), ("en", "friday the third time"),
    ("en", "friday 13 people came"),
    ("de", "am freitag, dem 13. spieltag"), ("de", "am freitag 1. mannschaft"),
    ("nl", "vrijdag 13e verdieping"), ("fr", "le vendredi 2e tour"),
])
def test_the_number_of_another_thing_is_no_day(lang, text):
    start, _, rest = _read(text, lang)
    assert start == datetime(2026, 3, 6)
    assert rest


@pytest.mark.parametrize("text", [
    "friday the 13th to the 15th", "from friday the 13th to the 15th"])
def test_the_weekday_stays_with_its_own_number(text):
    """The 15th is a Sunday, so the range does not run to Friday 15 May."""
    found = extract_timespan(text, "en", NOW)
    assert found.span.start_datetime == datetime(2026, 3, 13)
    assert found.span.end_datetime <= datetime(2026, 3, 16)


def test_a_day_that_no_month_has():
    start, _, rest = _read("friday the 45th")
    assert start == datetime(2026, 3, 6)
    assert rest == "the 45th"


def test_the_other_readers():
    first = extract_candidates("friday the 13th", "en", NOW)[0]
    assert first.span.start_datetime == datetime(2026, 3, 13)
    event = extract_event("dinner on friday the 13th at 7 pm", "en", NOW)
    assert event.summary == "dinner"
    assert event.span.start_datetime == datetime(2026, 3, 13, 19)
    rule = extract_recurrence("every friday until friday the 13th", "en", NOW)
    assert rule.recurrence.until.day == 13
    assert rule.remainder == ""
