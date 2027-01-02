"""A clock with a "<city> time" phrase is aware, in the city's IANA zone.

The gold instant is zoneinfo arithmetic on the wall time and the zone; the
offset is the one on the target date, so DST applies.  A city word with no
"time" cue does not change the zone.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

SUMMER = datetime(2017, 6, 27, 13, 4)
WINTER = datetime(2017, 1, 10, 13, 4)


def _utc(anchor, day, hour, zone):
    wall = datetime(anchor.year, anchor.month, anchor.day + day, hour, tzinfo=ZoneInfo(zone))
    return wall.astimezone(timezone.utc)


# (lang, text, anchor, days after the anchor day, wall hour, IANA zone)
_ROWS = [
    ("en", "the call is at 3 pm New York time", SUMMER, 0, 15, "America/New_York"),
    ("en", "the call is at 2 pm Los Angeles time", SUMMER, 0, 14, "America/Los_Angeles"),
    ("en", "the review starts at 6 pm London time", SUMMER, 0, 18, "Europe/London"),
    ("en", "we dial in at 7 pm Tokyo time", SUMMER, 0, 19, "Asia/Tokyo"),
    ("en", "the briefing is at 9 pm Sydney time", SUMMER, 0, 21, "Australia/Sydney"),
    ("en", "the call is at 3 pm New York time", WINTER, 0, 15, "America/New_York"),
    ("en", "the briefing is at 9 pm Sydney time", WINTER, 0, 21, "Australia/Sydney"),
    ("en", "the review starts at 6 pm London time", WINTER, 0, 18, "Europe/London"),
    ("en", "the call is at 9 am New York time", SUMMER, 1, 9, "America/New_York"),
    ("pt", "a reunião é às 15h, hora de Nova Iorque", SUMMER, 0, 15, "America/New_York"),
    ("pt", "a reunião começa às 21h, horário de Moscou", SUMMER, 0, 21, "Europe/Moscow"),
    ("pt", "a reunião começa às 18h no horário de Londres", SUMMER, 0, 18, "Europe/London"),
    ("es", "la llamada es a las 16:00, hora de Nueva York", SUMMER, 0, 16, "America/New_York"),
    ("fr", "la réunion commence à 19 h, heure de Sydney", SUMMER, 0, 19, "Australia/Sydney"),
    ("it", "la riunione è fissata alle 16 ora di Mosca", SUMMER, 0, 16, "Europe/Moscow"),
    ("de", "das Treffen beginnt um 18 Uhr Londoner Zeit", SUMMER, 0, 18, "Europe/London"),
    ("de", "das Treffen beginnt um 15 Uhr Los-Angeles-Zeit", SUMMER, 0, 15, "America/Los_Angeles"),
    ("de", "das Treffen beginnt um 20 Uhr Tokyoter Zeit", SUMMER, 0, 20, "Asia/Tokyo"),
    ("de", "das Treffen beginnt um 18 Uhr New-Yorker Zeit", SUMMER, 0, 18, "America/New_York"),
    ("nl", "de vergadering begint om 16 uur New Yorkse tijd", SUMMER, 0, 16, "America/New_York"),
    ("nl", "de vergadering begint om 18 uur Londense tijd", SUMMER, 0, 18, "Europe/London"),
    ("nl", "de vergadering begint om 20 uur Sydney-tijd", SUMMER, 0, 20, "Australia/Sydney"),
    ("da", "mødet starter klokken 14 Los Angeles-tid", SUMMER, 0, 14, "America/Los_Angeles"),
    ("da", "mødet starter klokken 20 Tokyo-tid", SUMMER, 0, 20, "Asia/Tokyo"),
    ("hr", "sastanak je u 18 sati po londonskom vremenu", SUMMER, 0, 18, "Europe/London"),
    ("hr", "sastanak je u 18 sati po njujorškom vremenu", WINTER, 0, 18, "America/New_York"),
    ("hr", "sutra u 9 sati po tokijskom vremenu", SUMMER, 1, 9, "Asia/Tokyo"),
    ("hr", "od 18 do 20 sati po londonskom vremenu", SUMMER, 0, 18, "Europe/London"),
    ("sr", "sastanak je u 18 sati po londonskom vremenu", SUMMER, 0, 18, "Europe/London"),
    ("sr", "састанак је у 18 сати по њујоршком времену", SUMMER, 0, 18, "America/New_York"),
    ("sr", "sutra u 9 sati po moskovskom vremenu", SUMMER, 1, 9, "Europe/Moscow"),
    ("bg", "срещата е в 18 часа лондонско време", SUMMER, 0, 18, "Europe/London"),
    ("bg", "срещата е в 18 часа по нюйоркско време", WINTER, 0, 18, "America/New_York"),
    ("bg", "утре в 9 часа токийско време", SUMMER, 1, 9, "Asia/Tokyo"),
    ("cs", "schůzka je v 18 hodin londýnského času", SUMMER, 0, 18, "Europe/London"),
    ("cs", "schůzka je v 18 hodin newyorského času", WINTER, 0, 18, "America/New_York"),
    ("cs", "zítra v 9 hodin tokijského času", SUMMER, 1, 9, "Asia/Tokyo"),
    # a part of the day in front, and the clock with its zone further on
    ("hr", "sutra navečer imamo sastanak u devet sati navečer po londonskom vremenu",
     SUMMER, 1, 21, "Europe/London"),
    ("sr", "uveče imamo sastanak u deset sati uveče po londonskom vremenu",
     SUMMER, 0, 22, "Europe/London"),
    ("sr", "sutra uveče imamo sastanak u deset sati po londonskom vremenu",
     SUMMER, 1, 22, "Europe/London"),
    ("bg", "тази вечер имаме среща в девет часа вечерта лондонско време",
     SUMMER, 0, 21, "Europe/London"),
    ("cs", "dnes večer máme schůzku v deset hodin večer londýnského času",
     SUMMER, 0, 22, "Europe/London"),
]


@pytest.mark.parametrize("lang,text,anchor,day,hour,zone", _ROWS)
def test_city_time_is_the_city_instant(lang, text, anchor, day, hour, zone):
    start = extract_timespan(text, lang, anchor).span.start
    assert start.tzinfo is not None, text
    assert start.astimezone(timezone.utc) == _utc(anchor, day, hour, zone)


def test_new_york_summer_offset_is_edt():
    start = extract_timespan("at 3 pm New York time", "en", SUMMER).span.start
    assert start.astimezone(timezone.utc).hour == 19


# no zone cue: the city word leaves the clock naive
@pytest.mark.parametrize("lang,text", [
    ("en", "I flew to New York at 3 pm"),
    ("en", "3pm Berlin"),
    ("pt", "voei para Londres às 15h"),
    ("de", "ich fliege um 15 Uhr nach London"),
    ("hr", "u 18 sati u Londonu"),
    ("hr", "let za London u 18 sati"),
    ("hr", "vlak za Split u 18 sati"),
    ("hr", "Bar otvara u 18 sati"),
    ("hr", "Nica slavi rođendan u 18 sati"),
    ("hr", "Pariz u 18 sati"),
    ("hr", "Brno u petak u 18 sati"),
    ("hr", "rimskom cestom u 18 sati"),
    ("hr", "u 18 sati po rimskom pravu"),
    ("hr", "u 18 sati po lošem vremenu"),
    ("hr", "predavanje u 18 sati o rimskom vremenu"),
    # only the "po" phrase is listed
    ("hr", "u 18 sati londonsko vrijeme"),
    ("sr", "u 18 sati u Londonu"),
    ("sr", "voz za Bar u 18 sati"),
    ("sr", "u 18 sati po lošem vremenu"),
    ("sr", "u 18 sati londonsko vreme"),
    ("bg", "в 18 часа в Лондон"),
    ("bg", "Ница в 18 часа"),
    ("bg", "бар Мост в 18 часа"),
    ("bg", "в 18 часа лошо време"),
    ("bg", "лекция в 18 часа за римско време"),
    ("cs", "v 18 hodin v Londýně"),
    ("cs", "vlak do Brna v 18 hodin"),
    ("cs", "Most v 18 hodin"),
    ("cs", "v 18 hodin volného času"),
    ("cs", "zbytek římského času v 18 hodin"),
])
def test_city_without_time_cue_stays_naive(lang, text):
    assert extract_timespan(text, lang, SUMMER).span.start.tzinfo is None


# no clock: a city time phrase alone is no date
@pytest.mark.parametrize("lang,text", [
    ("en", "what is New York time like"),
    ("es", "no sé la hora de Londres"),
    ("hr", "živim po londonskom vremenu"),
    ("hr", "koje je londonsko vrijeme"),
    ("sr", "po londonskom vremenu"),
    ("bg", "лондонско време"),
    ("cs", "kolik je londýnského času"),
])
def test_city_time_without_clock_is_no_date(lang, text):
    assert extract_timespan(text, lang, SUMMER) is None


# the bare hour: "u dva" is 14:00, and the zone changes only the offset
@pytest.mark.xfail(strict=True, reason="#1482: a clock with a zone keeps the hour as written")
@pytest.mark.parametrize("lang,text,hour", [
    ("en", "the meeting starts at two London time", 14),
    ("sr", "sastanak počinje u dva po londonskom vremenu", 14),
    ("sr", "pozvaću te u deset po londonskom vremenu", 22),
])
def test_a_bare_hour_is_the_next_one(lang, text, hour):
    start = extract_timespan(text, lang, SUMMER).span.start
    assert start.astimezone(timezone.utc) == _utc(SUMMER, 0, hour, "Europe/London")


@pytest.mark.parametrize("lang,text", [
    ("hr", "sastanak je u 18 sati po londonskom vremenu"),
    ("sr", "састанак је у 18 сати по лондонском времену"),
    ("bg", "срещата е в 18 часа лондонско време"),
    ("cs", "schůzka je v 18 hodin londýnského času"),
])
def test_the_other_readers_give_the_same_instant(lang, text):
    gold = _utc(SUMMER, 0, 18, "Europe/London")
    for found in (extract_timespans(text, lang, SUMMER)[0],
                  extract_candidates(text, lang, SUMMER)[0],
                  extract_event(text, lang, SUMMER)):
        assert found.span.start.astimezone(timezone.utc) == gold


# a rule holds no zone, so the city phrase is read and its offset is lost
@pytest.mark.parametrize("lang,text", [
    ("en", "every day at 6 pm London time"),
    ("hr", "svaki dan u 18 sati po londonskom vremenu"),
    ("sr", "сваки дан у 18 сати по лондонском времену"),
    ("bg", "всеки ден в 18 часа лондонско време"),
    ("cs", "každý den v 18 hodin londýnského času"),
])
def test_a_rule_keeps_the_wall_clock(lang, text):
    rule, rest = extract_recurrence(text, lang, SUMMER)
    assert (rule.to_string(), rest) == ("FREQ=DAILY;BYHOUR=18", "")
