"""Polish names an hour with "na", and minutes in words: "na siódmą trzydzieści".

Anchors are Monday 1 June 2026 at 09:00, 14:00 and 22:00.  Tuesday is the 2nd.
Issues #2595 and #2195.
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
    ("alarm we wtorek na dziewiętnastą", 2, 19, 0, "alarm"),
    ("alarm na piętnastą w sobotę", 6, 15, 0, "alarm"),
    ("alarm jutro na jedenastą rano", 2, 11, 0, "alarm"),
    ("alarm jutro na godzinę dziesiątą rano", 2, 10, 0, "alarm"),
    ("alarm jutro na godzinę 9", 2, 9, 0, "alarm"),
    ("alarm piątego czerwca na siedemnastą", 5, 17, 0, "alarm"),
    ("alarm jutro na piątą trzydzieści rano", 2, 5, 30, "alarm"),
    ("alarm jutro na siódmą trzydzieści", 2, 7, 30, "alarm"),
    ("alarm na siódmą czterdzieści pięć jutro", 2, 7, 45, "alarm"),
    ("alarm na trzecią trzydzieści po południu w piątek", 5, 15, 30, "alarm"),
    ("alarm jutro na piątą nad ranem", 2, 5, 0, "alarm"),
    ("alarm jutro na ósmą dla dzieci", 2, 8, 0, "alarm dla dzieci"),
    ("alarm jutro na godzinę ósmą bez radia", 2, 8, 0, "alarm bez radia"),
    ("alarm jutro o godzinie siódmej proszę", 2, 7, 0, "alarm proszę"),
    ("alarm jutro kwadrans po siódmej żeby zdążyć", 2, 7, 15, "alarm żeby zdążyć"),
    ("alarm jutro o czwartej nad ranem", 2, 4, 0, "alarm"),
    ("alarm jutro na za kwadrans czwartą nad ranem", 2, 3, 45, "alarm"),
    ("alarm na czwartą trzydzieści nad ranem", 2, 4, 30, "alarm"),
    ("alarm o piątej piętnaście nad ranem", 2, 5, 15, "alarm"),
    ("alarm o 4 30 nad ranem", 2, 4, 30, "alarm"),
    ("alarm na szóstą nad ranem", 2, 6, 0, "alarm"),
    ("alarm na siódmą nad ranem", 2, 7, 0, "alarm"),
    ("alarm na szóstą nad ranem w sobotę", 6, 6, 0, "alarm"),
    ("alarm jutro siódma trzydzieści rano", 2, 7, 30, "alarm"),
    ("alarm jutro o dwudziestej drugiej trzydzieści wieczorem", 2, 22, 30, "alarm"),
    ("alarm jutro o 22 wieczorem", 2, 22, 0, "alarm"),
    ("alarm jutro o ósmej trzydzieści", 2, 8, 30, "alarm"),
    ("alarm w piątek o czternastej trzydzieści", 5, 14, 30, "alarm"),
    ("alarm jutro o siódmej dwadzieścia po południu", 2, 19, 20, "alarm"),
])
def test_a_dated_clock(text, day, hour, minute, rest, anchor):
    start = datetime(2026, 6, day, hour, minute)
    span = start, start + timedelta(minutes=1)
    got = extract_timespan(text, "pl", anchor)
    assert (_bounds(got.span), got.remainder) == (span, rest)
    assert [_bounds(m.span) for m in extract_timespans(text, "pl", anchor)] == [span]
    assert _bounds(extract_candidates(text, "pl", anchor)[0].span) == span
    event = extract_event(text, "pl", anchor)
    assert (event.span.start.datetime(), event.summary) == (start, rest)


@pytest.mark.parametrize("text,readings,rest", [
    # the next of the two twelve-hour readings, at 09:00, 14:00 and 22:00
    ("ustaw alarm na szóstą", [(1, 18, 0), (1, 18, 0), (2, 6, 0)], "ustaw alarm"),
    ("ustaw alarm na siedemnastą", [(1, 17, 0), (1, 17, 0), (2, 17, 0)], "ustaw alarm"),
    ("obudź mnie o piątej trzydzieści", [(1, 17, 30), (1, 17, 30), (2, 5, 30)],
     "obudź mnie"),
    ("ustaw budzik na siódmą trzydzieści rano", [(2, 7, 30)] * 3, "ustaw budzik"),
    ("zamów taksówkę na dwunastą do lekarza", [(1, 12, 0), (2, 0, 0), (2, 0, 0)],
     "zamów taksówkę do lekarza"),
    ("spotkanie na dziesiątą w biurze", [(1, 10, 0), (1, 22, 0), (1, 22, 0)],
     "spotkanie w biurze"),
])
def test_a_clock_with_no_day_is_the_next_one(text, readings, rest):
    for now, (day, hour, minute) in zip((9, 14, 22), readings):
        got = extract_timespan(text, "pl", datetime(2026, 6, 1, now))
        assert (got.span.start.datetime(), got.remainder) == (
            datetime(2026, 6, day, hour, minute), rest)


@HOURS
@pytest.mark.parametrize("text,rule", [
    ("codziennie na siódmą trzydzieści", "FREQ=DAILY;BYHOUR=7;BYMINUTE=30"),
    ("codziennie o siódmej trzydzieści", "FREQ=DAILY;BYHOUR=7;BYMINUTE=30"),
    ("codziennie o czwartej trzydzieści nad ranem", "FREQ=DAILY;BYHOUR=4;BYMINUTE=30"),
    ("w każdy wtorek na ósmą rano", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=8")])
def test_a_repeated_clock(text, rule, anchor):
    assert extract_recurrence(text, "pl", anchor).recurrence.to_string() == rule


ORDINALS = ("pierwszą drugą trzecią czwartą piątą szóstą siódmą ósmą dziewiątą dziesiątą "
            "jedenastą dwunastą").split()


@pytest.mark.parametrize("order", ["ustaw alarm {}", "{} ustaw alarm"])
@pytest.mark.parametrize("part,hours", [
    ("rano", [*range(1, 12)]),
    ("wieczorem", [*range(13, 24)]),
    ("po południu", [*range(13, 24), 12]),
    ("w nocy", [1, 2, 3, 4, 5, 18, 19, 20, 21, 22, 23, 0])])
def test_every_hour_with_its_part_of_the_day(part, hours, order):
    now = datetime(2026, 6, 1, 9)
    for number, hour in enumerate(hours, 1):
        want = datetime(2026, 6, 1, hour)
        want += timedelta(days=want < now)
        for said in (number, ORDINALS[number - 1]):
            got = extract_timespan(order.format(f"na {said} {part}"), "pl", now)
            assert (got.span.start.datetime(), got.remainder) == (want, "ustaw alarm"), said


@HOURS
@pytest.mark.parametrize("text,start,end", [
    ("jutro od czwartej do piątej nad ranem", 4, 5),
    ("jutro od 4 do 5 nad ranem", 4, 5),
    ("jutro od czwartej do piątej rano", 4, 5),
    pytest.param("jutro między czwartą a piątą nad ranem", 4, 5, marks=pytest.mark.xfail(
        strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2619"))])
def test_a_range_with_a_part_of_the_day(text, start, end, anchor):
    got = extract_timespan(text, "pl", anchor)
    assert _bounds(got.span) == (datetime(2026, 6, 2, start), datetime(2026, 6, 2, end, 1))


@HOURS
@pytest.mark.parametrize("text,day,hour,rest", [
    ("jutro o dziewiątej dwadzieścia osób przyjdzie na obiad", 2, 9,
     "dwadzieścia osób przyjdzie na obiad"),
    ("jutro o siódmej 30 minut jogi", 2, 7, "30 minut jogi"),
    ("jutro o ósmej dwie tabletki", 2, 8, "dwie tabletki"),
    ("jutro o ósmej dziesięć kropli do oczu", 2, 8, "dziesięć kropli do oczu"),
    ("jutro o ósmej 20 pompek", 2, 8, "20 pompek"),
    ("spotkanie o ósmej 15 czerwca", 15, 8, "spotkanie")])
def test_a_count_behind_the_hour_is_no_minute(text, day, hour, rest, anchor):
    got = extract_timespan(text, "pl", anchor)
    assert (got.span.start.datetime(), got.remainder) == (datetime(2026, 6, day, hour), rest)


@pytest.mark.parametrize("now,hour", [(9, 10), (14, 22)])
def test_a_morning_phrase_in_the_next_clause(now, hour):
    got = extract_timespan("o dziesiątej, nad ranem padało", "pl", datetime(2026, 6, 1, now))
    assert (got.span.start.datetime(), got.remainder) == (
        datetime(2026, 6, 1, hour), "nad ranem padało")


@HOURS
@pytest.mark.parametrize("text,hour,rest", [
    # the order "five to eight" has no reading of its own yet, and 05:08 is wrong
    ("alarm za pięć ósma rano", 8, "alarm za pięć"),
    ("kup 2 3 rano", 3, "kup 2"), ("pokój 7 8 rano", 8, "pokój 7")])
def test_the_number_before_the_hour_is_no_hour(text, hour, rest, anchor):
    got = extract_timespan(text, "pl", anchor)
    assert (got.span.start.datetime(), got.remainder) == (datetime(2026, 6, 2, hour), rest)


@HOURS
@pytest.mark.parametrize("text", [
    "odpowiedz na pierwszą i drugą wiadomość", "otwórz na drugą i trzecią stronę",
    "odpowiedz na piątą i szóstą wiadomość", "przejdź na pierwszą lub drugą stronę",
    "kliknij na pierwszą z listy", "kliknij na trzecią od góry", "zamień jedną na drugą",
    "przewróć naleśnik z jednej strony na drugą", "zmień piosenkę na trzecią",
    "ustaw minutnik na godzinę dziesięć", "na godzinę dwadzieścia",
    "mieszkam na piątym", "na siódmym w bloku", "przełącz na piąty", "bilety na szósty",
    "otwórz na piątej", "strony od piątej do dziesiątej",
    "tego popołudnia od drugiej do czwartej",
    "wjedź na piąte", "zupa na pierwsze, kotlet na drugie",
    "stolik na cztery osoby", "stolik na 9 osób", "ustaw głośność na 5",
    "ustaw głośność na zero", "ustaw głośność na siedem", "minutnik na 5 minut",
    "skręć na drugą stronę", "bilet na drugą klasę", "na pierwszą randkę",
    "na czwartą część filmu", "wizyta na piętnastego", "ustaw temperaturę na 21",
    "ustaw temperaturę na dwadzieścia dwa"])
def test_a_number_behind_na_is_no_clock(text, anchor):
    assert extract_timespan(text, "pl", anchor) is None


@pytest.mark.parametrize("text", [
    "wrócił piątego nad ranem", "z piątego na szóstego nad ranem",
    "o dwunastej trzydzieści siódmego maja", "urodziny o dwunastej trzydzieści siódmego maja",
    "po dziewiątej", "od dziewiątej"])
def test_no_reading(text):
    assert extract_timespan(text, "pl", datetime(2026, 6, 1, 9)) is None


@HOURS
@pytest.mark.parametrize("text,day", [
    ("jutro za pięć ósma rano", 2), ("jutro nad ranem", 2),
    ("we wtorek drugiego nad ranem", 2),
    ("stolik jutro na cztery osoby", 2), ("jutro spotkanie na piątym", 2), ("jutro na piątą dwadzieścia osób", 2),
    ("na pierwszą środę miesiąca", 3), ("na pierwszą sobotę czerwca", 6), ("bilet na piątego czerwca", 5)])
def test_the_day_stays_a_day(text, day, anchor):
    got = extract_timespan(text, "pl", anchor)
    assert _bounds(got.span) == (datetime(2026, 6, day), datetime(2026, 6, day + 1))


@HOURS
def test_the_morning_of_a_numbered_weekday(anchor):
    # 2 June 2026 is a Tuesday
    got = extract_timespan("we wtorek drugiego rano", "pl", anchor)
    assert _bounds(got.span) == (datetime(2026, 6, 2, 6), datetime(2026, 6, 2, 12))


@HOURS
def test_a_part_of_the_day_holds_the_locative(anchor):
    # a request of the MASSIVE sample
    got = extract_timespan("nastaw alarm na jutro na siódmej rano", "pl", anchor)
    assert got.span.start.datetime() == datetime(2026, 6, 2, 7)


@HOURS
def test_an_ordinal_of_two_words_with_minutes(anchor):
    got = extract_timespan("jutro na dwudziestą pierwszą trzydzieści", "pl", anchor)
    assert got.span.start.datetime() == datetime(2026, 6, 2, 21, 30)


@HOURS
@pytest.mark.parametrize("text", [
    "codziennie oprócz piątku {} rano", "nie w piątek, w sobotę {}",
    "7 czerwca, w niedzielę {}", "w sobotę {} do kina"])
def test_na_reads_as_o_beside_other_days(text, anchor):
    na, o = text.format("na siódmą"), text.format("o siódmej")
    spans = [[m.span for m in extract_timespans(t, "pl", anchor)] for t in (na, o)]
    assert spans[0] == spans[1]
    assert extract_recurrence(na, "pl", anchor) == extract_recurrence(o, "pl", anchor)
    assert extract_event(na, "pl", anchor).span == extract_event(o, "pl", anchor).span


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2595")
@HOURS
@pytest.mark.parametrize("text,hour", [
    ("alarm jutro na dwudziestą pierwszą", 21), ("alarm jutro na dwudziestą drugą", 22)])
def test_an_ordinal_of_two_words(text, hour, anchor):
    got = extract_timespan(text, "pl", anchor)
    assert got.span.start.datetime() == datetime(2026, 6, 2, hour)


@HOURS
def test_an_english_ordinal_is_no_minute(anchor):
    got = extract_timespan("tomorrow at eight thirtieth birthday party", "en", anchor)
    assert (got.span.start.datetime(), got.remainder) == (
        datetime(2026, 6, 2, 8), "thirtieth birthday party")
