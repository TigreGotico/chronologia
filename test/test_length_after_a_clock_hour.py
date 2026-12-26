"""A fraction of a unit after a clock hour is a length of its own.

"a las cinco, media hora" is five o'clock and half an hour, not five half hours.
Anchor: Tuesday 2017-06-27 13:04, so five is 17:00.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event

ANCHOR = datetime(2017, 6, 27, 13, 4)

ROWS = [
    ("es", "a las cinco", "media hora", 30),
    ("pt", "às cinco", "meia hora", 30),
    ("gl", "ás cinco", "media hora", 30),
    ("ca", "a les cinc", "mitja hora", 30),
    ("ast", "a les cinco", "media hora", 30),
    ("an", "a las cinco", "meya hora", 30),
    ("it", "alle cinque", "mezza ora", 30),
    ("ro", "la cinci", "jumătate de oră", 30),
    ("nl", "om 5", "half uur", 30),
    ("da", "klokken 5", "halv time", 30),
    ("da", "klokken 5", "kvart time", 15),
    ("nb", "klokken 5", "halv time", 30),
    ("sv", "klockan 5", "halv timme", 30),
    ("pl", "o 5", "pół godziny", 30),
    ("cs", "v pět", "půl hodiny", 30),
    ("cs", "v pět", "čtvrt hodiny", 15),
    ("sk", "o 5", "pol hodiny", 30),
    ("sl", "ob petih", "četrt ure", 15),
    ("hr", "u pet", "četvrt sata", 15),
    ("sr", "у пет", "пола сата", 30),
    ("bg", "в пет", "половин час", 30),
    ("ru", "в пять", "полчаса", 30),
    ("ru", "в 5", "четверть часа", 15),
    ("uk", "о 5", "чверть години", 15),
    ("et", "kell viis", "pool tundi", 30),
    ("fi", "kello viisi", "puoli tuntia", 30),
    ("el", "στις πέντε", "μισή ώρα", 30),
    ("id", "jam 5", "setengah jam", 30),
    ("ms", "pukul 5", "setengah jam", 30),
    ("mt", "fil-ħamsa", "nofs siegħa", 30),
    ("hu", "ötkor", "negyed óra", 15),
]


@pytest.mark.parametrize("lang, clock, length, minutes", ROWS)
def test_after_a_comma(lang, clock, length, minutes):
    text = f"{clock}, {length}"
    found = extract_duration(text, lang)
    assert (found.duration, found.remainder) == (timedelta(minutes=minutes), clock)
    event = extract_event(text, lang, ANCHOR)
    assert event.duration == timedelta(minutes=minutes)
    assert event.span.start_datetime == datetime(2017, 6, 27, 17)


@pytest.mark.parametrize("lang, clock, length, minutes",
                         [row for row in ROWS if row[0] != "hu"])
def test_after_a_space(lang, clock, length, minutes):
    found = extract_duration(f"{clock} {length}", lang)
    assert (found.duration, found.remainder) == (timedelta(minutes=minutes), clock)


@pytest.mark.parametrize("lang, text, minutes", [
    ("en", "three quarters of an hour", 45),
    ("es", "a tres cuartos de hora de aquí", 45),
    ("fr", "à trois quarts d'heure d'ici", 45),
    ("it", "a tre quarti d'ora da qui", 45),
    ("it", "a cinque quarti d'ora da qui", 75),
    ("es", "a cinco cuartos de hora de aquí", 75),
    ("ca", "a cinc quarts d'hora d'aquí", 75),
    ("gl", "a cinco cuartos de hora de aquí", 75),
    ("oc", "a cinc quarts d'ora d'aicí", 75),
    ("fr", "à cinq quarts d'heure d'ici", 75),
    ("en", "at five quarters of an hour", 75),
    ("hu", "három negyed óra", 45),
    ("nl", "drie kwart uur", 45),
    ("cs", "pět půl hodin", 150),
    ("en", "two and a half hours", 150),
])
def test_a_count_of_the_fraction(lang, text, minutes):
    assert extract_duration(text, lang).duration == timedelta(minutes=minutes)
