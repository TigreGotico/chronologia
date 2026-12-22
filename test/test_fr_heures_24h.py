# -*- coding: utf-8 -*-
"""fr "N heures" is the 24-hour clock: "à 11 heures" is 11:00, not 23:00.

The OQLF Banque de dépannage linguistique ("Écriture des heures") gives the
hour "selon une période de 24 heures, soit de 0 à 23" and spells it out as
"À dix-sept heures", so a clock that carries "heure(s)" has one reading.
Without the clock word ("à 11") ruling 17 stays, and a part of the day still
decides ("à 11 heures du soir").

A fraction or a to/past offset ("et quart", "et demie", "moins le quart",
"moins dix"; de "halb", "Viertel nach", "Viertel vor") marks the spoken
twelve-hour count (TLFi, "un": "une heure et quart, une heure et demie"), so
such a clock keeps ruling 17, the same as de "um halb neun".

Anchor: Tuesday 2017-06-27 13:04, so 11:00 has passed today and the next
11:00 is 2017-06-28.  Every expected value is worked out by hand from it.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))

CHANGED = [
    ("à 11 heures", (28, 11, 0)),
    ("à 9 heures", (28, 9, 0)),
    ("à neuf heures", (28, 9, 0)),
    ("à 3 heures", (28, 3, 0)),
    ("à 11 heures 30", (28, 11, 30)),
    ("à 12 heures", (28, 12, 0)),
    ("À 11 HEURES", (28, 11, 0)),
    ("aujourd'hui à 9 heures", (27, 9, 0)),
    ("Rendez-vous à 10 heures devant la gare", (28, 10, 0)),
    ("Le plombier a enfin sonné à la porte à 11 heures, et depuis, plus "
     "une goutte ne s'échappe du robinet de la cuisine.", (28, 11, 0)),
]

UNCHANGED = [
    ("à 11", (27, 23, 0)),
    ("à 9", (27, 21, 0)),
    ("à 11 heures du soir", (27, 23, 0)),
    ("à 9 heures du matin", (28, 9, 0)),
    ("à 3 heures de l'après-midi", (27, 15, 0)),
    ("à 2 heures du matin", (28, 2, 0)),
    ("ce soir à 9 heures", (27, 21, 0)),
    ("à 9 heures ce soir", (27, 21, 0)),
    ("demain à 9 heures", (28, 9, 0)),
    ("à une heure", (28, 1, 0)),
    ("à midi", (28, 12, 0)),
    ("à minuit", (28, 0, 0)),
    ("à 11h", (28, 11, 0)),
    ("à 9h30", (28, 9, 30)),
    ("à 15 heures", (27, 15, 0)),
    ("à 21 heures", (27, 21, 0)),
    ("à 23 heures", (27, 23, 0)),
]


@pytest.mark.parametrize("text,expected", CHANGED + UNCHANGED)
def test_fr_heures_reads_the_24_hour_clock(text, expected):
    start = extract_timespan(text, "fr", ANCHOR).span.start
    assert (start.day, start.hour, start.minute) == expected


FRACTION_KEEPS_TWELVE = [
    ("fr", "à 11 heures et demie", (27, 23, 30)),
    ("fr", "à 11 heures moins le quart", (27, 22, 45)),
    ("fr", "à 9 heures et quart", (27, 21, 15)),
    ("fr", "à trois heures et quart", (27, 15, 15)),
    ("fr", "à trois heures moins dix", (27, 14, 50)),
    ("fr", "une heure et quart", (27, 13, 15)),
    ("de", "um halb drei Uhr", (27, 14, 30)),
    ("de", "um Viertel nach drei Uhr", (27, 15, 15)),
    ("de", "um Dreiviertel drei Uhr", (27, 14, 45)),
    ("de", "um Viertel vor drei Uhr", (27, 14, 45)),
    ("de", "um halb 9 Uhr", (27, 20, 30)),
]


@pytest.mark.parametrize("lang,text,expected", FRACTION_KEEPS_TWELVE)
def test_a_fraction_keeps_the_next_twelve_reading(lang, text, expected):
    start = extract_timespan(text, lang, ANCHOR).span.start
    assert (start.day, start.hour, start.minute) == expected
