"""The phrase for "in the morning" beside a clock, in the languages where the
noun is also the word for tomorrow (de, nl, fy, mwl, an), and in nb and is.

Real sentences: Tatoeba (CC BY 2.0 FR) 3837381 nl, 475056 and 482334 is;
MASSIVE 1.1 (CC BY 4.0) de; Froles Mirandesas mwl; an.wikipedia.org "Bringing
up Baby" an; fy.wikipedia.org "Midsnacht" and "Amelân Fleanfjild Ballum" fy.
Each expected time is computed by hand.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

DAY = datetime(2026, 6, 1)      # a Monday
ANCHOR = DAY + timedelta(hours=14)
#: today, tomorrow, five o'clock, in the morning
WORDS = {
    "de": ("heute", "morgen", "um 5 Uhr", "am Morgen"),
    "nl": ("vandaag", "morgen", "om 5 uur", "in de morgen"),
    "fy": ("hjoed", "moarn", "om 5 oere", "yn 'e moarn"),
    "mwl": ("hoije", "manhana", "a las cinco", "de la manhana"),
    "an": ("hue", "manyana", "a las cinco", "d'a manyana"),
    "nb": ("i dag", "i morgen", "klokken 5", "på morgenen"),
    "is": ("í dag", "á morgun", "klukkan 5", "um morguninn"),
}


def read(text, lang, anchor=ANCHOR):
    found = extract_timespan(text, lang, anchor)
    return found and (found.span.start_datetime, found.span.end_datetime,
                      found.remainder)


def minute(day, hour, minutes=0, left=""):
    start = DAY + timedelta(days=day, hours=hour, minutes=minutes)
    return start, start + timedelta(minutes=1), left


@pytest.mark.parametrize("hour", [0, 9, 14, 23])
@pytest.mark.parametrize("lang", WORDS)
def test_the_named_day_keeps_its_clock(lang, hour):
    today, tomorrow, clock, morning = WORDS[lang]
    anchor = DAY + timedelta(hours=hour)
    assert read(f"{today} {clock} {morning}", lang, anchor) == minute(0, 5)
    assert read(f"{tomorrow} {clock} {morning}", lang, anchor) == minute(1, 5)
    # with no day it is the next five in the morning
    assert read(f"{clock} {morning}", lang, anchor) == minute(hour > 5, 5)


@pytest.mark.parametrize("lang", WORDS)
def test_the_word_for_tomorrow_stays(lang):
    assert read(WORDS[lang][1], lang) == (
        DAY + timedelta(days=1), DAY + timedelta(days=2), "")


@pytest.mark.parametrize("lang,text,want", [
    ("de", "am freitag um fünf uhr am morgen", minute(4, 5)),
    ("de", "um fünf uhr am morgen am freitag", minute(4, 5)),
    ("de", "wecke mich am freitag um fünf uhr am morgen auf",
     minute(4, 5, left="wecke mich auf")),
    ("de", "übermorgen um 5 uhr am Morgen", minute(2, 5)),
    ("de", "heute Viertel nach fünf am Morgen", minute(0, 5, 15)),
    ("de", "am morgen um fünf uhr", minute(1, 5)),
    ("de", "morgen früh um 5 uhr", minute(1, 5)),
    ("de", "am morgigen tag um 8", minute(1, 8, left="tag")),
    ("nl", "In Japan is het nu drie uur in de morgen.",
     minute(1, 3, left="In Japan is het nu")),
    ("de", "von 8 bis 10 uhr am morgen",
     (DAY + timedelta(days=1, hours=8),
      DAY + timedelta(days=1, hours=10, minutes=1), "")),
    ("de", "es war genau drei Uhr am Morgen",
     minute(1, 3, left="es war genau")),
    ("nl", "vrijdag om 5 uur in de morgen", minute(4, 5)),
    ("nl", "vandaag om half zes in de morgen", minute(0, 5, 30)),
    ("fy", "freed om 5 oere yn de moarn", minute(4, 5)),
    ("mwl", "La sesion ye hoije a las siete i meia de la manhana.",
     minute(0, 7, 30, "La sesion ye")),
    ("mwl", "hoije a las siete i un quarto de la manhana", minute(0, 7, 15)),
    ("mwl", "hoije a las nuobe menos un quarto de la manhana",
     minute(0, 8, 45)),
    ("mwl", "hoije a las uito i meia de la nuite", minute(0, 20, 30)),
    ("mwl", "hoije a las cinco de tarde", minute(0, 17)),
    ("mwl", "hoije a las siete i dieç de la manhana", minute(0, 7, 10)),
    ("mwl", "hoije a las siete i binte de la manhana", minute(0, 7, 20)),
    ("mwl", "hoije a las siete menos dieç de la manhana", minute(0, 6, 50)),
    ("an", "hue a las siete y un quarto d'a manyana", minute(0, 7, 15)),
    ("an", "hue a las siete menos un quarto d'a manyana", minute(0, 6, 45)),
    ("an", "a las siete y un quarto", minute(0, 19, 15)),
    ("de", "um 0 Uhr 30 am Morgen", minute(1, 0, 30)),
    ("de", "um 0 Uhr 15 am Morgen klingelt das Telefon",
     minute(1, 0, 15, "klingelt das Telefon")),
    ("de", "um 0 Uhr am Morgen", minute(1, 0)),
    ("de", "Wecker für 0 Uhr am Morgen", minute(1, 0)),
    ("de", "von 22 Uhr bis 0 Uhr 30 am Morgen",
     (DAY + timedelta(hours=22), DAY + timedelta(hours=24, minutes=31), "")),
    ("mwl", "bai a tocar esta nuite a las nuobe",
     minute(0, 21, 0, "bai a tocar esta nuite")),
    ("mwl", "hoije a las trés i meia de la madrugada", minute(0, 3, 30)),
    ("de", "stelle einen wecker für sechs uhr am morgen",
     minute(1, 6, 0, "stelle einen")),
    ("de", "wecker für sechs uhr morgens", minute(1, 6)),
    ("mwl", "a las nuobe de la manhana", minute(1, 9)),
    ("mwl", "a las siete de manhana", minute(1, 7)),
    ("an", "hue a las cuatro y meya d'a manyana", minute(0, 4, 30)),
    ("an", "a las cinco y meya", minute(0, 17, 30)),
    ("an", "a las cinco y diez", minute(0, 17, 10)),
    ("mwl", "Quando a la ua i meia de la manhana recebi la mensage",
     minute(1, 1, 30, "Quando a la recebi la mensage")),
    ("an", "a las 10 d'a manyana", minute(1, 10)),
    ("an", "a las cinco de manyana", minute(1, 5)),
    ("nb", "i dag klokka halv seks på morgenen", minute(0, 5, 30)),
    ("is", "Flugið fer í loftið klukkan átta um morguninn.",
     minute(1, 8, left="Flugið fer í loftið")),
])
def test_a_sentence(lang, text, want):
    assert read(text, lang) == want


@pytest.mark.parametrize("lang,text", [
    ("de", "bis morgen"), ("nl", "tot morgen")])
def test_until_tomorrow_stays(lang, text):
    assert read(text, lang) == (ANCHOR, DAY + timedelta(days=2), "")


@pytest.mark.parametrize("lang,text,first,last", [
    ("de", "am Morgen", 5, 10), ("nl", "in de morgen", 6, 12),
    ("fy", "yn 'e moarn", 6, 12), ("is", "um morguninn", 6, 12)])
def test_the_phrase_alone_is_the_next_morning(lang, text, first, last):
    next_day = DAY + timedelta(days=1)
    assert read(text, lang) == (next_day + timedelta(hours=first),
                                next_day + timedelta(hours=last), "")
