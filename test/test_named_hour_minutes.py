"""Minutes beside a named hour, and clock ranges in mid-sentence.

Anchor Tuesday 2017-06-27 09:04.  The values are clock arithmetic: "midi
vingt" is 12:20, "dez para a meia-noite" 23:50, "três quartos para as
quatro" 15:15.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan

ANCHOR = datetime(2017, 6, 27, 9, 4)


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    start = got.span.start.datetime()
    return (start.hour, start.minute), got.remainder


@pytest.mark.parametrize("lang,text,expected", [
    # #1775
    ("fr", "à minuit cinq", (0, 5)),
    ("fr", "à midi vingt", (12, 20)),
    ("fr", "à midi quarante-cinq", (12, 45)),
    ("it", "a mezzanotte e cinque", (0, 5)),
    ("it", "a mezzogiorno e venti", (12, 20)),
    # #1408
    ("pt-PT", "dez para a meia-noite", (23, 50)),
    ("pt-PT", "um quarto para a meia-noite", (23, 45)),
    ("pt-PT", "dez para o meio-dia", (11, 50)),
    ("pt-PT", "meio-dia menos dez", (11, 50)),
    ("pt-PT", "meio-dia menos cinco", (11, 55)),
    ("pt-PT", "dez para as três horas", (14, 50)),
    ("pt-PT", "vinte para as oito horas da noite", (19, 40)),
    # #1398
    ("pt-PT", "três quartos para as quatro da tarde", (15, 15)),
    ("pt-PT", "três menos três quartos", (14, 15)),
    ("pt-PT", "às quatro menos três quartos da tarde", (15, 15)),
    # #1713
    ("fr", "ce jour à quatre heures et quart de l'après-midi", (16, 15)),
])
def test_clock(lang, text, expected):
    assert _read(text, lang) == (expected, "")


@pytest.mark.parametrize("text,day", [
    ("à midi 20 juin", (2018, 6, 20)),
    ("samedi à midi 3 mai", (2018, 5, 3)),
])
def test_a_date_after_midi_is_no_minute(text, day):
    start = extract_timespan(text, "fr", ANCHOR).span.start.datetime()
    assert (start.year, start.month, start.day, start.hour, start.minute) \
        == day + (12, 0)


def test_a_count_after_midi_is_no_minute():
    assert _read("à midi deux amis passent", "fr") \
        == ((12, 0), "deux amis passent")


# #1568, #1355
@pytest.mark.parametrize("text,day,end,rest", [
    ("lundi de 10h à 11h", (7, 3), (11, 1), ""),
    ("demain de 10h à 11h", (6, 28), (11, 1), ""),
    ("réunion du 10h au 12h", (6, 27), (12, 1), "réunion"),
])
def test_fr_written_range_after_words(text, day, end, rest):
    got = extract_timespan(text, "fr", ANCHOR)
    start = got.span.start.datetime()
    stop = got.span.end.datetime()
    assert (start.month, start.day, start.hour, start.minute) == day + (10, 0)
    assert (stop.month, stop.day, stop.hour, stop.minute) == day + end
    assert got.remainder == rest


def test_fr_ch_clock_after_aujourdhui():  # #1555
    text = ("il a réglé la sauvegarde automatique d'aujourd'hui sur trois "
            "heures moins quart du matin")
    start = extract_timespan(text, "fr-CH", ANCHOR).span.start.datetime()
    assert (start.date(), start.hour, start.minute) == (ANCHOR.date(), 2, 45)
