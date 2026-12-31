"""The word for "from" between a day and a clock: nl "vanavond vanaf 20 uur" is
20:00 of that evening.

Anchors are Monday 1 June 2026 at 07:00, 14:00 and 22:00.  Tuesday is the 2nd
and Friday the 5th.
Issue: https://github.com/TigreGotico/chronologia/issues/2392
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan

ISSUE = "https://github.com/TigreGotico/chronologia/issues/2402"
HOURS = pytest.mark.parametrize("anchor", [7, 14, 22])


def _read(lang, text, anchor):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, anchor))
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@HOURS
@pytest.mark.parametrize("lang,text,day,hour,rest", [
    ("nl", "het concert is vanavond vanaf 20 uur", 1, 20, "het concert is"),
    ("nl", "morgen vanaf 9 uur ben ik vrij", 2, 9, "ben ik vrij"),
    ("nl", "vrijdag vanaf 20 uur", 5, 20, ""),
    ("de", "das konzert ist heute abend ab 20 uhr", 1, 20, "das konzert ist"),
    ("de", "heute abend ab 8 uhr", 1, 20, ""),
    ("de", "morgen ab 9 uhr bin ich frei", 2, 9, "bin ich frei"),
    ("de", "freitag ab 20 uhr", 5, 20, ""),
    ("da", "i morgen fra klokken 9", 2, 9, ""),
    ("sv", "konserten är ikväll från klockan 20", 1, 20, "konserten är"),
    ("hr", "koncert je sutra od 20 sati", 2, 20, "koncert je"),
    ("hr", "u petak od 20 sati", 5, 20, ""),
    ("cs", "koncert je dnes večer od 20 hodin", 1, 20, "koncert je"),
    ("cs", "zítra od 9 hodin", 2, 9, ""),
    ("sk", "koncert je dnes večer od 20 hodín", 1, 20, "koncert je"),
    ("pl", "koncert jest dziś wieczorem od 20:00", 1, 20, "koncert jest"),
    ("ru", "концерт сегодня вечером с 20:00", 1, 20, "концерт"),
    ("uk", "концерт сьогодні ввечері з 20:00", 1, 20, "концерт"),
    ("es", "mañana desde las 9", 2, 9, ""),
    ("es", "el concierto es esta noche desde las 8", 1, 20, "el concierto es"),
    ("ca", "demà des de les 9", 2, 9, ""),
])
def test_an_hour_behind_from(lang, text, day, hour, rest, anchor):
    start = datetime(2026, 6, day, hour)
    assert _read(lang, text, anchor) == (start, start + timedelta(minutes=1), rest)


@pytest.mark.parametrize("anchor,day", [(7, 1), (14, 1), (22, 2)])
def test_a_plain_evening_is_the_next_one(anchor, day):
    start = datetime(2026, 6, day, 20)
    assert _read("hr", "koncert je navečer od 20 sati", anchor) == (
        start, start + timedelta(minutes=1), "koncert je")


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "heute abend von 8 bis 10 uhr", (1, 20, 0), (1, 22, 1)),
    ("it", "il concerto è stasera dalle 20 alle 22", (1, 20, 0), (1, 22, 1)),
    ("de", "der zug fährt morgen von berlin um 9 uhr", (2, 9, 0), (2, 9, 1)),
])
def test_a_range_keeps_its_reading(lang, text, start, end, anchor):
    assert _read(lang, text, anchor)[:2] == (
        datetime(2026, 6, *start), datetime(2026, 6, *end))


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("ru", "репетиция сегодня с часу до трёх часов дня"),
    ("hr", "koncert je sutra od 20 do 22 sata"),
])
def test_an_unread_range_gives_none_of_its_ends(lang, text, anchor):
    start, end, _ = _read(lang, text, anchor)
    assert end - start == timedelta(days=1)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "von montag bis freitag ab 9 uhr", 1, 6),
    ("de", "jeden tag bis freitag ab 9 uhr", 5, 6),
    ("nl", "van maandag tot en met vrijdag vanaf 9 uur", 1, 6),
    ("cs", "od pondělí do pátku od 9 hodin", 1, 6),
    ("ru", "с понедельника по пятницу с 9:00", 1, 6),
    ("es", "de lunes a viernes desde las 9:00", 1, 6),
    ("es", "del 1 al 5 de junio desde las 9:00", 1, 6),
    ("it", "dal 1 al 5 giugno dalle 9:00", 1, 6),
    ("de", "im juni ab 9 uhr geöffnet", 1, 31),
    ("nl", "in juni vanaf 9 uur open", 1, 31),
    ("cs", "v červnu od 9 hodin", 1, 31),
])
def test_days_with_an_opening_hour(lang, text, start, end, anchor):
    assert _read(lang, text, anchor)[:2] == (
        datetime(2026, 6, start), datetime(2026, 6, 1) + timedelta(days=end - 1))


@pytest.mark.parametrize("lang,text", [
    ("de", "bis freitag ab 9 uhr"),
    ("cs", "do pátku od 9 hodin"),
    ("es", "hasta el viernes desde las 9:00"),
])
def test_until_a_day_with_an_opening_hour(lang, text):
    assert _read(lang, text, 9)[:2] == (
        datetime(2026, 6, 1, 9), datetime(2026, 6, 6))


# Said at 14:00, "today from 9" can be the shop that opened in the morning or the
# evening that comes: no source settles it, so the sentence is the day (#2229).
@pytest.mark.parametrize("anchor", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("nl", "de winkel is vandaag vanaf 9 uur open"),
    ("nl", "vandaag vanaf half negen"),
    ("nl", "vandaag vanaf 2 uur rijden"),
    ("de", "der laden hat heute ab 9 uhr geöffnet"),
    ("de", "der laden hat heute ab 9:30 geöffnet"),
    ("es", "la tienda está abierta hoy desde las 9"),
    ("ca", "la botiga està oberta avui des de les 9"),
    ("it", "il negozio è aperto oggi dalle 9:00"),
    ("da", "butikken er åben i dag fra klokken 9"),
    ("sv", "affären är öppen idag från klockan 9"),
    ("nb", "butikken er åpen i dag fra klokken 9"),
    ("pl", "sklep czynny dziś od 9:00"),
    ("ru", "магазин открыт сегодня с 9:00"),
    ("uk", "магазин відчинено сьогодні з 9:00"),
    ("cs", "dnes od 9 hodin otevřeno"),
    ("sk", "dnes od 9 hodín otvorené"),
    ("hr", "trgovina je otvorena danas od 9 sati"),
    ("sr", "продавница је отворена данас од 9 часова"),
    ("bg", "магазинът е отворен днес от 9 часа"),
])
def test_today_from_an_hour_of_two_halves(lang, text, anchor):
    assert _read(lang, text, anchor)[:2] == (
        datetime(2026, 6, 1), datetime(2026, 6, 2))


@pytest.mark.parametrize("anchor", [9, 14, 22])
@pytest.mark.parametrize("lang,text,hour", [
    ("nl", "de winkel is vandaag vanaf 13 uur open", 13),
    ("de", "heute ab 20 uhr", 20),
    ("de", "heute ab 9 uhr abends", 21),
    ("pl", "sklep czynny dziś od 09:00", 9),
    ("ru", "магазин открыт сегодня с 20:00", 20),
    ("cs", "dnes od 20 hodin", 20),
    ("hr", "trgovina je otvorena danas od 20 sati", 20),
    ("sv", "affären är öppen idag från klockan 20", 20),
])
def test_today_from_an_hour_of_one_half(lang, text, hour, anchor):
    assert _read(lang, text, anchor)[0] == datetime(2026, 6, 1, hour)


def test_a_rule_until_a_day_keeps_its_hour():
    rule = extract_recurrence("bis freitag täglich ab 9 uhr", "de",
                              datetime(2026, 6, 1, 14))[0]
    assert (rule.freq, rule.byhour, rule.until) == (
        "DAILY", (9,), datetime(2026, 6, 5, 9))


# the band of these nights ends in the morning, and "tonight" of a word of its
# own reads as that band
@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("ru", "сегодня ночью с 23:00", (1, 0), (2, 0)),
    ("de", "heute abend ab 1 uhr", (1, 0), (2, 0)),
    ("es", "esta noche desde las 1:00", (1, 20), (2, 0)),
])
def test_a_part_of_the_day_that_does_not_hold_the_hour(
        lang, text, start, end, anchor):
    assert _read(lang, text, anchor)[:2] == (
        datetime(2026, 6, *start), datetime(2026, 6, *end))


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("de", "heute nacht ab 1 uhr"),
    ("nl", "vannacht vanaf 1 uur"),
])
def test_a_small_hour_of_the_night(lang, text, anchor):
    assert _read(lang, text, anchor)[0] == datetime(2026, 6, 2, 1)


# an hour that is a clock with no other word: "from", "around" are not enough
@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE)
@pytest.mark.parametrize("lang,text,day,hour", [
    ("en", "the concert is tonight from 8", 1, 20),
    ("en", "the concert is tonight around 8", 1, 20),
    ("en", "tomorrow from 9 i am free", 2, 9),
    ("nl", "het concert is vanavond rond 20 uur", 1, 20),
    ("it", "il concerto è stasera dalle 20", 1, 20),
    ("it", "domani dalle 9 sono libero", 2, 9),
    ("pt", "o concerto é hoje à noite a partir das 20 horas", 1, 20),
    ("pl", "jutro od godziny 9", 2, 9),
    ("ru", "завтра с 9 утра", 2, 9),
    ("sl", "koncert je danes zvečer od 20 ure", 1, 20),
])
def test_a_bare_hour_behind_from(lang, text, day, hour):
    assert _read(lang, text, 9)[0] == datetime(2026, 6, day, hour)


@pytest.mark.parametrize("lang,text,day,hour", [
    ("de", "heute nacht um 23 uhr", 1, 23),
    ("de", "freitag nacht um 22 uhr", 5, 22),
    ("nl", "vannacht om 23 uur", 1, 23),
    ("sv", "i natt klockan 23", 1, 23),
    ("fr", "cette nuit à 23 heures", 1, 23),
    ("de", "wartung heute nacht ab 23 uhr", 1, 23),
    ("de", "freitag nacht ab 23 uhr", 5, 23),
    ("sv", "i natt från klockan 23", 1, 23),
    ("nl", "vannacht vanaf 23 uur", 1, 23),
])
def test_a_late_hour_of_the_night(lang, text, day, hour):
    assert _read(lang, text, 14)[0] == datetime(2026, 6, day, hour)


@pytest.mark.xfail(strict=True, raises=AttributeError, reason="https://github.com/TigreGotico/chronologia/issues/2470")
@pytest.mark.parametrize("lang,text,day,hour", [
    ("ru", "сегодня ночью в 23:00", 1, 23),
])
def test_a_late_hour_of_a_russian_night(lang, text, day, hour):
    assert _read(lang, text, 14)[0] == datetime(2026, 6, day, hour)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2471")
@pytest.mark.parametrize("lang,text", [
    ("cs", "od 20 hodin v pátek"),
    ("pl", "od 20:00 w piątek"),
    ("ru", "с 20:00 в пятницу"),
    ("es", "desde las 20:00 el viernes"),
])
def test_from_an_hour_and_then_the_day(lang, text):
    assert _read(lang, text, 14)[0] == datetime(2026, 6, 5, 20)
