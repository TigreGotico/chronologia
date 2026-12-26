"""The words of a greeting (marker_greeting.voc) name no part of the day."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.extract.timespan import LOCALE_DIR

ANCHOR = datetime(2017, 6, 27, 13, 4)
GREETINGS = [(p.parent.name, line) for p in sorted(Path(LOCALE_DIR).glob("*/marker_greeting.voc"))
             for line in p.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]


@pytest.mark.parametrize("lang,text", GREETINGS)
def test_a_greeting_alone_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


# "tomorrow at 9" is 09:00 (ruling 17), also after a greeting for the evening
@pytest.mark.parametrize("lang,text,remainder", [
    ("en", "good night, tomorrow at 9", "good night"),
    ("en", "good night tomorrow at 9", "good night"),
    ("en", "good evening, wake me tomorrow at 9", "good evening, wake me"),
    ("en", "tomorrow at 9, good night", "good night"),
    ("ca", "bona nit, demà a les 9", "bona nit"),
    ("ca", "bon vespre, demà a les 9", "bon vespre"),
    ("pl", "dobrej nocy, jutro o 9", "dobrej nocy"),
    ("de", "guten Abend, morgen um 9", "guten Abend"),
    ("it", "buona sera, domani alle 9", "buona sera"),
    ("fr", "bon après-midi, demain à 9h", "bon après-midi"),
    ("sv", "god kväll, i morgon klockan 9", "god kväll"),
])
def test_a_greeting_leaves_the_clock_alone(lang, text, remainder):
    found = extract_timespan(text, lang, ANCHOR)
    start = datetime(2017, 6, 28, 9)
    assert (found.span.start.datetime(), found.span.end.datetime()) == (start, start + timedelta(minutes=1))
    assert found.remainder == remainder


# A lone nine takes its next twelve-hour reading (ruling 17), as with no greeting.
@pytest.mark.parametrize("anchor,start", [
    (datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27, 21)),
    (datetime(2017, 6, 27, 22, 4), datetime(2017, 6, 28, 9)),
])
@pytest.mark.parametrize("lang,greeting,rest", [
    ("en", "good night", "wake me at 9"),
    ("it", "buona notte", "svegliami alle 9"),
    ("sv", "god natt", "väck mig klockan 9"),
    ("da", "god nat", "væk mig klokken 9"),
    ("nb", "god natt", "vekk meg klokka 9"),
    ("ca", "bona nit", "desperta'm a les 9"),
    ("pl", "dobrej nocy", "obudź mnie o 9"),
])
def test_a_greeting_leaves_a_lone_hour_its_next_reading(lang, greeting, rest, anchor, start):
    assert extract_timespan(rest, lang, anchor).span.start.datetime() == start
    found = extract_timespan(f"{greeting}, {rest}", lang, anchor)
    assert found.span.start.datetime() == start
    assert found.remainder.startswith(greeting)


def test_de_guten_morgen_is_not_tomorrow():
    found = extract_timespan("guten Morgen, um 15:30 zum Arzt", "de", ANCHOR)
    assert found.span.start.datetime() == datetime(2017, 6, 27, 15, 30)


# An article makes the phrase a noun with an adjective.
@pytest.mark.parametrize("text,hour,remainder", [
    ("have a good night at 9", 21, "have a good"),
    ("at 9 tonight, good company", 21, "good company"),
    ("a good evening at 8", 20, "a good"),
])
def test_a_night_with_an_adjective_keeps_its_band(text, hour, remainder):
    found = extract_timespan(text, "en", ANCHOR)
    assert found.span.start.datetime() == datetime(2017, 6, 27, hour)
    assert found.remainder == remainder
