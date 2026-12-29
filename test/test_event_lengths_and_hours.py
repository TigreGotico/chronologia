"""The length and the hours of the first event in a text with two days.

Expected values are counted by hand from Monday 1 June 2026: 5 June is the
Friday, 6 June the Saturday.
"""
from datetime import date, datetime, timedelta

import pytest

from chronologia import extract_event, extract_recurrence


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _span(event):
    return event.span.start_datetime, event.span.end_datetime


HOURS = pytest.mark.parametrize("hour", [9, 14, 22])
FRIDAY_AT_9 = _june(5, 9), _june(5, 10)


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("en", "yoga friday at 9 for an hour and saturday at 10 for two hours"),
    ("de", "yoga am freitag um 9 uhr für eine stunde und am samstag um 10 uhr "
           "für zwei stunden"),
    ("es", "yoga el viernes a las 9 durante una hora y el sábado a las 10 "
           "durante dos horas"),
    ("fr", "yoga vendredi à 9h pendant une heure et samedi à 10h pendant deux "
           "heures"),
    ("pt", "yoga sexta às 9 durante uma hora e sábado às 10 durante duas horas"),
])
def test_an_event_has_the_length_of_its_own_date(lang, text, hour):
    event = extract_event(text, lang, _june(1, hour, 30))
    assert _span(event) == FRIDAY_AT_9
    assert event.duration == timedelta(hours=1)
    assert event.summary.startswith("yoga")


def test_the_length_of_the_second_event_stays_in_the_text():
    event = extract_event(
        "yoga friday at 9 for an hour and saturday at 10 for two hours", "en",
        _june(1))
    assert event.summary == "yoga and saturday at 10 for 2 hours"


@pytest.mark.parametrize("text,start,length", [
    ("yoga friday at 9 for one hour and thirty minutes", _june(5, 9), 90),
    ("yoga for an hour friday at 9 and saturday at 10", _june(5, 9), 60),
    # one length behind two events can be for both
    ("yoga friday at 9 and saturday at 10 for two hours", _june(5, 9), 120),
    # the second date is a topic, and the length is for the meeting
    ("meet tomorrow at 9 about the friday 10 am call for 30 minutes",
     _june(2, 9), 30),
])
def test_one_length_is_for_the_first_event(text, start, length):
    event = extract_event(text, "en", _june(1, 9, 30))
    assert _span(event) == (start, start + timedelta(minutes=length))


@pytest.mark.xfail(strict=True, reason="#2238")
@pytest.mark.parametrize("text", [
    "yoga every friday at 9 for an hour and saturday at 10 for two hours",
    "yoga friday at 9 for an hour and next week for two hours",
    "yoga for an hour friday at 9 and for two hours saturday at 10",
])
def test_two_lengths_do_not_add_up(text):
    assert extract_event(text, "en", _june(1)).duration == timedelta(hours=1)


@HOURS
@pytest.mark.parametrize("lang,text,days", [
    ("en", "yoga every friday from 7 to 9 pm", "FR"),
    ("en", "yoga from 7 to 9 pm on fridays", "FR"),
    ("en", "from 7 to 9 pm on friday and saturday", "FR,SA"),
    ("en", "yoga from 7 pm to 9 pm on friday and saturday", "FR,SA"),
    ("en", "yoga on friday and saturday from 7 to 9 pm", "FR,SA"),
    ("en", "yoga every friday between 7 and 9 pm", "FR"),
    ("en", "yoga every friday from 7 to 9 in the evening", "FR"),
    ("de", "yoga von 19 bis 21 uhr am freitag und samstag", "FR,SA"),
    ("de", "yoga jeden freitag von 7 bis 9 uhr abends", "FR"),
    ("nl", "yoga elke vrijdag van 7 tot 9 uur 's avonds", "FR"),
    ("fr", "yoga chaque vendredi de 7 à 9 heures du soir", "FR"),
    ("es", "yoga cada viernes de 7 a 9 de la tarde", "FR"),
    ("es", "yoga de 19:00 a 21:00 los viernes y sábados", "FR,SA"),
    ("nl", "yoga van 19 tot 21 uur op vrijdag en zaterdag", "FR,SA"),
    ("fr", "yoga chaque vendredi de 19h à 21h", "FR"),
    ("it", "yoga ogni venerdì dalle 19 alle 21", "FR"),
])
def test_a_rule_has_the_hours_of_its_range(lang, text, days, hour):
    anchor = _june(1, hour, 30)
    rule = extract_recurrence(text, lang, anchor).recurrence
    assert rule.to_string() == f"FREQ=WEEKLY;BYDAY={days};BYHOUR=19"
    # an hour range ends one minute after its last hour
    assert _span(extract_event(text, lang, anchor)) == (
        _june(5, 19), _june(5, 21, 1))


