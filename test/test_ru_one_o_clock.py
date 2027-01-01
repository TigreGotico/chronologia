"""Russian names the hour 1 with "час" and no numeral: "час дня" is 13:00.

Anchors are Monday 1 June 2026 at 09:00, 14:00 and 22:00.  Tuesday is the 2nd.
Issue: https://github.com/TigreGotico/chronologia/issues/2011
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, hour) for hour in (9, 14, 22)], ids="{:%H}".format)


def _bounds(span):
    return span.start.datetime(), span.end.datetime()


@HOURS
@pytest.mark.parametrize("text,day,hour,minute,rest", [
    ("обед завтра в час дня", 2, 13, 0, "обед"),
    ("обед в час дня во вторник", 2, 13, 0, "обед"),
    ("обед девятнадцатого июня в час дня", 19, 13, 0, "обед"),
    ("стрижка на час дня в субботу", 6, 13, 0, "стрижка"),
    ("такси завтра на час дня", 2, 13, 0, "такси"),
    ("поезд третьего июня в час ночи", 3, 1, 0, "поезд"),
    ("обед завтра без четверти час дня", 2, 12, 45, "обед"),
    ("обед завтра без пяти минут час дня", 2, 12, 55, "обед"),
    ("обед завтра без пяти час дня", 2, 12, 55, "обед"),
    ("обед завтра без десяти час дня", 2, 12, 50, "обед"),
    ("обед завтра без двадцати пяти час дня", 2, 12, 35, "обед"),
    ("завтра в час дня урок по математике", 2, 13, 0, "урок по математике"),
    ("завтра в час дня созвон по проекту", 2, 13, 0, "созвон по проекту"),
    ("завтра в час дня позвонить по поводу квартиры", 2, 13, 0,
     "позвонить по поводу квартиры"),
    ("завтра в час дня пришло время лекарства", 2, 13, 0, "пришло время лекарства"),
    ("поезд третьего июня в час ночи до москвы", 3, 1, 0, "поезд до москвы"),
    # an hour with its numeral keeps it
    ("обед завтра в 3 час дня", 2, 15, 0, "обед"),
    ("обед завтра в три часа дня", 2, 15, 0, "обед"),
    ("обед завтра в два часа дня", 2, 14, 0, "обед"),
    ("поезд третьего июня в два часа ночи", 3, 2, 0, "поезд"),
])
def test_a_dated_clock(text, day, hour, minute, rest, anchor):
    start = datetime(2026, 6, day, hour, minute)
    span = start, start + timedelta(minutes=1)
    got = extract_timespan(text, "ru", anchor)
    assert (_bounds(got.span), got.remainder) == (span, rest)
    assert [_bounds(m.span) for m in extract_timespans(text, "ru", anchor)] == [span]
    assert _bounds(extract_candidates(text, "ru", anchor)[0].span) == span
    event = extract_event(text, "ru", anchor)
    assert (event.span.start.datetime(), event.summary) == (start, rest)


@pytest.mark.parametrize("hour,afternoon", [(9, 1), (14, 2), (22, 2)])
def test_a_clock_with_no_day_is_the_next_one(hour, afternoon):
    anchor = datetime(2026, 6, 1, hour)
    for text, start, rest in (
            ("напомни мне в час дня", datetime(2026, 6, afternoon, 13), "напомни мне"),
            ("поставь будильник на час дня", datetime(2026, 6, afternoon, 13),
             "поставь будильник"),
            ("час дня", datetime(2026, 6, afternoon, 13), ""),
            ("один час дня", datetime(2026, 6, afternoon, 13), ""),
            ("час ночи", datetime(2026, 6, 2, 1), ""),
            ("в 01 час ночи", datetime(2026, 6, 2, 1), ""),
            ("в 3-й час ночи", datetime(2026, 6, 2, 3), ""),
            ("без четверти час ночи", datetime(2026, 6, 2, 0, 45), ""),
            ("без пяти час ночи", datetime(2026, 6, 2, 0, 55), ""),
            ("без пяти минут час ночи", datetime(2026, 6, 2, 0, 55), "")):
        got = extract_timespan(text, "ru", anchor)
        assert (got.span.start.datetime(), got.remainder) == (start, rest)


@HOURS
@pytest.mark.parametrize("text,rule", [
    ("каждый день в час дня", "FREQ=DAILY;BYHOUR=13"),
    ("каждый вторник в час дня", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=13"),
    ("в час дня по вторникам", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=13"),
    ("йога в час дня по средам и по пятницам", "FREQ=WEEKLY;BYDAY=WE,FR;BYHOUR=13")])
def test_a_repeated_clock(text, rule, anchor):
    assert extract_recurrence(text, "ru", anchor).recurrence.to_string() == rule


@HOURS
@pytest.mark.parametrize("text,start", [
    ("обед десятого июня в 12 час. дня", datetime(2026, 6, 10, 12)),
    ("поезд завтра в 3 час. ночи", datetime(2026, 6, 2, 3))])
def test_a_short_hour_word_keeps_its_number(text, start, anchor):
    assert extract_timespan(text, "ru", anchor).span.start.datetime() == start


@HOURS
@pytest.mark.parametrize("text", ["без пяти один час дня", "без четверти 1 час дня"])
def test_the_numeral_of_the_hour_keeps_its_hour(text, anchor):
    # the minutes stay unread: the time is 12:55 or 12:45
    got = extract_timespan(text, "ru", anchor)
    assert got.span.start.hour == 13


@HOURS
@pytest.mark.parametrize("text", [
    "последний час дня", "каждый час дня", "в любой час дня", "в этот час дня",
    "который час дня", "за час дня", "лучший час дня", "в поздний час ночи",
    "час дня рождения", "в час дня победы",
    "созвон в час дня по нью-йоркскому времени", "созвон в час дня по мск",
    "созвон в час дня московского времени"])
def test_another_hour_is_not_one_o_clock(text, anchor):
    assert extract_timespan(text, "ru", anchor) is None


@HOURS
@pytest.mark.parametrize("text,day", [
    ("сегодня вечером в час ночи", 1), ("завтра вечером в час ночи", 2),
    ("завтра вечером встреча в час ночи", 2),
    ("сегодня вечером, а вылет в час ночи", 1),
    ("завтра вечером на час ночи", 2)])
def test_one_at_night_beside_an_evening_is_not_13_00(text, day, anchor):
    # the clock stays unread, and the evening keeps its span
    evening = (datetime(2026, 6, day, 18), datetime(2026, 6, day + 1))
    assert _bounds(extract_timespan(text, "ru", anchor).span) == evening
    assert [_bounds(got.span) for got in extract_timespans(text, "ru", anchor)] == [evening]


@HOURS
@pytest.mark.parametrize("text,start", [
    ("сегодня ночью в час ночи", datetime(2026, 6, 2, 1)),
    # the night behind that evening (ruling 40)
    ("завтра вечером без пяти час ночи", datetime(2026, 6, 3, 0, 55))])
def test_one_at_night_beside_the_night_is_01_00(text, start, anchor):
    assert extract_timespan(text, "ru", anchor).span.start.datetime() == start


@HOURS
def test_any_hour_of_a_day_is_the_day(anchor):
    got = extract_timespan("приходи в любой час дня завтра", "ru", anchor)
    assert _bounds(got.span) == (datetime(2026, 6, 2), datetime(2026, 6, 3))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2604")
@pytest.mark.parametrize("text,start", [
    ("второй час ночи", datetime(2026, 6, 2, 1)),
    ("уже третий час дня", datetime(2026, 6, 1, 14))])
def test_a_ranked_hour_is_the_running_hour(text, start):
    got = extract_timespan(text, "ru", datetime(2026, 6, 1, 9))
    assert _bounds(got.span) == (start, start + timedelta(hours=1))


@pytest.mark.parametrize("text,start", [
    ("в первом часу дня", datetime(2026, 6, 1, 12)),
    ("в первом часу ночи", datetime(2026, 6, 2, 0)),
    ("во втором часу ночи", datetime(2026, 6, 2, 1))])
def test_the_running_hour_keeps_its_hour(text, start):
    got = extract_timespan(text, "ru", datetime(2026, 6, 1, 9))
    assert _bounds(got.span) == (start, start + timedelta(hours=1))
