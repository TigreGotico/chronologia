"""Dutch "11.00 uur" and "11.00 uur CET": the dotted clock beside "uur".

Anchor Tuesday 2017-06-27 13:04.  CET is UTC+01:00, so an expected UTC
instant is the written hour minus one.  A price, a version or a count that
shares the digit shape "11.00" must stay unread.
"""
from datetime import datetime, timedelta, timezone

import pytest

from ._corpus import parse, span


def utc(text):
    return span(text).start.datetime().astimezone(timezone.utc).replace(tzinfo=None)


@pytest.mark.parametrize("text,expected", [
    ("De persconferentie wordt om 11.00 uur CET live uitgezonden.", datetime(2017, 6, 28, 10, 0)),
    ("De livestream begint om 20.00 uur CET, dus zet koffie.", datetime(2017, 6, 27, 19, 0)),
    ("De uitzending begint pas om 17.00 uur CET.", datetime(2017, 6, 27, 16, 0)),
    ("De uitzending is om 17.00 uur CET live te volgen.", datetime(2017, 6, 27, 16, 0)),
    ("om 11.00 uur CEST", datetime(2017, 6, 28, 9, 0)),
])
def test_dotted_clock_uur_with_zone(text, expected):
    assert utc(text) == expected


def test_dotted_clock_uur_after_om_without_zone():
    assert span("om 9.30 uur").start.datetime() == datetime(2017, 6, 28, 9, 30)


@pytest.mark.parametrize("text", [
    "Dat kost 11.00 euro per stuk.",
    "Het saldo is € 11.00",
    "Versie 11.00 is uit.",
    "Er kwamen 11.000 mensen naar het concert.",
    "Zij liep 11.00 km.",
    "Ik werk 8.00 uur per dag.",
    "De klus duurde 11.00 uur.",
    "Het kost 11.00 uur.",
])
def test_digits_of_a_clock_stay_unread_without_uur(text):
    assert parse(text) is None


@pytest.mark.parametrize("text,hour,offset_h", [
    ("De persconferentie van de burgemeester wordt om 13.00 uur EST live uitgezonden.", 13, -5),
    ("De live-uitzending begint om 21.00 uur EST, dus zet alvast een pot koffie klaar.", 21, -5),
    ("De persconferentie van de minister wordt om 14.00 uur JST live uitgezonden.", 14, 9),
    ("De livestream van het concert begint pas om 17.00 uur JST.", 17, 9),
    ("Het gesprek met onze Australische partners om 22.00 uur Sydneyse tijd begint.", 22, 10),
    ("Het overleg met onze partners om 11.00 uur Tokiose tijd begint.", 11, 9),
])
def test_dotted_clock_uur_keeps_its_zone(text, hour, offset_h):
    start = span(text).start.datetime()
    assert (start.hour, start.utcoffset()) == (hour, timedelta(hours=offset_h))