@pytest.mark.parametrize("text,start,end", [
    ("party every friday from 10 pm to 2 am", _june(5, 22), _june(6, 2, 1)),
    ("market every saturday from 10 am to 2 pm", _june(6, 10), _june(6, 14, 1)),
    ("class every friday from 7 to 9", _june(5, 7), _june(5, 9, 1)),
])
def test_the_end_of_the_hours_of_a_rule(text, start, end):
    assert _span(extract_event(text, "en", _june(1, 14, 30))) == (start, end)


def test_a_length_goes_before_the_hours_of_a_rule():
    event = extract_event("yoga every friday from 7 to 9 pm for 30 minutes",
                          "en", _june(1))
    assert _span(event) == (_june(5, 19), _june(5, 19, 30))


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "lunch every friday from 12 to 1", (12, 0), (13, 1)),
    ("en", "lunch every friday between 12 and 1", (12, 0), (13, 1)),
    ("en", "lunch from 12 to 1 on fridays", (12, 0), (13, 1)),
    ("en", "class every friday from 12 to 5", (12, 0), (17, 1)),
    ("en", "lunch every friday from 12:30 to 1:30", (12, 30), (13, 31)),
    ("de", "mittagessen jeden freitag von 12 bis 1 uhr", (12, 0), (13, 1)),
    ("nl", "lunch elke vrijdag van 12 tot 1 uur", (12, 0), (13, 1)),
    ("es", "comida cada viernes de 12 a 2", (12, 0), (14, 1)),
    ("it", "pranzo ogni venerdì dalle 12 alle 2", (12, 0), (14, 1)),
    ("en", "shift every friday from 12 to 8 am", (0, 0), (8, 1)),
])
def test_a_rule_from_twelve(lang, text, start, end, hour):
    anchor = _june(1, hour, 30)
    rule = extract_recurrence(text, lang, anchor).recurrence
    assert rule.byhour == (start[0],)
    assert _span(extract_event(text, lang, anchor)) == (
        _june(5, *start), _june(5, *end))


@pytest.mark.parametrize("text,length", [
    ("yoga vrijdag om 9 uur voor een uur en zaterdag om 10 uur voor twee uur", 1),
    ("yoga vrijdag om 9 uur voor twee uur en zaterdag om 10 uur voor een uur", 2),
])
def test_dutch_voor_before_each_length(text, length):
    assert _span(extract_event(text, "nl", _june(1, 9, 30))) == (
        _june(5, 9), _june(5, 9 + length))


@pytest.mark.parametrize("text", ["every day", "every friday"])
def test_a_rule_with_no_hours_takes_a_date_as_anchor(text):
    assert extract_event(text, "en", date(2026, 6, 1)).recurrence is not None


@pytest.mark.xfail(strict=True, reason="#2329")
def test_a_count_behind_a_rule_is_no_range_of_hours():
    rule = extract_recurrence("every tuesday from 5 to 10 people come", "en",
                              _june(1)).recurrence
    assert rule.byhour == ()


@HOURS
@pytest.mark.parametrize("lang,text,start,end,summary", [
    ("nl", "bel ons morgen tussen 12 en 1 uur", 12, 13, "bel ons"),
    ("nl", "bel ons morgen van 12 tot 1 uur", 12, 13, "bel ons"),
    ("nl", "vergadering morgen van 9 tot 11 uur", 9, 11, "vergadering"),
    ("cs", "schůzka zítra od 9 do 5 hodin odpoledne", 9, 17, "schůzka"),
    ("cs", "schůzka zítra od 12 do 2 hodiny", 12, 14, "schůzka"),
    ("cs", "schůzka zítra od 9 do 12 hodin odpoledne", 9, 12, "schůzka"),
    ("sk", "stretnutie zajtra od 9 do 5 hodín popoludní", 9, 17, "stretnutie"),
    ("sk", "stretnutie zajtra od 9 do 12 hodín", 9, 12, "stretnutie"),
    ("bg", "среща утре от 9 до 5 часа следобед", 9, 17, "среща"),
    ("hr", "sastanak sutra od 9 do 5 sati popodne", 9, 17, "sastanak"),
    ("sr", "састанак сутра од 9 до 5 сати поподне", 9, 17, "састанак"),
])
def test_the_hour_that_a_range_ends_on_is_no_length(lang, text, start, end,
                                                    summary, hour):
    event = extract_event(text, lang, _june(1, hour, 30))
    assert _span(event) == (_june(2, start), _june(2, end, 1))
    assert event.duration is None
    assert event.summary == summary


@HOURS
@pytest.mark.parametrize("lang,text,start,length", [
    ("en", "meeting tomorrow from 14:00 to 15:00 for 3 hours", 14, 3),
    ("nl", "vergadering morgen van 14 tot 16, 2 uur", 14, 2),
    ("nl", "vergadering morgen van 14 tot 16 (2 uur)", 14, 2),
    ("cs", "schůzka zítra ve 14 hodin na 2 hodiny", 14, 2),
])
def test_a_length_that_is_said_stays(lang, text, start, length, hour):
    event = extract_event(text, lang, _june(1, hour, 30))
    assert event.span.start_datetime == _june(2, start)
    assert event.duration == timedelta(hours=length)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("nl", "yoga elke vrijdag van 9 tot 6 uur 's avonds", 9, (18, 1)),
    # the end is not read, so the event has the default hour
    ("nl", "yoga elke vrijdag van 10 tot 2 uur 's nachts", 10, (11, 0)),
    ("ru", "каждую пятницу с 9 до 6 часов вечера", 9, (18, 1)),
    ("cs", "každý pátek od 9 do 6 hodin večer", 9, (18, 1)),
    ("gl", "todos os venres de 9 a 8 da noite", 9, (20, 1)),
])
def test_a_part_of_the_day_moves_no_start_past_midnight(lang, text, start, end, hour):
    anchor = _june(1, hour, 30)
    assert extract_recurrence(text, lang, anchor).recurrence.byhour == (start,)
    assert _span(extract_event(text, lang, anchor)) == (
        _june(5, start), _june(5, *end))


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("en", "every friday from 10 pm to 2 am"),
    ("en", "every friday from 22:00 to 02:00"),
    ("de", "jeden freitag von 22 bis 2 uhr"),
])
def test_a_start_with_its_own_half_runs_past_midnight(lang, text, hour):
    anchor = _june(1, hour, 30)
    assert extract_recurrence(text, lang, anchor).recurrence.byhour == (22,)
    assert _span(extract_event(text, lang, anchor)) == (
        _june(5, 22), _june(6, 2, 1))


@HOURS
def test_russian_hours_past_midnight_keep_their_start(hour):
    rule = extract_recurrence("каждую пятницу с 10 вечера до 2 ночи", "ru",
                              _june(1, hour, 30)).recurrence
    assert rule.byhour == (22,)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("nl", "van vrijdag 9 uur tot zaterdag 17 uur", (5, 9), (6, 17, 1)),
    ("nl", "congres van vrijdag 18 uur tot zaterdag 12 uur", (5, 18), (6, 12, 1)),
    ("fr", "de vendredi 18 heures à dimanche 12 heures", (5, 18), (7, 12, 1)),
    ("cs", "od pátku 9 hodin do soboty 17 hodin", (5, 9), (6, 17, 1)),
    ("bg", "от петък 9 часа до събота 17 часа", (5, 9), (6, 17, 1)),
    ("hu", "péntek 9 óra és szombat 17 óra között", (5, 9), (6, 17, 1)),
])
def test_the_hour_words_of_two_dates_are_no_length(lang, text, start, end, hour):
    event = extract_event(text, lang, _june(1, hour, 30))
    assert _span(event) == (_june(*start), _june(*end))


@HOURS
@pytest.mark.parametrize("lang,text,start", [
    ("tr", "her cuma saat 12 ile 1 arasında", 12),
    ("fr", "déjeuner tous les vendredis entre midi et 1h", 12),
    ("en", "work every friday from 9:00 to 5:00", 9),
])
def test_an_end_in_the_wrong_half_gives_no_width(lang, text, start, hour):
    assert _span(extract_event(text, lang, _june(1, hour, 30))) == (
        _june(5, start), _june(5, start + 1))
